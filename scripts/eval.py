#!/usr/bin/env python3
"""eval.py — M2 评测脚本（30 条评测集首版）

读 eval/eval-set.jsonl → 逐条走 search 同款检索（pgvector <=> Top-K）
指标：
  · in_scope 条：Top-1 命中率、Top-3 含目标章节率
  · out_of_scope 条：拒答正确率（Top-1 score < 阈值）
输出：review/m2-eval-report.md（首版数据）+ 控制台汇总

用法：
  python3 scripts/eval.py --eval eval/eval-set.jsonl --top-k 3
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

MODEL_NAME = "BAAI/bge-small-zh-v1.5"
THRESHOLD = 0.55


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval", required=True)
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    ap.add_argument("--report", default="review/m2-eval-report.md")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent.parent
    load_env(root / ".env")

    rows = [json.loads(l) for l in Path(args.eval).read_text(encoding="utf-8").splitlines() if l.strip()]

    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(MODEL_NAME)
    texts = [r["query"] for r in rows]
    vectors = model.encode(texts, batch_size=8, normalize_embeddings=True, show_progress_bar=False)

    import psycopg
    conn = psycopg.connect(os.environ.get("DATABASE_URL"))
    sqll = """
        SELECT source, section, chunk_index, text, 1 - (vector <=> %s::vector) AS score
        FROM items
        ORDER BY vector <=> %s::vector
        LIMIT %s
    """

    results = []
    for r, vec in zip(rows, vectors):
        vec_lit = "[" + ",".join(f"{float(x):.6f}" for x in vec.tolist()) + "]"
        with conn.cursor() as cur:
            cur.execute(sqll, (vec_lit, vec_lit, args.top_k))
            hits = cur.fetchall()
        top1 = {"section": hits[0][1], "score": round(float(hits[0][4]), 4)} if hits else None
        topk_sections = [h[1] for h in hits]
        refused = (not hits) or float(hits[0][4]) < args.threshold

        if r.get("in_scope", True):
            ok1 = top1 is not None and top1["section"] == r["expected_section"]
            okk = r["expected_section"] in topk_sections
            results.append({"id": r["id"], "query": r["query"], "in_scope": True,
                            "expected": r["expected_section"], "top1": top1,
                            "ok1": ok1, "okk": okk, "refused": refused})
        else:
            results.append({"id": r["id"], "query": r["query"], "in_scope": False,
                            "top1": top1, "refusion_ok": refused, "refused": refused})
    conn.close()

    ins = [x for x in results if x["in_scope"]]
    outs = [x for x in results if not x["in_scope"]]
    acc1 = sum(1 for x in ins if x["ok1"]) / max(len(ins), 1)
    acck = sum(1 for x in ins if x["okk"]) / max(len(ins), 1)
    refu = sum(1 for x in outs if x["refusion_ok"]) / max(len(outs), 1)

    # 控制台
    print(f"[eval] 集合 {len(results)} 条（in-scope {len(ins)} / out-of-scope {len(outs)}）")
    print(f"[eval] Top-1 命中率 = {acc1:.1%}（{sum(1 for x in ins if x['ok1'])}/{len(ins)}）")
    print(f"[eval] Top-{args.top_k} 含目标 = {acck:.1%}（{sum(1 for x in ins if x['okk'])}/{len(ins)}）")
    print(f"[eval] 越界拒答正确率 = {refu:.1%}（{sum(1 for x in outs if x['refusion_ok'])}/{len(outs)}）")
    for x in results:
        if x["in_scope"] and not x["okk"]:
            print(f"  ✗ 漏召回 {x['id']} {x['query']} → 期望 {x['expected']}，实际 {x['top1']}")
        if x["in_scope"] and not x["ok1"]:
            print(f"  ~ Top1 不对 {x['id']} {x['query']} → 期望 {x['expected']}，实际 {x['top1']}")
        if not x["in_scope"] and not x["refusion_ok"]:
            print(f"  ✗ 未拒答 {x['id']} {x['query']} → {x['top1']}")

    # 报告
    md = ["# M2 RAG 检索评测报告（首版）", "",
          f"评测集：`eval/eval-set.jsonl`（{len(results)} 条：in-scope {len(ins)} / out-of-scope {len(outs)}）",
          f"模型：{MODEL_NAME}｜阈值 {args.threshold}｜Top-K {args.top_k}", "",
          "## 汇总", "",
          "| 指标 | 值 |", "|---|---|",
          f"| in-scope Top-1 命中率 | {acc1:.1%} ({sum(1 for x in ins if x['ok1'])}/{len(ins)}) |",
          f"| in-scope Top-{args.top_k} 含目标章节率 | {acck:.1%} ({sum(1 for x in ins if x['okk'])}/{len(ins)}) |",
          f"| out-of-scope 越界拒答正确率 | {refu:.1%} ({sum(1 for x in outs if x['refusion_ok'])}/{len(outs)}) |",
          "", "## 逐条", "",
          "| ID | 查询 | 类型 | 期望 | Top-1 | score | 判定 |", "|---|---|---|---|---|---|---|"]
    for x in results:
        t1 = x["top1"]["section"] if x["top1"] else "—"
        sc = f"{x['top1']['score']:.4f}" if x["top1"] else "—"
        if x["in_scope"]:
            verd = "✅" if x["ok1"] else ("◯ Top3" if x["okk"] else "✗")
        else:
            verd = "✅ 拒答" if x["refusion_ok"] else "✗ 未拒答"
        md.append(f"| {x['id']} | {x['query']} | {'in' if x['in_scope'] else 'out'} | "
                  f"{x.get('expected', '拒答')} | {t1} | {sc} | {verd} |")
    out = Path(args.report)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[eval] 报告已写 → {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
