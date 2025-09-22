# algoAgent2025v4

Automates the end-to-end workflow for turning competitive-programming problem images into benchmarked Python solutions. The repository wraps OCR, problem normalization, design ideation, code generation, iterative optimization, and timing comparisons behind a single pipeline command while keeping each stage accessible as standalone tools.

## Requirements
- Python 3.10+
- OpenAI API access (`OPENAI_API_KEY`), optional `OPENAI_MODEL`/`OPENAI_VISION_MODEL`
- (Optional) Ollama vision endpoint (`OLLAMA_HOST`, `OLLAMA_MODEL`) for local OCR fallback
- Python packages: `openai`, `pillow`, `requests` (install with `pip install openai pillow requests`)

## Quick Start
1. Create a virtual environment and install dependencies from `requirements.txt`.
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
2. Export required environment variables, at minimum `OPENAI_API_KEY`.
3. Run the automated pipeline from the repo root, pointing to your problem screenshot (commonly stored under `outputs/<stem>/<stem>.png`).
   ```bash
   python3 pipeline.py day11 --image outputs/day11/day11.png
   ```
   The pipeline performs OCR, splits the Markdown, generates a design spec, builds `ready_for_development.md`, verifies and repairs `solution.py` if needed, optimizes it, and benchmarks the implementations when JSON examples are available. All intermediate files (ready context, solver, optimized solver) are saved alongside the problem markdown (e.g., `outputs/day11/`), and results are archived under `runs/day11-<timestamp>/` (artifacts, logs, final winner, and telemetry).

### What the Pipeline Does
1. OCRs the image (OpenAI or Ollama).
2. Splits the resulting Markdown into `*.problem.md`, `*.example.md`, and `*.examples.json` inside `outputs/<stem>/`.
3. Drafts a design spec alongside the Markdown.
4. Builds `ready_for_development.md` by explicitly combining the problem and design files.
5. Generates a baseline Python solution via the solver POML (non-interactive by default).
6. Runs the verifier against JSON examples and `__main__`, invoking the repair POML loop on failures.
7. Optimizes the verified solution via the optimizer POML.
8. Benchmarks both implementations using structured examples (skipping automatically if none exist) and records JSON + text reports.

Useful flags:
- `--skip-ocr` to reuse an existing Markdown file.
- `--skip-benchmark` to end after solution generation.
- `--confirm` to require manual approval before OpenAI calls.
- Override prompts, models, or output paths with the corresponding `--*-prompt`, `--*-model`, and `--*-out` switches.
- `--max-repair-attempts`, `--repair-prompt`, `--repair-model`, and `--repair-vars` to tune the automated repair loop.

## Manual Workflow
Each stage is available as a module entry point:
- OCR to Markdown: `python -m ocr.ocr_extract <image> --engine openai`
- Normalize problem text: `python -m splitter.md_splitter <problem.md>`
- Draft design spec: `python -m algo_designer.designer <problem.md> --prompt poml/algo_designer.poml`
- Stack problem + design: `python -m stack_ready.stack_ready --problem-file <problem.md> --design-file <design.md> --out ready_for_development.md`
- Generate baseline solver: `python -m generate_solution.generate_solution_poml --prompt poml/solver.poml --context ready_for_development.md --out solution.py --no-confirm`
- Verify & smoke test: `python -m tools.verifier --file solution.py --examples outputs/day11/day11.examples.json`
- Repair failures (optional): `python -m repair_solution.repair_solution_poml --prompt poml/repair.poml --context ready_for_development.md --in solution.py --error-file logs/verify_attempt_1.log --out solution.py --no-confirm`
- Optimize solver: `python -m optimize_solution.optimize_solution_poml --prompt poml/optimizer.poml --context ready_for_development.md --in solution.py --out optimized_solution.py --no-confirm`
- Benchmark implementations: `python -m benchmark_solutions.benchmark_solutions --examples outputs/day11/day11.examples.json --number 20000 --repeats 5`

## Directory Guide
- `ocr/` – OCR extraction utilities targeting OpenAI or Ollama vision models.
- `splitter/` – Markdown splitter that isolates problem statements and structured examples.
- `algo_designer/` – LLM-driven design spec generator.
- `generate_solution/` & `optimize_solution/` – POML-based prompt renderers that call the OpenAI Responses API to produce and refine code.
- `repair_solution/` – Repair prompts and tooling used when verification fails.
- `stack_ready/` – Helper to build the canonical `ready_for_development.md` handoff file.
- `benchmark_solutions/` – Timeit harness for comparing baseline vs optimized solutions.
- `tools/` – Verification utilities and other orchestration helpers.
- `poml/` – Prompt templates consumed by the generation/optimization scripts.
- `outputs/` – Default location for OCR and design artifacts (organized per problem).
- `runs/` – Timestamped run directories capturing artifacts, logs, telemetry, and the chosen final solution.

## Benchmarking Options
`benchmark_solutions` automatically pulls arguments from `--examples` JSON (including keyword arguments when `input` is a dict). You can also add literal calls inside each solver’s `__main__` block and invoke `--from-main` to reuse them. Use `--skip-benchmark` on the pipeline if your problem lacks runnable examples.

## Run Artifacts & Telemetry
- Every pipeline invocation creates `runs/<stem>-<timestamp>/` containing:
  - `artifacts/` with copies of the OCR output, split markdown, design spec, ready context, generated solvers, and timing reports.
  - `logs/` with verification logs (`verify_attempt_*.log`) and any future diagnostics.
  - `final/solution.py` with the benchmark winner (baseline or optimized).
  - `timing_report.txt` and `timing_report.json` summarising benchmark results when available.
  - `meta.json` capturing prompts, models, flags, durations, and verification outcomes.

## Contributing & Operational Notes
- Follow `AGENTS.md` for contributor etiquette, code style, and commit conventions.
- Temporary artefacts such as generated solutions or JSON fixtures should remain in `outputs/` or be `.gitignore`d locally.
- Model prompts live under `poml/`; edit them cautiously and rerun the pipeline to validate downstream impacts.
