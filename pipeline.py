#!/usr/bin/env python3
"""Run the full OCR → design → solution pipeline with a single command."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable

STACK_READY_MODULE = "stack_ready.stack_ready"
DESIGNER_MODULE = "algo_designer.designer"
SPLITTER_MODULE = "splitter.md_splitter"
OCR_MODULE = "ocr.ocr_extract"
SOLVER_MODULE = "generate_solution.generate_solution_poml"
OPTIMIZER_MODULE = "optimize_solution.optimize_solution_poml"
REPAIR_MODULE = "repair_solution.repair_solution_poml"
VERIFIER_MODULE = "tools.verifier"
BENCHMARK_MODULE = "benchmark_solutions.benchmark_solutions"


def _abs(path_str: str | None) -> Path | None:
    if path_str is None:
        return None
    p = Path(path_str)
    return p if p.is_absolute() else (REPO_ROOT / p).resolve()


def _run_stage(
    label: str, cmd: list[str], *, capture: bool = False
) -> tuple[subprocess.CompletedProcess[str], float]:
    quoted = " ".join(shlex.quote(part) for part in cmd)
    print(f"\n[step] {label}\n  {quoted}")
    start = time.perf_counter()
    if capture:
        result = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            text=True,
            capture_output=True,
        )
    else:
        result = subprocess.run(cmd, cwd=str(REPO_ROOT), text=True)
    duration = time.perf_counter() - start
    return result, duration


def _handle_failure(label: str, result: subprocess.CompletedProcess[str]) -> None:
    print(f"[error] Stage '{label}' failed with exit code {result.returncode}")
    stdout = getattr(result, "stdout", None)
    stderr = getattr(result, "stderr", None)
    if stdout:
        print(stdout, end="" if stdout.endswith("\n") else "\n")
    if stderr:
        print(stderr, file=sys.stderr, end="" if stderr.endswith("\n") else "\n")
    raise SystemExit(result.returncode)


def _record_step(
    meta: dict,
    key: str,
    cmd: list[str],
    result: subprocess.CompletedProcess[str],
    duration: float,
) -> None:
    meta.setdefault("steps", {})[key] = {
        "command": cmd,
        "returncode": result.returncode,
        "status": "ok" if result.returncode == 0 else "error",
        "duration_seconds": round(duration, 4),
    }


def _copy_artifact(src: Path, dst_dir: Path) -> None:
    if src.exists():
        dst = dst_dir / src.name
        try:
            shutil.copy2(src, dst)
        except Exception as exc:
            print(f"[warn] Failed to copy {src} to {dst}: {exc}")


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
        help="Path for the stacked problem/design output (default: alongside the problem markdown).",
    )
    parser.add_argument(
        "--runs-dir",
        default="runs",
        help="Directory where run artifacts and telemetry are stored.",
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
        help="Output path for the generated solution (default: alongside the problem markdown).",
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
        help="Output path for the optimized solution (default: alongside the problem markdown).",
    )
    parser.add_argument(
        "--optimizer-max-output-tokens",
        type=int,
        default=3200,
        help="Max output tokens for optimize_solution_poml.py (default: 3200).",
    )
    parser.add_argument(
        "--repair-prompt",
        default="poml/repair.poml",
        help="Prompt template for repair_solution_poml.py.",
    )
    parser.add_argument(
        "--repair-model",
        help="Model for repair_solution_poml.py (default: solver model)",
    )
    parser.add_argument(
        "--repair-max-output-tokens",
        type=int,
        default=3200,
        help="Max output tokens for repair_solution_poml.py (default: 3200).",
    )
    parser.add_argument(
        "--repair-vars",
        help="JSON string of extra template variables for repair_solution_poml.py.",
    )
    parser.add_argument(
        "--max-repair-attempts",
        type=int,
        default=2,
        help="Number of automated repair attempts before aborting (default: 2).",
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

    ready_path = _abs(args.ready_path) if args.ready_path else None
    solver_out = _abs(args.solver_out) if args.solver_out else None
    optimizer_out = _abs(args.optimizer_out) if args.optimizer_out else None
    examples_path = problem_md.with_name(f"{problem_md.stem}.examples.json")
    problem_only_path = problem_md.with_name(f"{problem_md.stem}.problem.md")
    example_md_path = problem_md.with_name(f"{problem_md.stem}.example.md")

    designer_prompt = (
        _abs(args.designer_prompt) or (REPO_ROOT / args.designer_prompt).resolve()
    )
    solver_prompt = (
        _abs(args.solver_prompt) or (REPO_ROOT / args.solver_prompt).resolve()
    )
    optimizer_prompt = (
        _abs(args.optimizer_prompt) or (REPO_ROOT / args.optimizer_prompt).resolve()
    )
    repair_prompt = (
        _abs(args.repair_prompt) or (REPO_ROOT / args.repair_prompt).resolve()
    )
    repair_model = args.repair_model or args.solver_model

    runs_root = _abs(args.runs_dir) or (REPO_ROOT / args.runs_dir).resolve()
    runs_root.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = runs_root / f"{args.stem}-{timestamp}"
    run_dir.mkdir(parents=True, exist_ok=False)
    artifacts_dir = run_dir / "artifacts"
    logs_dir = run_dir / "logs"
    final_dir = run_dir / "final"
    artifacts_dir.mkdir()
    logs_dir.mkdir()
    final_dir.mkdir()

    if ready_path is None:
        ready_path = problem_md.with_name("ready_for_development.md")
    if solver_out is None:
        solver_out = problem_md.with_name("solution.py")
    if optimizer_out is None:
        optimizer_out = problem_md.with_name("optimized_solution.py")

    meta = {
        "stem": args.stem,
        "timestamp": timestamp,
        "paths": {
            "image": str(image_path),
            "problem_md": str(problem_md),
            "problem_statement": str(problem_only_path),
            "examples_markdown": str(example_md_path),
            "examples_json": str(examples_path),
            "design": str(problem_md.with_suffix(".design.md")),
            "ready": str(ready_path),
            "solver": str(solver_out),
            "optimized": str(optimizer_out),
        },
        "models": {
            "solver": args.solver_model,
            "optimizer": args.optimizer_model,
            "repair": repair_model,
        },
        "prompts": {
            "designer": str(designer_prompt),
            "solver": str(solver_prompt),
            "optimizer": str(optimizer_prompt),
            "repair": str(repair_prompt),
        },
        "flags": {
            "skip_ocr": args.skip_ocr,
            "skip_benchmark": args.skip_benchmark,
            "confirm": args.confirm,
        },
        "verification": {"attempts": []},
        "benchmark": {},
        "run_dir": str(run_dir),
        "artifacts_dir": str(artifacts_dir),
        "logs_dir": str(logs_dir),
        "final_dir": str(final_dir),
    }

    meta_path = run_dir / "meta.json"

    def write_meta() -> None:
        meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    write_meta()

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
        result, duration = _run_stage("OCR extraction", ocr_cmd)
        _record_step(meta, "ocr", ocr_cmd, result, duration)
        write_meta()
        if result.returncode != 0:
            write_meta()
            _handle_failure("OCR extraction", result)
        if not problem_md.exists():
            print(f"[error] Expected OCR output {problem_md} was not created.")
            meta.setdefault("steps", {}).setdefault("ocr", {}).update(
                {"status": "missing_output"}
            )
            write_meta()
            raise SystemExit(1)
    else:
        if not problem_md.exists():
            print(
                f"[error] --skip-ocr requested but markdown file {problem_md} does not exist."
            )
            meta.setdefault("steps", {})["ocr"] = {"status": "missing_input"}
            write_meta()
            raise SystemExit(1)
        meta.setdefault("steps", {})["ocr"] = {"status": "skipped"}
        write_meta()

    _copy_artifact(image_path, artifacts_dir)
    _copy_artifact(problem_md, artifacts_dir)

    # 2) Markdown splitter
    splitter_cmd = [
        PYTHON,
        "-m",
        SPLITTER_MODULE,
        str(problem_md),
    ]
    result, duration = _run_stage("Split markdown into problem/example", splitter_cmd)
    _record_step(meta, "split", splitter_cmd, result, duration)
    write_meta()
    if result.returncode != 0:
        write_meta()
        _handle_failure("Split markdown into problem/example", result)

    for candidate in (problem_only_path, example_md_path, examples_path):
        _copy_artifact(candidate, artifacts_dir)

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
    result, duration = _run_stage("Generate design spec", designer_cmd)
    _record_step(meta, "design", designer_cmd, result, duration)
    write_meta()
    design_path = problem_md.with_suffix(".design.md")
    if result.returncode != 0:
        write_meta()
        _handle_failure("Generate design spec", result)
    if not design_path.exists():
        print(f"[error] Expected design spec {design_path} was not created.")
        write_meta()
        raise SystemExit(1)
    meta["paths"]["design"] = str(design_path)
    _copy_artifact(design_path, artifacts_dir)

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
    result, duration = _run_stage("Build ready_for_development.md", stack_cmd)
    _record_step(meta, "stack", stack_cmd, result, duration)
    write_meta()
    if result.returncode != 0:
        write_meta()
        _handle_failure("Build ready_for_development.md", result)
    if not ready_path.exists():
        print(f"[error] Expected ready document {ready_path} was not created.")
        write_meta()
        raise SystemExit(1)
    meta["paths"]["ready"] = str(ready_path)
    _copy_artifact(ready_path, artifacts_dir)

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
    result, duration = _run_stage("Generate baseline solution", solver_cmd)
    _record_step(meta, "solve", solver_cmd, result, duration)
    write_meta()
    if result.returncode != 0:
        write_meta()
        _handle_failure("Generate baseline solution", result)
    if not solver_out.exists():
        print(f"[error] Expected solver output {solver_out} was not created.")
        write_meta()
        raise SystemExit(1)
    meta["paths"]["solver"] = str(solver_out)
    _copy_artifact(solver_out, artifacts_dir)

    # 6) Verification with optional repair loop
    max_repair_attempts = max(0, args.max_repair_attempts)
    repair_attempts = 0
    verification_passed = False
    repair_vars = args.repair_vars
    while True:
        attempt = repair_attempts + 1
        verify_cmd = [
            PYTHON,
            "-m",
            VERIFIER_MODULE,
            "--file",
            str(solver_out),
        ]
        if examples_path.exists():
            verify_cmd += ["--examples", str(examples_path)]
        label = f"Verify solution attempt {attempt}"
        result, duration = _run_stage(label, verify_cmd, capture=True)
        verify_log = logs_dir / f"verify_attempt_{attempt}.log"
        log_text = (result.stdout or "") + (result.stderr or "")
        verify_log.write_text(log_text, encoding="utf-8")
        meta["verification"]["attempts"].append(
            {
                "attempt": attempt,
                "returncode": result.returncode,
                "log": str(verify_log),
            }
        )
        _record_step(meta, f"verify_{attempt}", verify_cmd, result, duration)
        write_meta()
        if result.returncode == 0:
            verification_passed = True
            meta["verification"]["status"] = "passed"
            write_meta()
            break
        if repair_attempts >= max_repair_attempts:
            meta["verification"]["status"] = "failed"
            write_meta()
            print(
                f"[error] Verification failed after {attempt} attempts. See {verify_log} for details.",
                file=sys.stderr,
            )
            _handle_failure(label, result)

        repair_attempts += 1
        repair_cmd = [
            PYTHON,
            "-m",
            REPAIR_MODULE,
            "--prompt",
            str(repair_prompt),
            "--context",
            str(ready_path),
            "--in",
            str(solver_out),
            "--error-file",
            str(verify_log),
            "--attempt",
            str(repair_attempts),
            "--model",
            repair_model,
            "--out",
            str(solver_out),
            "--max-output-tokens",
            str(args.repair_max_output_tokens),
        ]
        if repair_vars:
            repair_cmd += ["--vars", repair_vars]
        if not args.confirm:
            repair_cmd.append("--no-confirm")
        result_repair, duration_repair = _run_stage(
            f"Repair attempt {repair_attempts}", repair_cmd
        )
        _record_step(
            meta,
            f"repair_{repair_attempts}",
            repair_cmd,
            result_repair,
            duration_repair,
        )
        write_meta()
        if result_repair.returncode != 0:
            write_meta()
            _handle_failure(f"Repair attempt {repair_attempts}", result_repair)
        _copy_artifact(solver_out, artifacts_dir)

    if not verification_passed:
        meta["verification"]["status"] = "failed"
        write_meta()
        raise SystemExit(1)

    # 7) Optimize solution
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
    result, duration = _run_stage("Optimize solution", optimizer_cmd)
    _record_step(meta, "optimize", optimizer_cmd, result, duration)
    write_meta()
    if result.returncode != 0:
        write_meta()
        _handle_failure("Optimize solution", result)
    if not optimizer_out.exists():
        print(f"[error] Expected optimized output {optimizer_out} was not created.")
        write_meta()
        raise SystemExit(1)
    meta["paths"]["optimized"] = str(optimizer_out)
    _copy_artifact(optimizer_out, artifacts_dir)

    # 8) Benchmark solutions
    timing_report_txt = run_dir / "timing_report.txt"
    timing_report_json = run_dir / "timing_report.json"
    benchmark_data = None
    if not args.skip_benchmark:
        benchmark_cmd = [
            PYTHON,
            "-m",
            BENCHMARK_MODULE,
            "--solution",
            str(solver_out),
            "--optimized",
            str(optimizer_out),
            "--from-main",
            "--number",
            str(args.benchmark_number),
            "--repeats",
            str(args.benchmark_repeats),
            "--report-json",
            str(timing_report_json),
        ]
        if examples_path.exists():
            benchmark_cmd += ["--examples", str(examples_path)]
        result, duration = _run_stage("Benchmark solutions", benchmark_cmd, capture=True)
        _record_step(meta, "benchmark", benchmark_cmd, result, duration)
        if result.stdout:
            timing_report_txt.write_text(result.stdout, encoding="utf-8")
        if result.returncode != 0:
            write_meta()
            _handle_failure("Benchmark solutions", result)
        if timing_report_json.exists():
            benchmark_data = json.loads(timing_report_json.read_text(encoding="utf-8"))
            meta["benchmark"] = benchmark_data
        _copy_artifact(timing_report_txt, artifacts_dir)
        _copy_artifact(timing_report_json, artifacts_dir)
    else:
        meta["benchmark"]["status"] = "skipped"

    winner_path = optimizer_out
    winner_name = "optimized"
    if benchmark_data and benchmark_data.get("winner") == "baseline":
        winner_path = solver_out
        winner_name = "baseline"
    meta["benchmark"]["winner"] = winner_name

    final_solution_path = final_dir / "solution.py"
    shutil.copy2(winner_path, final_solution_path)
    meta["final_solution"] = str(final_solution_path)
    write_meta()

    # Persist remaining artifacts
    for extra in [
        ready_path,
        solver_out,
        optimizer_out,
        examples_path,
        problem_only_path,
        example_md_path,
    ]:
        _copy_artifact(extra, artifacts_dir)

    print(f"\n[done] Pipeline completed successfully → {run_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
