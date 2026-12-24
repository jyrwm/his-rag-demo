#!/usr/bin/env python3
"""ask.py — M2 问答入口（检索 → 拼接引用上下文 → 生成回答；越界直接拒答）

两种回答模式：
  1. 配了 MODEL_BASE_URL + MODEL_API_KEY → 调 OpenAI 兼容 chat/completions（模型见 MODEL_NAME）；
  2. 未配 → 抽取式回答：直接引用 Top-1 原文（演示流程闭环用）。

输出格式（回答附引用）：
  回答正文…… [1][2]
  —— 来源 ——
  [1] emr-regulation-sample.md › 电子病历的保存 / 第七条  (score 0.8341)

用法：
  python3 scripts/ask.py --query "门（急）诊电子病历保存多少年" --top-k 3
  python3 scripts/ask.py --query "今天天气怎么样"      # 越界拒答
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import search as searcher  # noqa: E402

SYSTEM_PROMPT = (
    "你是 HIS 政策知识库的问答助手。只能依据给定的资料回答；"
    "回答末尾用 [1] [2] 标注用到的资料编号。资料不足以回答时，直接说「资料不足，无法回答」。"
    "不要用资料以外的知识推测。"
)


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def call_llm(system: str, user: str) -> str | None:
    base = os.environ.get("MODEL_BASE_URL")
    key = os.environ.get("MODEL_API_KEY")
    name = os.environ.get("MODEL_NAME")
    if not (base and key and name):
        return None
    import requests
    url = base.rstrip("/") + "/chat/completions"
    payload = {
        "model": name,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "temperature": 0.1,
    }
    resp = requests.post(url, headers={"Authorization": f"Bearer {key}"}, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", required=True)
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--threshold", type=float, default=searcher.THRESHOLD)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    load_env(Path(__file__).resolve().parent.parent / ".env")

    hits = searcher.search(args.query, args.top_k)
    if not hits or hits[0]["score"] < args.threshold:
        if args.json:
            print(json.dumps({"query": args.query, "refused": True, "answer": None,
                              "citations": hits}, ensure_ascii=False))
            return 0
        print(f"【越界拒答】本知识库只含 HIS 政策类文档，没有找到能回答「{args.query}」的依据。")
        if hits:
            print(f"（最高相似度 {hits[0]['score']:.4f} < 阈值 {args.threshold}）")
        return 0

    context = "\n\n".join(f"[{i}] ({h['source']} › {h['section']})\n{h['text']}"
                          for i, h in enumerate(hits, 1))
    user = f"问题：{args.query}\n\n资料：\n{context}"

    answer = call_llm(SYSTEM_PROMPT, user)
    if answer is None:
        # 抽取式回答（无 LLM 配置时）
        top = hits[0]
        body = top["text"].splitlines()[0]  # 去掉 [章节] 前缀行的下一行起
        text = "\n".join(top["text"].splitlines()[1:]).strip() or top["text"]
        answer = f"（抽取式）{text} [1]"
    if args.json:
        print(json.dumps({"query": args.query, "refused": False, "answer": answer,
                          "citations": hits}, ensure_ascii=False))
        return 0
    print(answer)
    print()
    print("—— 来源 ——")
    for i, h in enumerate(hits, 1):
        print(f"[{i}] {h['source']} › {h['section']}  (score {h['score']:.4f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
