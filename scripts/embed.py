#!/usr/bin/env python3
"""embed.py — M1.3 embedding 生成器（本地 bge-small-zh-v1.5）

输入：data/processed/chunks.jsonl（chunk.py 产物）
输出：data/processed/chunks-embedded.jsonl（追加 vector 字段）

依赖（首次跑自动提示安装）：
  pip3 install sentence-transformers==3.0.0
首次运行会从 HF 拉 ~100MB 模型到 ~/.cache/huggingface/，之后离线可用。

用法：
  python3 scripts/embed.py \\
      --input data/processed/chunks.jsonl \\
      --output data/processed/chunks-embedded.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MODEL_NAME = "BAAI/bge-small-zh-v1.5"
VECTOR_DIM = 512  # 与 items.vector(512) 对齐


def load_model():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        print("✗ 未装 sentence-transformers：pip3 install sentence-transformers==3.0.0",
              file=sys.stderr)
        sys.exit(2)
    print(f"[embed] 加载模型 {MODEL_NAME}（首次会下载 ~100MB）…", file=sys.stderr)
    return SentenceTransformer(MODEL_NAME)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--batch-size", type=int, default=16)
    args = ap.parse_args()

    rows = [json.loads(l) for l in Path(args.input).read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        print("[embed] 空输入，跳过", file=sys.stderr)
        return 0

    model = load_model()
    texts = [r["text"] for r in rows]
    print(f"[embed] 向量化 {len(texts)} 条…", file=sys.stderr)
    vectors = model.encode(texts, batch_size=args.batch_size, normalize_embeddings=True,
                            show_progress_bar=False)

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for row, vec in zip(rows, vectors):
            row["vector"] = [float(x) for x in vec.tolist()]
            assert len(row["vector"]) == VECTOR_DIM, f"维度不符 {len(row['vector'])}"
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"[embed] 完成 → {out}（{len(rows)} 条 × {VECTOR_DIM} 维）", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
