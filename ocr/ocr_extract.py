#!/usr/bin/env python3
"""
ocr_extract.py — Extract text from images to Markdown using either OpenAI API (vision)
or a local Ollama vision model. Works with most common image formats.

Usage:
  uv run python ocr_extract.py image1.png image2.jpg --engine auto
  python ocr_extract.py scans/*.png --engine openai --model gpt-4o
  python ocr_extract.py doc.jpg --engine ollama --model granite3.2-vision:2b

Environment:
  OPENAI_API_KEY           # required if --engine openai or --engine auto and OpenAI is chosen
  OPENAI_VISION_MODEL      # optional (default: gpt-4o)
  OLLAMA_HOST              # optional (default: http://192.168.1.170:11434)
  OLLAMA_MODEL             # optional (default: granite3.2-vision:2b)
  OUTPUT_DIR               # optional (default: alongside each image)

Notes:
- OpenAI path uses the Responses API with an input image.
- Ollama path uses the /api/chat endpoint with images (base64).
- Output file is <image_stem>.md by default.
"""

import argparse
import base64
import json
import mimetypes
import os
import sys
from pathlib import Path

from typing import List, Optional

try:
    from PIL import Image
except Exception as e:
    print("Pillow is required. Install with: pip install pillow", file=sys.stderr)
    raise


def img_to_base64_data_url(img_path: Path) -> str:
    """Read image and return a data URL string (e.g., 'data:image/png;base64,...')."""
    mime, _ = mimetypes.guess_type(str(img_path))
    if mime is None:
        # Fallback to png if unknown
        mime = "image/png"
    with open(img_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def img_to_base64(img_path: Path) -> str:
    """Read image and return base64 string only (for Ollama)."""
    with open(img_path, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def ensure_output_dir(out_dir: Optional[Path], sample_path: Path) -> Path:
    if out_dir:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        return Path(out_dir)
    return sample_path.parent


OPENAI_PROMPT = """You are an OCR assistant.
Extract all textual content from the image verbatim and return it **only** as clean Markdown.
Guidelines:
- Preserve original line breaks, lists, tables, headings.
- Do not add commentary, translations, or explanations—just the extracted text in Markdown.
"""


def extract_with_openai(image_path: Path, model: Optional[str]) -> str:
    import os
    from openai import OpenAI  # pip install openai>=1.0

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")

    model = model or os.environ.get("OPENAI_VISION_MODEL", "gpt-4o")

    client = OpenAI(api_key=api_key)

    data_url = img_to_base64_data_url(image_path)

    # Responses API with multimodal input (text + image)
    resp = client.responses.create(
        model=model,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": OPENAI_PROMPT},
                    {"type": "input_image", "image_url": data_url},
                ],
            }
        ],
        max_output_tokens=4000,
    )

    # Consolidate all output_text chunks if present
    if hasattr(resp, "output") and resp.output:
        # Newer SDKs: concatenate output_text items
        chunks = []
        for item in resp.output:
            if item.type == "output_text":
                chunks.append(item.text)
        if chunks:
            return "".join(chunks).strip()

    # Fallback: some SDKs return top-level .output_text
    if getattr(resp, "output_text", None):
        return resp.output_text.strip()

    # Last resort: try choices/message schema (older SDKs)
    if getattr(resp, "choices", None):
        try:
            return resp.choices[0].message.content.strip()
        except Exception:
            pass

    raise RuntimeError("Unexpected OpenAI response format; could not extract text.")


def extract_with_ollama(
    image_path: Path, model: Optional[str], host: Optional[str]
) -> str:
    import requests  # pip install requests

    host = host or os.environ.get("OLLAMA_HOST", "http://192.168.1.170:11434")
    model = model or os.environ.get("OLLAMA_MODEL", "granite3.2-vision:2b")

    b64 = img_to_base64(image_path)

    # Using chat endpoint to support images
    url = f"{host.rstrip('/')}/api/chat"
    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": OPENAI_PROMPT,
                "images": [b64],
            }
        ],
        "stream": False,
        # Optionally you can tune temperature etc.
    }

    r = requests.post(url, json=payload, timeout=120)
    r.raise_for_status()
    data = r.json()

    # Ollama chat response format
    try:
        msgs = data.get("message", {}).get("content", "")
        if isinstance(msgs, str):
            return msgs.strip()
    except Exception:
        pass

    # Some versions return "messages" list
    if "messages" in data and isinstance(data["messages"], list):
        texts = [
            m.get("content", "")
            for m in data["messages"]
            if m.get("role") == "assistant"
        ]
        if texts:
            return "\n".join(texts).strip()

    # Fallback: try "response"
    if "response" in data and isinstance(data["response"], str):
        return data["response"].strip()

    raise RuntimeError(f"Unexpected Ollama response format: {json.dumps(data)[:500]}")


def main(argv: List[str]) -> int:
    p = argparse.ArgumentParser(
        description="Extract text from images into Markdown using OpenAI or Ollama."
    )
    p.add_argument(
        "images",
        nargs="+",
        help="Path(s) to image files (png, jpg, jpeg, webp, tiff, pdf (first page only if rasterized), etc.)",
    )
    p.add_argument(
        "--engine",
        choices=["auto", "openai", "ollama"],
        default="auto",
        help="Which engine to use.",
    )
    p.add_argument(
        "--model", help="Model name override (OpenAI or Ollama depending on engine)."
    )
    p.add_argument(
        "--ollama-host", help="Ollama host (default: http://192.168.1.170:11434)"
    )
    p.add_argument(
        "--output-dir",
        help="Directory to write .md outputs (default: alongside each image)",
    )
    args = p.parse_args(argv)

    # Decide engine in auto mode
    engine = args.engine
    if engine == "auto":
        # Prefer OpenAI if key present, else Ollama
        engine = "openai" if os.environ.get("OPENAI_API_KEY") else "ollama"

    errors = []
    for img in args.images:
        img_path = Path(img)
        if not img_path.exists():
            print(f"[skip] Not found: {img_path}", file=sys.stderr)
            continue

        out_dir = ensure_output_dir(args.output_dir and Path(args.output_dir), img_path)
        out_path = out_dir / (img_path.stem + ".md")

        try:
            if engine == "openai":
                text_md = extract_with_openai(img_path, args.model)
            else:
                text_md = extract_with_ollama(img_path, args.model, args.ollama_host)
        except Exception as e:
            errors.append((str(img_path), str(e)))
            print(f"[error] {img_path}: {e}", file=sys.stderr)
            continue

        out_path.write_text(
            text_md if text_md.endswith("\n") else text_md + "\n", encoding="utf-8"
        )
        print(f"[ok] Wrote {out_path}")

    if errors:
        print("\nSome files failed:", file=sys.stderr)
        for path, err in errors:
            print(f"  - {path}: {err}", file=sys.stderr)
        return 1

    return 0


def run_ocr_extraction(argv: List[str]) -> int:
    """Run the OCR extraction process with the given command-line arguments."""
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
