#!/usr/bin/env python3
"""
benchmark_solutions.py — Compare execution time of solution.py vs optimized_solution.py.

New:
  --from-main     Extract literal example calls to `solution(...)` from the __main__ blocks
                  of both modules (solution.py and optimized_solution.py) and use them as inputs.

Other ways to pass inputs:
  --arg-json      A single JSON literal passed as the only argument
  --unpack        If the JSON is a list/tuple, pass it as *args instead of one arg
  --examples      Load an array of objects from JSON and pull each item's --key (default: "input")

Usage examples:
  python benchmark_solutions.py --from-main --number 20000 --repeats 5
  python benchmark_solutions.py --arg-json "[1,2,3,4]" --unpack --number 10000
  python benchmark_solutions.py --examples day3.examples.json --key input --number 5000

Notes:
- Expects each module to define a callable named `solution`.
- Prints average microseconds per call and overall speedup.
"""

import argparse
import importlib.util
import json
import statistics
import timeit
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple
import ast


def _load_solution_module(path: Path):
    """Dynamically import a Python file and return its module object (must expose `solution`)."""
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    spec = importlib.util.spec_from_file_location(path.stem, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[attr-defined]
    if not hasattr(mod, "solution"):
        raise AttributeError(f"{path} does not define a `solution` function")
    return mod


def _extract_examples_from_main(py_path: Path) -> Iterable[List[Any]]:
    """
    Parse __main__ block in a Python file and extract arguments from calls that
    invoke `solution(...)`, typically wrapped in print(). Returns a sequence of
    arglists, e.g., [[3], [4], [6]] or [[[1,2,3]],[{"k":1}]].

    Only supports literal arguments (via ast.literal_eval). Non-literals are skipped.
    """
    try:
        source = py_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []

    try:
        tree = ast.parse(source, filename=str(py_path))
    except SyntaxError:
        return []

    examples: List[List[Any]] = []

    for node in tree.body:
        if isinstance(node, ast.If):
            # match: if __name__ == "__main__":
            cond = node.test
            ok = False
            if (
                isinstance(cond, ast.Compare)
                and isinstance(cond.left, ast.Name)
                and cond.left.id == "__name__"
            ):
                for op, rhs in zip(cond.ops, cond.comparators):
                    # support Constant/Str nodes across versions
                    rhs_val = (
                        getattr(rhs, "value", None)
                        if hasattr(rhs, "value")
                        else getattr(rhs, "s", None)
                    )
                    if isinstance(op, ast.Eq) and rhs_val == "__main__":
                        ok = True
            if not ok:
                continue

            # walk statements inside the main block looking for calls to solution(...)
            for stmt in node.body:
                for c in ast.walk(stmt):
                    target_call = None

                    # direct: solution(...)
                    if (
                        isinstance(c, ast.Call)
                        and isinstance(c.func, ast.Name)
                        and c.func.id == "solution"
                    ):
                        target_call = c
                    # attribute: something.solution(...)
                    elif (
                        isinstance(c, ast.Call)
                        and isinstance(c.func, ast.Attribute)
                        and c.func.attr == "solution"
                    ):
                        target_call = c
                    else:
                        # possibly nested inside print(...) or other call
                        if isinstance(c, ast.Call):
                            for inner in ast.walk(c):
                                if (
                                    isinstance(inner, ast.Call)
                                    and isinstance(inner.func, ast.Name)
                                    and inner.func.id == "solution"
                                ):
                                    target_call = inner
                                    break

                    if target_call is None:
                        continue

                    try:
                        lit_args = [ast.literal_eval(a) for a in target_call.args]
                        examples.append(lit_args)
                    except Exception:
                        # skip non-literal args safely
                        pass

    return examples


from typing import Dict, Tuple


CallSpec = Tuple[List[Any], Dict[str, Any]]


def _iter_inputs(args) -> Iterable[CallSpec]:
    # Highest priority before everything: --from-main scans __main__ in solution/optimized modules
    if getattr(args, "from_main", False):
        union: List[CallSpec] = []
        seen = set()
        for path_str in (args.solution, args.optimized):
            try:
                from_main = _extract_examples_from_main(Path(path_str))
            except Exception:
                from_main = []
            for arglist in from_main:
                key = repr(arglist)
                if key not in seen:
                    seen.add(key)
                    union.append((arglist, {}))
        if union:
            for call in union:
                yield call
            return

    # Next: --examples JSON file (array of objects), pull each object's --key (default "input")
    if args.examples:
        data = json.loads(Path(args.examples).read_text(encoding="utf-8"))
        key = args.key or "input"
        for item in data:
            if key in item:
                val = item[key]
                if isinstance(val, dict):
                    yield ([], dict(val))
                elif args.unpack and isinstance(val, (list, tuple)):
                    yield (list(val), {})
                else:
                    yield ([val], {})
        return

    # Next: --arg-json literal
    if args.arg_json:
        val = json.loads(args.arg_json)
        if isinstance(val, dict):
            yield ([], dict(val))
        elif args.unpack and isinstance(val, (list, tuple)):
            yield (list(val), {})
        else:
            yield ([val], {})
        return

    # Fallback: no args
    yield ([], {})


def _time_func(fn, args_list: List[Any], kwargs: Dict[str, Any], number: int) -> float:
    """Return average seconds per call over `number` invocations."""
    stmt = "f(*call_args, **call_kwargs)"
    setup_vars = {"f": fn, "call_args": args_list, "call_kwargs": kwargs}
    t = timeit.timeit(stmt=stmt, number=number, globals=setup_vars)
    return t / number


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Benchmark solution.py vs optimized_solution.py with timeit."
    )
    ap.add_argument(
        "--solution",
        default="solution.py",
        help="Path to baseline solution (default: solution.py)",
    )
    ap.add_argument(
        "--optimized",
        default="optimized_solution.py",
        help="Path to optimized solution (default: optimized_solution.py)",
    )
    ap.add_argument("--examples", help="Path to examples JSON (array of objects)")
    ap.add_argument(
        "--key", help='Which key to read from examples objects (default: "input")'
    )
    ap.add_argument("--arg-json", help="JSON literal to pass as a single argument")
    ap.add_argument(
        "--unpack",
        action="store_true",
        help="Unpack arrays into *args when calling solution(...)",
    )
    ap.add_argument(
        "--number",
        type=int,
        default=10000,
        help="Invocations per timing run (default: 10000)",
    )
    ap.add_argument(
        "--repeats",
        type=int,
        default=3,
        help="How many repeated timing samples to average (default: 3)",
    )
    ap.add_argument(
        "--from-main",
        action="store_true",
        help="Extract example args from __main__ in both modules",
    )
    ap.add_argument(
        "--report-json",
        help="Optional path to write benchmark measurements as JSON",
    )
    args = ap.parse_args(argv)

    sol_mod = _load_solution_module(Path(args.solution))
    opt_mod = _load_solution_module(Path(args.optimized))

    call_specs = list(_iter_inputs(args))
    if not call_specs:
        print(
            "[warn] No benchmark inputs discovered. Add __main__ examples, provide"
            " --examples/--arg-json, or rerun with --skip-benchmark.",
        )
        return 0

    case_reports = []

    for idx, (call_args, call_kwargs) in enumerate(call_specs, 1):
        print(f"\n=== Case {idx} — args={call_args}, kwargs={call_kwargs} ===")
        sol_times = []
        opt_times = []
        for _ in range(args.repeats):
            sol_times.append(
                _time_func(sol_mod.solution, call_args, call_kwargs, args.number)
            )
            opt_times.append(
                _time_func(opt_mod.solution, call_args, call_kwargs, args.number)
            )

        sol_avg = statistics.mean(sol_times)
        opt_avg = statistics.mean(opt_times)
        speedup = sol_avg / opt_avg if opt_avg > 0 else float("inf")

        print(f"baseline avg:  {sol_avg*1e6:,.1f} µs/call")
        print(f"optimized avg: {opt_avg*1e6:,.1f} µs/call")
        print(f"speedup:       {speedup:,.2f}x")

        case_reports.append(
            {
                "case": idx,
                "args": call_args,
                "kwargs": call_kwargs,
                "baseline_avg_seconds": sol_avg,
                "optimized_avg_seconds": opt_avg,
                "speedup": speedup,
            }
        )

    if not case_reports:
        return 0

    baseline_overall = statistics.mean(
        report["baseline_avg_seconds"] for report in case_reports
    )
    optimized_overall = statistics.mean(
        report["optimized_avg_seconds"] for report in case_reports
    )
    winner = "optimized" if optimized_overall < baseline_overall else "baseline"

    print(
        f"\n=== Summary ===\n"
        f"baseline overall:  {baseline_overall*1e6:,.1f} µs/call\n"
        f"optimized overall: {optimized_overall*1e6:,.1f} µs/call\n"
        f"winner: {winner}"
    )

    if args.report_json:
        report_path = Path(args.report_json)
        payload = {
            "cases": case_reports,
            "baseline_overall_avg_seconds": baseline_overall,
            "optimized_overall_avg_seconds": optimized_overall,
            "winner": winner,
        }
        report_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
