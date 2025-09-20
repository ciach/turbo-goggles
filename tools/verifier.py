#!/usr/bin/env python3
"""Lightweight verifier for generated solutions.

Checks include:
- module import succeeds and exposes a callable named `solution`
- optional JSON examples execute against `solution` and match expected outputs
- running the module as a script (its `__main__`) finishes without error
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple


def _load_module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem + "__verify", str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[attr-defined]
    if not hasattr(module, "solution"):
        raise AttributeError(f"{path} does not define a `solution` function")
    if not callable(module.solution):  # type: ignore[attr-defined]
        raise TypeError("solution attribute exists but is not callable")
    return module


def _call_from_input(solution_fn, payload: Any) -> Tuple[List[Any], Dict[str, Any], Any]:
    """Return args, kwargs derived from payload plus the function output."""
    args: List[Any]
    kwargs: Dict[str, Any]
    if isinstance(payload, dict):
        args, kwargs = [], dict(payload)
    elif isinstance(payload, (list, tuple)):
        args, kwargs = list(payload), {}
    else:
        args, kwargs = [payload], {}
    result = solution_fn(*args, **kwargs)
    return args, kwargs, result


def _run_examples(module, examples_path: Path) -> Tuple[bool, List[str]]:
    solution_fn = module.solution  # type: ignore[attr-defined]
    reports: List[str] = []
    success = True
    data = json.loads(examples_path.read_text(encoding="utf-8"))
    for idx, item in enumerate(data, start=1):
        payload = item.get("input") if isinstance(item, dict) else item
        expected = item.get("output") if isinstance(item, dict) else None
        has_expected = isinstance(item, dict) and "output" in item
        args, kwargs, result = _call_from_input(solution_fn, payload)
        reports.append(
            f"example {idx}: args={args} kwargs={kwargs} -> result={result!r}"
        )
        if has_expected:
            if result != expected:
                success = False
                reports.append(
                    f"  expected {expected!r} but received {result!r}"
                )
    return success, reports


def main(argv: Iterable[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify generated solution modules")
    ap.add_argument("--file", required=True, help="Python file to verify")
    ap.add_argument(
        "--examples",
        help="Optional JSON file with example cases (expects objects with 'input'/'output')",
    )
    args = ap.parse_args(argv)

    target = Path(args.file)
    if not target.exists():
        print(f"[verify] missing file: {target}", file=sys.stderr)
        return 2

    try:
        module = _load_module(target)
    except Exception as exc:  # pragma: no cover - diagnostic only
        print(f"[verify] import error: {exc}", file=sys.stderr)
        return 3

    if args.examples:
        examples_path = Path(args.examples)
        if not examples_path.exists():
            print(f"[verify] examples file missing: {examples_path}", file=sys.stderr)
            return 4
        try:
            ok, reports = _run_examples(module, examples_path)
        except Exception as exc:  # pragma: no cover - diagnostic only
            print(f"[verify] example execution failed: {exc}", file=sys.stderr)
            return 5
        for line in reports:
            print(line)
        if not ok:
            return 6

    run_result = subprocess.run(
        [sys.executable, str(target)],
        text=True,
        capture_output=True,
    )
    if run_result.stdout:
        print(run_result.stdout.rstrip())
    if run_result.stderr:
        print(run_result.stderr.rstrip(), file=sys.stderr)
    if run_result.returncode != 0:
        return run_result.returncode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
