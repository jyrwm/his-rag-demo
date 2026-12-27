#!/usr/bin/env python3
"""chunk.py — M1.2 语义+章节切片器（方案 B）

策略：
  1. 按 Markdown heading (##/###/####) 分节；
  2. 每节内的段落合并为一个 chunk，记录章节路径（如 "总则 / 第一条"）；
  3. 若单节正文 > MAX_CHARS（默认 800 字），按句号/换行递归切分；
  4. 章节标题本身并入 chunk 文本（召回时带标题上下文）；
  5. 输出 JSONL：{id, source, section, chunk_index, char_offset, text, sha256}

用法：
  python3 scripts/chunk.py --input data/samples/ --output data/processed/chunks.jsonl
  python3 scripts/chunk.py --input data/samples/emr-regulation-sample.md --stdout
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

MAX_CHARS = 800
HEADING_RE = re.compile(r"^(#{2,4})\s+(.+?)\s*$")


def split_long(text: str, limit: int) -> list[str]:
    """超长段落按句号切，避免切断语义。"""
    if len(text) <= limit:
        return [text]
    parts = re.split(r"(?<=[。！？；\n])", text)
    chunks, buf = [], ""
    for p in parts:
        if len(buf) + len(p) > limit and buf:
            chunks.append(buf)
            buf = p
        else:
            buf += p
    if buf.strip():
        chunks.append(buf)
    return chunks


def chunk_markdown(text: str, source: str) -> list[dict]:
    lines = text.splitlines()
    section_stack: list[str] = []
    current_heading_level = 0
    current_heading_text = ""
    buf: list[str] = []
    char_offset = 0
    offset_running = 0
    chunks: list[dict] = []
    chunk_index = 0

    def flush():
        nonlocal chunk_index, buf, offset_running
        body = "\n".join(buf).strip()
        if not body:
            buf = []
            return
        section_path = " / ".join(section_stack) if section_stack else "(root)"
        heading_prefix = f"[{section_path}]\n"
        for piece in split_long(body, MAX_CHARS):
            full = heading_prefix + piece.strip()
            full = full.strip()
            if not full:
                continue
            sha = hashlib.sha256(full.encode("utf-8")).hexdigest()
            chunks.append({
                "id": f"{source}#c{chunk_index:04d}",
                "source": source,
                "section": section_path,
                "chunk_index": chunk_index,
                "char_offset": offset_running,
                "text": full,
                "sha256": sha,
            })
            chunk_index += 1
        buf = []

    for line in lines:
        offset_running += len(line) + 1  # +1 for \n
        m = HEADING_RE.match(line)
        if m:
            flush()
            level = len(m.group(1))
            title = m.group(2).strip()
            # 弹出同级或更深
            while len(section_stack) >= level - 1:
                section_stack.pop()
            section_stack.append(title)
            current_heading_level = level
            current_heading_text = title
            continue
        buf.append(line)
    flush()
    return chunks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="单个 md 文件或目录")
    ap.add_argument("--output", help="JSONL 输出路径")
    ap.add_argument("--stdout", action="store_true")
    args = ap.parse_args()

    src = Path(args.input)
    files = sorted(src.glob("*.md")) if src.is_dir() else [src]

    all_chunks: list[dict] = []
    for f in files:
        text = f.read_text(encoding="utf-8")
        chunks = chunk_markdown(text, f.name)
        all_chunks.extend(chunks)

    lines = [json.dumps(c, ensure_ascii=False) for c in all_chunks]
    payload = "\n".join(lines) + ("\n" if lines else "")

    if args.stdout:
        sys.stdout.write(payload)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload, encoding="utf-8")

    print(f"[chunk] files={len(files)} chunks={len(all_chunks)} max_chars={MAX_CHARS}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
