#!/usr/bin/env python3
"""
optimize_solution_poml.py — Render an optimizer POML and call OpenAI to produce optimized_solution.py

Usage:
  python optimize_solution_poml.py --prompt poml/optimizer.poml --context ready_for_development.md \
      --in solution.py --model gpt-5-mini-2025-08-07 --out optimized_solution.py

Env:
  OPENAI_API_KEY (required)
"""
import argparse
import os
import re
import json
from pathlib import Path
from typing import Dict
from openai import OpenAI


def _render_template_str(template: str, variables: Dict[str, str]) -> str:
    # Very small Mustache-style replacement: {{ var }}
    def repl(m):
        key = m.group(1).strip()
        return str(variables.get(key, m.group(0)))

    import re as _re

    return _re.sub(r"{{\s*([^}]+)\s*}}", repl, template)


def _extract_block(text: str, tag: str) -> str:
    import re as _re

    m = _re.search(rf"<{tag}>(.*?)</{tag}>", text, flags=_re.DOTALL | _re.IGNORECASE)
    return (m.group(1).strip() if m else "").strip()


def _extract_text_from_response(resp):
    text = getattr(resp, "output_text", None)
    if text:
        return text
    try:
        out = getattr(resp, "output", None)
        if out:
            parts = []
            for item in out:
                content = getattr(item, "content", None)
                if isinstance(content, list):
                    for seg in content:
                        t = getattr(seg, "text", None)
                        if t:
                            parts.append(t)
                t2 = getattr(item, "text", None)
                if t2:
                    parts.append(t2)
            if parts:
                return "".join(parts)
    except Exception:
        pass
    try:
        return resp.choices[0].message.content
    except Exception:
        pass
    return ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True, help="Path to optimizer .poml template")
    ap.add_argument("--context", required=True, help="Path to ready_for_development.md")
    ap.add_argument(
        "--in", dest="baseline", required=True, help="Path to baseline solution.py"
    )
    ap.add_argument(
        "--vars", help='Additional variables as JSON (e.g. {"notes":"keep __main__"})'
    )
    ap.add_argument("--model", default="gpt-5-mini-2025-08-07")
    ap.add_argument("--max-output-tokens", type=int, default=3200)
    ap.add_argument("--out", default="optimized_solution.py")
    ap.add_argument(
        "--no-confirm",
        action="store_true",
        help="Skip interactive confirmation before sending to OpenAI (useful for CI)",
    )
    args = ap.parse_args(argv)

    tmpl = Path(args.prompt).read_text(encoding="utf-8")
    context = Path(args.context).read_text(encoding="utf-8")
    baseline_code = Path(args.baseline).read_text(encoding="utf-8")
    extra = json.loads(args.vars) if args.vars else {}
    variables = {**extra}

    import re as _re

    token_set = set(_re.findall(r"{{\s*([^}\s]+)\s*}}", tmpl))

    # Auto-bind context to common keys
    ctx_aliases = [
        "context",
        "problem_ctx",
        "problem_context",
        "ready_for_development",
        "prompt",
        "ctx",
        "input_ctx",
    ]
    for key in ctx_aliases:
        if key in token_set and key not in variables:
            variables[key] = context

    # Auto-bind baseline code to common keys
    base_aliases = [
        "baseline_code",
        "baseline",
        "baseline_impl",
        "baseline_python",
        "code",
    ]
    for key in base_aliases:
        if key in token_set and key not in variables:
            variables[key] = baseline_code

    # Defaults
    if "extra_hints" in token_set and "extra_hints" not in variables:
        variables["extra_hints"] = ""

    rendered = _render_template_str(tmpl, variables)
    system_msg = _extract_block(rendered, "system")
    user_msg = _extract_block(rendered, "user")
    if not user_msg:
        raise SystemExit("POML must include a <user></user> block")

    # === Preview rendered prompt before sending ===
    term_width = 80
    try:
        import shutil as _shutil

        term_width = max(60, min(160, _shutil.get_terminal_size((80, 20)).columns))
    except Exception:
        pass

    sep = "=" * term_width
    print("\n" + sep)
    print("POML RENDER PREVIEW".center(term_width))
    print(sep)
    if system_msg:
        print("\n<system>\n" + "-" * term_width)
        print(system_msg)
    print("\n<user>\n" + "-" * term_width)
    print(user_msg)
    print(sep + "\n")

    if not args.no_confirm:
        try:
            _ans = (
                input("Press ENTER to submit to OpenAI, or type 'q' to cancel: ")
                .strip()
                .lower()
            )
            if _ans in {"q", "quit", "n", "no", "cancel"}:
                print("Cancelled by user. Nothing sent.")
                return 130
        except (KeyboardInterrupt, EOFError):
            print("\nNo confirmation (interrupt/EOF). Cancelled.")
            return 130

    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    resp = client.responses.create(
        model=args.model,
        instructions=system_msg or None,
        input=user_msg,
        max_output_tokens=args.max_output_tokens,
    )

    out_text = _extract_text_from_response(resp)
    if not out_text:
        try:
            print("[warn] Empty text. Raw response follows:")
            if hasattr(resp, "model_dump_json"):
                print(resp.model_dump_json(indent=2))
            else:
                print(resp)
        except Exception:
            pass
        raise SystemExit("OpenAI returned empty response.")

    m = re.search(r"```(?:python)?\s*([\s\S]*?)```", out_text, flags=re.IGNORECASE)
    code = (m.group(1) if m else out_text).strip()
    Path(args.out).write_text(
        code + ("" if code.endswith("\n") else "\n"), encoding="utf-8"
    )
    print(f"[ok] Wrote {Path(args.out).resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
