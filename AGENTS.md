# Repository Guidelines

## Project Structure & Module Organization
- `ocr/` handles OCR extraction; prefers OpenAI vision but can fall back to Ollama. Outputs Markdown per image.
- `splitter/` normalizes markdown problem statements before design prompting.
- `algo_designer/` generates `*.design.md` specs; `poml/` stores reusable prompt templates consumed by multiple scripts.
- Root-level scripts (`stack_ready.py`, `generate_solution_poml.py`, `optimize_solution_poml.py`) stage context, render prompts, and produce candidate solutions. `outputs/` is scratch space for run artifacts.

## Build, Test, and Development Commands
- `python ocr/ocr_extract.py day1.png --engine openai` extracts Markdown from screenshots (`OPENAI_API_KEY` required).
- `python splitter/md_splitter.py day1.md` cleans headings and sections for downstream prompts.
- `python algo_designer/designer.py day1.md --prompt poml/algo_designer.poml` drafts the design spec.
- `python stack_ready.py day1` bundles problem + design into `ready_for_development.md`.
- `python generate_solution_poml.py --context ready_for_development.md --prompt poml/solver.poml --out solution.py` writes the first-pass solver; follow with `python optimize_solution_poml.py --context ready_for_development.md --in solution.py --out optimized_solution.py` for refinement.
- `python benchmark_solutions.py --from-main --number 20000 --repeats 5` profiles `solution.py` vs `optimized_solution.py`; use `timing_comparison.py` for ad-hoc cases.

## Coding Style & Naming Conventions
- Python 3.11+, 4-space indents, and `snake_case` for functions/modules; reserve `PascalCase` for future classes.
- Keep module docstrings describing usage; CLIs expose a `main()` and end with `if __name__ == "__main__":`.
- Use type hints where practical and guard network calls with clear error messages. Prefer `Path` utilities over raw strings for filesystem work.

## Testing & Verification
- Each solver file should expose `solution()` plus illustrative `__main__` calls; they feed `--from-main` benchmarks.
- Expand coverage by adding JSON fixtures and running `benchmark_solutions.py` with representative inputs. Document any skipped edge cases in comments near the test data.
- Validate OCR/stack flows end-to-end by regenerating `ready_for_development.md` before large prompt edits.

## Commit & Pull Request Guidelines
- Match existing `type: summary` commits (e.g., `feat: add splitter heuristics`). Keep subjects ≤72 chars and describe intent, not mechanics.
- Squash noisy experiment commits locally; PRs should reference tracked issues or link to the originating problem prompt.
- In PR descriptions, include: goal, testing evidence (`benchmark_solutions.py` output or manual checks), and any model/config changes. Add screenshots only if UI artifacts change.

## Environment & Secrets
- Export `OPENAI_API_KEY` before invoking OpenAI-backed scripts; optional `OPENAI_MODEL`/`OPENAI_VISION_MODEL` override defaults.
- For Ollama runs, set `OLLAMA_HOST` and `OLLAMA_MODEL`; confirm the model is already pulled on the target machine.
- Never commit keys, `.env` files, or run outputs containing proprietary prompts; add temporary files to your local gitignore if needed.


Next step: run python3 pipeline.py <stem> --image <path> once to generate a fresh runs/<stem>-<timestamp>/ and verify the new telemetry, logs, and final solver packaging.
