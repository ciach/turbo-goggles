#!/usr/bin/env python3
"""Repair a failing solution.py using a POML prompt and OpenAI Responses API."""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Dict

from openai import OpenAI


def _render_template_str(template: str, variables: Dict[str, str]) -> str:
    def repl(match: re.Match) -> str:
        key = match.group(1).strip()
        return str(variables.get(key, match.group(0)))

    return re.sub(r"{{\s*([^}]+)\s*}}", repl, template)


def _extract_block(text: str, tag: str) -> str:
    match = re.search(rf"<{tag}>(.*?)</{tag}>", text, flags=re.DOTALL | re.IGNORECASE)
    return (match.group(1).strip() if match else "").strip()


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


def _load_error_text(error_path: Path | None, inline: str | None) -> str:
    if inline:
        return inline
    if error_path and error_path.exists():
        return error_path.read_text(encoding="utf-8")
    return ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True, help="Path to repair .poml template")
    ap.add_argument("--context", required=True, help="Path to ready_for_development.md")
    ap.add_argument("--in", dest="baseline", required=True, help="Path to failing solution.py")
    ap.add_argument("--error-file", help="Path to a text file containing the failure log")
    ap.add_argument("--error-text", help="Error text passed inline (overrides file)")
    ap.add_argument("--attempt", type=int, default=1, help="Repair attempt number (for prompt context)")
    ap.add_argument("--vars", help='Additional template variables as JSON string')
    ap.add_argument("--model", default="gpt-5-mini-2025-08-07")
    ap.add_argument("--max-output-tokens", type=int, default=3200)
    ap.add_argument("--out", default="solution.py", help="Output path (default: solution.py)")
    ap.add_argument(
        "--no-confirm",
        action="store_true",
        help="Skip interactive confirmation before sending to OpenAI",
    )
    args = ap.parse_args(argv)

    tmpl = Path(args.prompt).read_text(encoding="utf-8")
    context = Path(args.context).read_text(encoding="utf-8")
    baseline_code = Path(args.baseline).read_text(encoding="utf-8")
    error_text = _load_error_text(
        Path(args.error_file) if args.error_file else None, args.error_text
    )
    extra = json.loads(args.vars) if args.vars else {}
    variables: Dict[str, str] = {**extra}

    token_set = set(re.findall(r"{{\s*([^}\s]+)\s*}}", tmpl))

    ctx_aliases = [
        "context",
        "problem_ctx",
        "ready_for_development",
        "prompt",
        "ctx",
    ]
    for key in ctx_aliases:
        if key in token_set and key not in variables:
            variables[key] = context

    code_aliases = [
        "baseline_code",
        "baseline",
        "baseline_python",
        "code",
    ]
    for key in code_aliases:
        if key in token_set and key not in variables:
            variables[key] = baseline_code

    error_aliases = [
        "error_log",
        "error_text",
        "failure",
        "traceback",
    ]
    for key in error_aliases:
        if key in token_set and key not in variables:
            variables[key] = error_text

    if "attempt" in token_set and "attempt" not in variables:
        variables["attempt"] = str(args.attempt)

    if "extra_hints" in token_set and "extra_hints" not in variables:
        variables["extra_hints"] = ""

    rendered = _render_template_str(tmpl, variables)
    system_msg = _extract_block(rendered, "system")
    user_msg = _extract_block(rendered, "user")
    if not user_msg:
        raise SystemExit("Repair POML must include a <user></user> block")

    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

    if not args.no_confirm:
        term_width = 80
        try:
            import shutil as _shutil

            term_width = max(60, min(160, _shutil.get_terminal_size((80, 20)).columns))
        except Exception:
            pass
        sep = "=" * term_width
        print("\n" + sep)
        print("REPAIR PROMPT PREVIEW".center(term_width))
        print(sep)
        if system_msg:
            print("\n<system>\n" + "-" * term_width)
            print(system_msg)
        print("\n<user>\n" + "-" * term_width)
        print(user_msg)
        print(sep + "\n")
        try:
            ans = input("Press ENTER to send repair prompt, or type 'q' to cancel: ")
            if ans.strip().lower() in {"q", "quit", "n", "no", "cancel"}:
                print("Repair cancelled by user.")
                return 130
        except (KeyboardInterrupt, EOFError):
            print("Repair cancelled (interrupt/EOF).")
            return 130

    resp = client.responses.create(
        model=args.model,
        instructions=system_msg or None,
        input=user_msg,
        max_output_tokens=args.max_output_tokens,
    )

    out_text = _extract_text_from_response(resp)
    if not out_text:
        print("[warn] Empty response produced; aborting repair.")
        return 1

    match = re.search(r"```(?:python)?\s*([\s\S]*?)```", out_text, flags=re.IGNORECASE)
    code = (match.group(1) if match else out_text).strip()
    Path(args.out).write_text(code + ("" if code.endswith("\n") else "\n"), encoding="utf-8")
    print(f"[ok] Repaired code written to {Path(args.out).resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
