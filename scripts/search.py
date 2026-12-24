#!/usr/bin/env python3
"""search.py — M2.1 RAG 检索入口（pgvector 相似度 Top-K + 引用 + 越界拒答）

流程：query → bge-small-zh 向量（与入库同一模型）→ pgvector `<=>` 余玄距离 → Top-K
输出每条命中的 source / section / char_offset / score（= 1 - cosine distance）。
若 Top-1 相似度 < 阈值（默认 0.55）→ 判越界，拒答（exit code 0，输出 refused 标记）。

用法：
  python3 scripts/search.py --query "电子病历保存多少年"
  python3 scripts/search.py --query "电子病历保存多少年" --top-k 3 --json
  python3 scripts/search.py --query "今天天气怎么样"        # 越界拒答示例

依赖：sentence-transformers（bge-small-zh）+ psycopg；同 M1。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

MODEL_NAME = "BAAI/bge-small-zh-v1.5"
THRESHOLD = 0.55  # 越界拒答阈值（M2 标定，见 review/m2-acceptance.md）


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def embed_query(model, query: str) -> list[float]:
    vec = model.encode([query], batch_size=1, normalize_embeddings=True,
                       show_progress_bar=False)[0]
    return [float(x) for x in vec.tolist()]


def search(query: str, top_k: int) -> list[dict]:
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(MODEL_NAME)
    qvec = embed_query(model, query)
    vec_lit = "[" + ",".join(f"{x:.6f}" for x in qvec) + "]"

    import psycopg
    conn = psycopg.connect(os.environ.get("DATABASE_URL"))
    sqll = """
        SELECT source, section, chunk_index, char_offset, text,
               1 - (vector <=> %s::vector) AS score
        FROM items
        ORDER BY vector <=> %s::vector
        LIMIT %s
    """
    with conn.cursor() as cur:
        cur.execute(sqll, (vec_lit, vec_lit, top_k))
        rows = cur.fetchall()
    conn.close()

    hits = []
    for r in rows:
        hits.append({
            "source": r[0], "section": r[1], "chunk_index": r[2],
            "char_offset": r[3], "text": r[4], "score": round(float(r[5]), 4),
        })
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", required=True)
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    load_env(Path(__file__).resolve().parent.parent / ".env")
    hits = search(args.query, args.top_k)

    refused = (not hits) or hits[0]["score"] < args.threshold
    result = {
        "query": args.query,
        "refused": refused,
        "threshold": args.threshold,
        "hits": hits,
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        if refused:
            print(f"【越界拒答】检索到最高相似度 {hits[0]['score'] if hits else 0:.4f} < 阈值 {args.threshold}——本知识库只含 HIS 政策类文档，不回答该问题。")
            print()
        for i, h in enumerate(hits, 1):
            print(f"[{i}] score={h['score']:.4f}  来源: {h['source']} › {h['section']}  ({h['text'] and len(h['text'])} 字)")
            print("    " + h["text"].replace("\n", " ")[:200])
            print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
