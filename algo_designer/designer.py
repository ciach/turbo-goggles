#!/usr/bin/env python3
"""
algo_designer.py — Generate an algorithm design spec from a problem.md using OpenAI.

Input:  problem.md + optional algo_designer.poml (system prompt file)
Output: <problem>.design.md (design spec, not code)

Requirements:
  pip install openai>=1.0

Environment:
  OPENAI_API_KEY   (required)
  OPENAI_MODEL     (optional, default: gpt-4o)

Usage:
  python algo_designer.py steaks.problem.md
  python algo_designer.py myproblem.md --prompt algo_designer.poml --out out/
"""

import argparse
import os
import pathlib
from openai import OpenAI

DEFAULT_PROMPT = """You are an **Algorithm Designer Assistant**.
Your job is to take a problem statement and constraints and produce a **design spec** for solving it.
Do NOT provide code. Focus only on theory, rationale, and design.

Your output must include these sections:

1. **Problem Classification**
2. **Approach Rationale**
3. **Complexity Target**
4. **Key Data Structures**
5. **Proof Sketch of Correctness**
6. **Complexity Analysis** (worst/best/average)
7. **Pitfalls**
8. **Alternative Approaches**

Constraints:
- Never write code.
- Be precise and structured.
- Use clear bullet points and sections.
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Generate algorithm design spec from problem.md using OpenAI"
    )
    ap.add_argument("problem_file", help="Path to problem.md")
    ap.add_argument("--prompt", help="Custom system prompt file (default: built-in)")
    ap.add_argument("--model", help="OpenAI model (default: gpt-4o or $OPENAI_MODEL)")
    ap.add_argument("--out", help="Output directory (default: alongside input)")
    args = ap.parse_args(argv)

    # Read problem
    problem_path = pathlib.Path(args.problem_file)
    if not problem_path.exists():
        print(f"[error] not found: {problem_path}")
        return 1
    problem_text = problem_path.read_text(encoding="utf-8")

    # Load system prompt
    if args.prompt:
        system_prompt = pathlib.Path(args.prompt).read_text(encoding="utf-8")
    else:
        system_prompt = DEFAULT_PROMPT

    # Model
    model = args.model or os.environ.get("OPENAI_MODEL", "gpt-4o")

    # Call OpenAI
    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    user_prompt = f"Problem Statement:\n{problem_text}\n\nConstraints are included above. Please generate the full design spec."

    resp = client.responses.create(
        model=model,
        input=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_output_tokens=2000,
    )

    design_text = resp.output_text.strip()

    # Output file
    out_dir = pathlib.Path(args.out) if args.out else problem_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / (problem_path.stem + ".design.md")
    out_file.write_text(design_text + "\n", encoding="utf-8")

    print(f"[ok] Wrote {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
