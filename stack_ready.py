#!/usr/bin/env python3
"""
stack_ready.py — Concatenate the problem statement and its design into one file.

Usage:
  python stack_ready.py steaks            # infers steaks.problem.md + steaks.problem.design.md OR steaks.md + steaks.design.md
  python stack_ready.py --problem-file steaks.problem.md --design-file steaks.problem.design.md --out ready_for_development.md

Notes:
- Tries common filename patterns automatically.
- Adds clear separators so the LLM can see both sections.
"""
import argparse
import sys
from pathlib import Path
from typing import Optional, Tuple


def _infer_files(stem: str) -> Tuple[Optional[Path], Optional[Path]]:
    # Try: <stem>.problem.md + <stem>.problem.design.md
    p1 = Path(f"{stem}.problem.md")
    d1 = Path(f"{stem}.problem.design.md")
    if p1.exists() and d1.exists():
        return p1, d1

    # Try: <stem>.md + <stem>.design.md
    p2 = Path(f"{stem}.md")
    d2 = Path(f"{stem}.design.md")
    if p2.exists() and d2.exists():
        return p2, d2

    # Try: if <stem>.problem.md exists, but design side is <stem>.design.md (mixed case)
    if p1.exists() and Path(f"{stem}.design.md").exists():
        return p1, Path(f"{stem}.design.md")

    # Try: if <stem>.md exists, but design side is <stem>.problem.design.md
    if p2.exists() and d1.exists():
        return p2, d1

    return None, None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Build ready_for_development.md by stacking problem + design."
    )
    ap.add_argument(
        "stem",
        nargs="?",
        help="Problem stem (e.g., 'steaks') — used to infer filenames.",
    )
    ap.add_argument("--problem-file", help="Explicit path to problem markdown.")
    ap.add_argument("--design-file", help="Explicit path to design markdown.")
    ap.add_argument(
        "--out",
        default="ready_for_development.md",
        help="Output file (default: ready_for_development.md)",
    )
    args = ap.parse_args(argv)

    problem_path = Path(args.problem_file) if args.problem_file else None
    design_path = Path(args.design_file) if args.design_file else None

    if not (problem_path and design_path):
        if not args.stem:
            print(
                "Either provide a stem OR both --problem-file and --design-file.",
                file=sys.stderr,
            )
            return 2
        p, d = _infer_files(args.stem)
        if not (p and d):
            print(
                f"Could not infer files from stem '{args.stem}'. Tried:\n"
                f"  - {args.stem}.problem.md + {args.stem}.problem.design.md\n"
                f"  - {args.stem}.md + {args.stem}.design.md\n"
                f"  - mixed combinations",
                file=sys.stderr,
            )
            return 1
        problem_path, design_path = p, d

    if not problem_path.exists():
        print(f"Not found: {problem_path}", file=sys.stderr)
        return 1
    if not design_path.exists():
        print(f"Not found: {design_path}", file=sys.stderr)
        return 1

    problem = problem_path.read_text(encoding="utf-8").rstrip()
    design = design_path.read_text(encoding="utf-8").rstrip()

    out_path = Path(args.out)
    out_text = (
        "# Ready for Development\n\n"
        "<!-- This file combines the canonical problem statement and the agreed design. -->\n\n"
        "## Problem Statement\n\n"
        f"{problem}\n\n"
        "---\n\n"
        "## Design Spec\n\n"
        f"{design}\n"
    )
    out_path.write_text(out_text, encoding="utf-8")
    print(f"[ok] Wrote {out_path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
