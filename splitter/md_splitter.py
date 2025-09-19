#!/usr/bin/env python3
"""
split_with_openai.py — Split a Markdown problem into problem/example using OpenAI,
and extract structured Input/Output pairs from the examples.

Requirements:
  pip install openai>=1.0

Environment:
  OPENAI_API_KEY  (required)
  OPENAI_MODEL    (optional; default: gpt-4o)

Usage:
  python split_with_openai.py steaks.md
  python split_with_openai.py steaks.md --model gpt-4o-mini --out-dir out/
  python split_with_openai.py doc.md --dry-run   # print outputs to stdout, do not write
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, Any, List, Optional

# -------------------- LLM prompt --------------------

SPLIT_AND_EXTRACT_PROMPT = """You are a careful information extractor.
INPUT: A Markdown document describing a programming problem, usually with examples.

TASKS:
1) SPLIT the document into exactly two parts:
   - "problem_markdown": ONLY the problem statement, constraints, hints, and notes. EXCLUDE examples.
   - "example_markdown": ONLY the example section(s) with input/output pairs.

2) EXTRACT all Input/Output PAIRS as structured JSON in an array "examples".
   Each element MUST be:
   {
     "input": <JSON value>,
     "output": <JSON value>
   }

RULES:
- Parse inputs/outputs into real JSON types when possible (arrays, numbers, strings).
- Preserve Markdown formatting for both problem_markdown and example_markdown.
- If no examples exist, return "example_markdown": "" and "examples": [].
- Do NOT include explanations or commentary.
- Return STRICT JSON ONLY, no code fences, no extra text.
"""

# -------------------- OpenAI helpers --------------------


def call_openai_split(markdown_text: str, model: Optional[str]) -> Dict[str, Any]:
    from openai import OpenAI

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")
    model = model or os.environ.get("OPENAI_MODEL", "gpt-4o")
    client = OpenAI(api_key=api_key)

    prompt = (
        SPLIT_AND_EXTRACT_PROMPT + "\n\n---\nMARKDOWN TO PROCESS:\n" + markdown_text
    )
    resp = client.responses.create(
        model=model,
        input=[{"role": "user", "content": [{"type": "input_text", "text": prompt}]}],
        max_output_tokens=4000,
    )

    txt = None
    if hasattr(resp, "output") and resp.output:
        parts = [
            it.text for it in resp.output if getattr(it, "type", "") == "output_text"
        ]
        if parts:
            txt = "".join(parts)
    if txt is None and getattr(resp, "output_text", None):
        txt = resp.output_text
    if txt is None and getattr(resp, "choices", None):
        try:
            txt = resp.choices[0].message.content
        except Exception:
            pass
    if not txt:
        raise RuntimeError("OpenAI returned an empty response.")

    return parse_json_lenient(txt)


def parse_json_lenient(s: str) -> Dict[str, Any]:
    s = s.strip()
    try:
        return json.loads(s)
    except Exception:
        pass
    m = re.search(r"\{[\s\S]*\}", s)
    if m:
        return json.loads(m.group(0))
    raise ValueError("Could not parse JSON from model response.")


# -------------------- IO helpers --------------------


def write_outputs(
    src_path: Path,
    out_dir: Optional[Path],
    problem_md: str,
    example_md: str,
    examples: List[Dict[str, Any]],
    dry_run: bool = False,
) -> None:
    base_dir = out_dir or src_path.parent
    base_stem = src_path.stem

    problem_path = base_dir / f"{base_stem}.problem.md"
    example_path = base_dir / f"{base_stem}.example.md"
    examples_path = base_dir / f"{base_stem}.examples.json"

    if dry_run:
        print(f"\n===== {problem_path.name} =====\n{problem_md}")
        print(f"\n===== {example_path.name} =====\n{example_md}")
        print(
            f"\n===== {examples_path.name} =====\n{json.dumps(examples, ensure_ascii=False, indent=2)}"
        )
        return

    base_dir.mkdir(parents=True, exist_ok=True)
    problem_path.write_text(
        problem_md if problem_md.endswith("\n") else problem_md + "\n", encoding="utf-8"
    )
    example_path.write_text(
        example_md if example_md.endswith("\n") else example_md + "\n", encoding="utf-8"
    )
    examples_path.write_text(
        json.dumps(examples, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"[ok] Wrote {problem_path}")
    print(f"[ok] Wrote {example_path}")
    print(f"[ok] Wrote {examples_path}")


# -------------------- Main --------------------


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Split Markdown into problem/example using OpenAI and extract Input/Output pairs."
    )
    ap.add_argument("md_file", help="Path to the Markdown file")
    ap.add_argument("--model", help="OpenAI model (default: gpt-4o or $OPENAI_MODEL)")
    ap.add_argument("--out-dir", help="Output directory")
    ap.add_argument(
        "--dry-run", action="store_true", help="Print results instead of writing files"
    )
    args = ap.parse_args(argv)

    md_path = Path(args.md_file)
    if not md_path.exists():
        print(f"[error] not found: {md_path}", file=sys.stderr)
        return 1

    text = md_path.read_text(encoding="utf-8")
    try:
        result = call_openai_split(text, args.model)
    except Exception as e:
        print(f"[error] OpenAI call failed: {e}", file=sys.stderr)
        return 1

    problem_md = str(result.get("problem_markdown", "") or "").strip()
    example_md = str(result.get("example_markdown", "") or "").strip()
    examples = result.get("examples", [])
    if not isinstance(examples, list):
        examples = []

    # Sanitize examples
    clean_examples = []
    for ex in examples:
        if not isinstance(ex, dict):
            continue
        clean_examples.append(
            {
                "input": ex.get("input"),
                "output": ex.get("output"),
            }
        )

    write_outputs(
        src_path=md_path,
        out_dir=Path(args.out_dir) if args.out_dir else None,
        problem_md=problem_md,
        example_md=example_md,
        examples=clean_examples,
        dry_run=args.dry_run,
    )
    return 0


def run_splitter(argv=None) -> int:
    """Run the Markdown splitter process with the given command-line arguments."""
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(run_splitter())
