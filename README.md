# algoAgent2025v4

Automates the end-to-end workflow for turning competitive-programming problem images into benchmarked Python solutions. The repository wraps OCR, problem normalization, design ideation, code generation, iterative optimization, and timing comparisons behind a single pipeline command while keeping each stage accessible as standalone tools.

## Requirements
- Python 3.10+
- OpenAI API access (`OPENAI_API_KEY`), optional `OPENAI_MODEL`/`OPENAI_VISION_MODEL`
- (Optional) Ollama vision endpoint (`OLLAMA_HOST`, `OLLAMA_MODEL`) for local OCR fallback
- Python packages: `openai`, `pillow`, `requests` (install with `pip install openai pillow requests`)

## Quick Start
1. Create a virtual environment and install dependencies.
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install openai pillow requests
   ```
2. Export required environment variables, at minimum `OPENAI_API_KEY`.
3. Run the automated pipeline, pointing to your problem screenshot.
   ```bash
   python3 pipeline.py day11 --image outputs/day11/day11.png
   ```
   The pipeline performs OCR, splits the Markdown, generates a design spec, builds `ready_for_development.md`, produces `solution.py` and `optimized_solution.py` (non-interactively with `--no-confirm`), and benchmarks them if JSON examples are available.

## Manual Workflow
Each stage is available as a module entry point:
- OCR to Markdown: `python -m ocr.ocr_extract <image> --engine openai`
- Normalize problem text: `python -m splitter.md_splitter <problem.md>`
- Draft design spec: `python -m algo_designer.designer <problem.md> --prompt poml/algo_designer.poml`
- Stack problem + design: `python -m stack_ready.stack_ready --problem-file <problem.md> --design-file <design.md> --out ready_for_development.md`
- Generate baseline solver: `python -m generate_solution.generate_solution_poml --prompt poml/solver.poml --context ready_for_development.md --out solution.py --no-confirm`
- Optimize solver: `python -m optimize_solution.optimize_solution_poml --prompt poml/optimizer.poml --context ready_for_development.md --in solution.py --out optimized_solution.py --no-confirm`
- Benchmark implementations: `python -m benchmark_solutions.benchmark_solutions --examples outputs/day11/day11.examples.json --number 20000 --repeats 5`

## Directory Guide
- `ocr/` – OCR extraction utilities targeting OpenAI or Ollama vision models.
- `splitter/` – Markdown splitter that isolates problem statements and structured examples.
- `algo_designer/` – LLM-driven design spec generator.
- `generate_solution/` & `optimize_solution/` – POML-based prompt renderers that call the OpenAI Responses API to produce and refine code.
- `stack_ready/` – Helper to build the canonical `ready_for_development.md` handoff file.
- `benchmark_solutions/` – Timeit harness for comparing baseline vs optimized solutions.
- `poml/` – Prompt templates consumed by the generation/optimization scripts.
- `outputs/` – Default location for OCR and design artifacts (organized per problem).

## Benchmarking Options
`benchmark_solutions` automatically pulls arguments from `--examples` JSON and treats objects with `input` dictionaries as keyword arguments. You can also add literal calls inside each solver’s `__main__` block and invoke `--from-main` to reuse them. Use `--skip-benchmark` on the pipeline if your problem lacks runnable examples.

## Contributing & Operational Notes
- Follow `AGENTS.md` for contributor etiquette, code style, and commit conventions.
- Temporary artefacts such as generated solutions or JSON fixtures should remain in `outputs/` or be `.gitignore`d locally.
- Model prompts live under `poml/`; edit them cautiously and rerun the pipeline to validate downstream impacts.

