#!/usr/bin/env python3
"""Run the full OCR → design → solution pipeline with a single command."""

from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable

STACK_READY_MODULE = "stack_ready.stack_ready"
DESIGNER_MODULE = "algo_designer.designer"
SPLITTER_MODULE = "splitter.md_splitter"
OCR_MODULE = "ocr.ocr_extract"
SOLVER_MODULE = "generate_solution.generate_solution_poml"
OPTIMIZER_MODULE = "optimize_solution.optimize_solution_poml"
BENCHMARK_MODULE = "benchmark_solutions.benchmark_solutions"


def _abs(path_str: str | None) -> Path | None:
    if path_str is None:
        return None
    p = Path(path_str)
    return p if p.is_absolute() else (REPO_ROOT / p).resolve()


def _run_step(label: str, cmd: list[str]) -> None:
    quoted = " ".join(shlex.quote(part) for part in cmd)
    print(f"\n[step] {label}\n  {quoted}")
    subprocess.run(cmd, check=True, cwd=str(REPO_ROOT))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Automate OCR, splitting, design, generation, optimization, and benchmarking.",
    )
    parser.add_argument("stem", help="Problem stem, e.g. 'day1'.")
    parser.add_argument(
        "--image",
        help="Input image path. Defaults to <stem>.png in the repository root.",
    )
    parser.add_argument(
        "--problem-md",
        help="Markdown path produced by OCR. Defaults to <stem>.md alongside the image.",
    )
    parser.add_argument(
        "--ocr-engine",
        default="openai",
        help="Engine passed to ocr_extract.py (default: openai).",
    )
    parser.add_argument("--ocr-model", help="Optional OCR model override.")
    parser.add_argument(
        "--designer-prompt",
        default="poml/algo_designer.poml",
        help="Prompt file for algo_designer/designer.py.",
    )
    parser.add_argument(
        "--designer-model",
        help="Optional model override for algo_designer/designer.py.",
    )
    parser.add_argument(
        "--ready-path",
        default="ready_for_development.md",
        help="Path for the stacked problem/design output.",
    )
    parser.add_argument(
        "--solver-prompt",
        default="poml/solver.poml",
        help="Prompt template for generate_solution_poml.py.",
    )
    parser.add_argument(
        "--solver-model",
        default="gpt-5-mini-2025-08-07",
        help="Model for generate_solution_poml.py (default: gpt-5-mini-2025-08-07).",
    )
    parser.add_argument(
        "--solver-vars",
        help="JSON string of extra template variables for generate_solution_poml.py.",
    )
    parser.add_argument(
        "--solver-out",
        default="solution.py",
        help="Output path for the generated solution (default: solution.py).",
    )
    parser.add_argument(
        "--solver-max-output-tokens",
        type=int,
        default=3200,
        help="Max output tokens for generate_solution_poml.py (default: 3200).",
    )
    parser.add_argument(
        "--optimizer-prompt",
        default="poml/optimizer.poml",
        help="Prompt template for optimize_solution_poml.py.",
    )
    parser.add_argument(
        "--optimizer-model",
        default="gpt-5-mini-2025-08-07",
        help="Model for optimize_solution_poml.py (default: gpt-5-mini-2025-08-07).",
    )
    parser.add_argument(
        "--optimizer-vars",
        help="JSON string of extra template variables for optimize_solution_poml.py.",
    )
    parser.add_argument(
        "--optimizer-out",
        default="optimized_solution.py",
        help="Output path for the optimized solution (default: optimized_solution.py).",
    )
    parser.add_argument(
        "--optimizer-max-output-tokens",
        type=int,
        default=3200,
        help="Max output tokens for optimize_solution_poml.py (default: 3200).",
    )
    parser.add_argument(
        "--benchmark-number",
        type=int,
        default=20000,
        help="Iterations per benchmark case (default: 20000).",
    )
    parser.add_argument(
        "--benchmark-repeats",
        type=int,
        default=5,
        help="Number of repeats for benchmarking (default: 5).",
    )
    parser.add_argument(
        "--skip-benchmark",
        action="store_true",
        help="Skip benchmark_solutions.py step.",
    )
    parser.add_argument(
        "--skip-ocr",
        action="store_true",
        help="Skip OCR extraction and reuse an existing Markdown file.",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Require interactive confirmation before solution generation calls.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    image_path = _abs(args.image) or (REPO_ROOT / f"{args.stem}.png")
    problem_md = _abs(args.problem_md)
    if problem_md is None:
        if args.skip_ocr:
            problem_md = (REPO_ROOT / f"{args.stem}.md").resolve()
        else:
            problem_md = image_path.with_suffix(".md")

    ready_path = _abs(args.ready_path) or (REPO_ROOT / args.ready_path).resolve()
    solver_out = _abs(args.solver_out) or (REPO_ROOT / args.solver_out).resolve()
    optimizer_out = (
        _abs(args.optimizer_out) or (REPO_ROOT / args.optimizer_out).resolve()
    )
    examples_path = problem_md.with_name(f"{problem_md.stem}.examples.json")

    designer_prompt = (
        _abs(args.designer_prompt) or (REPO_ROOT / args.designer_prompt).resolve()
    )
    solver_prompt = (
        _abs(args.solver_prompt) or (REPO_ROOT / args.solver_prompt).resolve()
    )
    optimizer_prompt = (
        _abs(args.optimizer_prompt) or (REPO_ROOT / args.optimizer_prompt).resolve()
    )

    # 1) OCR extraction
    if not args.skip_ocr:
        ocr_cmd = [
            PYTHON,
            "-m",
            OCR_MODULE,
            str(image_path),
            "--engine",
            args.ocr_engine,
        ]
        if args.ocr_model:
            ocr_cmd += ["--model", args.ocr_model]
        _run_step("OCR extraction", ocr_cmd)
        if not problem_md.exists():
            raise SystemExit(f"Expected OCR output {problem_md} was not created.")
    else:
        if not problem_md.exists():
            raise SystemExit(
                f"--skip-ocr requested but markdown file {problem_md} does not exist."
            )

    # 2) Markdown splitter
    splitter_cmd = [
        PYTHON,
        "-m",
        SPLITTER_MODULE,
        str(problem_md),
    ]
    _run_step("Split markdown into problem/example", splitter_cmd)

    # 3) Design spec generator
    designer_cmd = [
        PYTHON,
        "-m",
        DESIGNER_MODULE,
        str(problem_md),
        "--prompt",
        str(designer_prompt),
    ]
    if args.designer_model:
        designer_cmd += ["--model", args.designer_model]
    _run_step("Generate design spec", designer_cmd)
    design_path = problem_md.with_suffix(".design.md")
    if not design_path.exists():
        raise SystemExit(f"Expected design spec {design_path} was not created.")

    # 4) Stack problem + design
    stack_cmd = [
        PYTHON,
        "-m",
        STACK_READY_MODULE,
        "--problem-file",
        str(problem_md),
        "--design-file",
        str(design_path),
        "--out",
        str(ready_path),
    ]
    _run_step("Build ready_for_development.md", stack_cmd)
    if not ready_path.exists():
        raise SystemExit(f"Expected ready document {ready_path} was not created.")

    # 5) Generate baseline solution
    solver_cmd = [
        PYTHON,
        "-m",
        SOLVER_MODULE,
        "--prompt",
        str(solver_prompt),
        "--context",
        str(ready_path),
        "--model",
        args.solver_model,
        "--out",
        str(solver_out),
        "--max-output-tokens",
        str(args.solver_max_output_tokens),
    ]
    if args.solver_vars:
        solver_cmd += ["--vars", args.solver_vars]
    if not args.confirm:
        solver_cmd.append("--no-confirm")
    _run_step("Generate baseline solution", solver_cmd)
    if not solver_out.exists():
        raise SystemExit(f"Expected solver output {solver_out} was not created.")

    # 6) Optimize solution
    optimizer_cmd = [
        PYTHON,
        "-m",
        OPTIMIZER_MODULE,
        "--prompt",
        str(optimizer_prompt),
        "--context",
        str(ready_path),
        "--in",
        str(solver_out),
        "--model",
        args.optimizer_model,
        "--out",
        str(optimizer_out),
        "--max-output-tokens",
        str(args.optimizer_max_output_tokens),
    ]
    if args.optimizer_vars:
        optimizer_cmd += ["--vars", args.optimizer_vars]
    if not args.confirm:
        optimizer_cmd.append("--no-confirm")
    _run_step("Optimize solution", optimizer_cmd)
    if not optimizer_out.exists():
        raise SystemExit(f"Expected optimized output {optimizer_out} was not created.")

    # 7) Benchmark solutions
    if not args.skip_benchmark:
        benchmark_cmd = [
            PYTHON,
            "-m",
            BENCHMARK_MODULE,
            "--from-main",
            "--number",
            str(args.benchmark_number),
            "--repeats",
            str(args.benchmark_repeats),
        ]
        if examples_path.exists():
            benchmark_cmd += ["--examples", str(examples_path)]
        _run_step("Benchmark solutions", benchmark_cmd)

    print("\n[done] Pipeline completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
