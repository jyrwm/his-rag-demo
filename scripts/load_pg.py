#!/usr/bin/env python3
"""load_pg.py — M1.3 pgvector 幂等写入器（Neon 云 pg16）

输入：data/processed/chunks-embedded.jsonl（embed.py 产物）
数据库：由 .env 的 DATABASE_URL 指定（Neon 免费层 pg16 + pgvector）

幂等策略（验收硬杠：重复跑 = 0 副作用）：
  - 写入用 `INSERT ... ON CONFLICT (source, sha256) DO UPDATE`；
    冲突时只更新 text/vector/section/updated_at，不改 created_at。
  - 源文件被删除/改名时，用 `--prune-source <source.md>` 清理孤儿行。
  - 连跑两次后，行数不变、updated_at 除真实变更外不动（用 verify_count 验）。

依赖：
  pip3 install psycopg[binary]==3.2.0

用法：
  # 首次：建扩展 + items 表（自动跑）
  python3 scripts/load_pg.py --init-schema

  # 全量入库
  python3 scripts/load_pg.py --input data/processed/chunks-embedded.jsonl

  # 幂等验证：连跑两次，行数应不变
  python3 scripts/load_pg.py --input data/processed/chunks-embedded.jsonl
  python3 scripts/load_pg.py --input data/processed/chunks-embedded.jsonl --verify-count

  # 清理源文件被删的孤儿
  python3 scripts/load_pg.py --prune-source emr-regulation-sample.md
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def get_conn():
    try:
        import psycopg
    except ImportError:
        print("✗ 未装 psycopg：pip3 install 'psycopg[binary]==3.2.1'", file=sys.stderr)
        sys.exit(2)
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("✗ .env 缺 DATABASE_URL", file=sys.stderr)
        sys.exit(2)
    return psycopg.connect(url)


INIT_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS items (
    id           BIGSERIAL PRIMARY KEY,
    source       TEXT NOT NULL,
    section      TEXT,
    chunk_index  INT  NOT NULL,
    char_offset  INT,
    text         TEXT NOT NULL,
    sha256       CHAR(64) NOT NULL,
    vector       vector(512),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source, sha256)
);

CREATE INDEX IF NOT EXISTS items_source_idx ON items (source);
CREATE INDEX IF NOT EXISTS items_sha256_idx ON items (sha256);
"""

UPSERT_SQL = """
INSERT INTO items (source, section, chunk_index, char_offset, text, sha256, vector, updated_at)
VALUES (%s, %s, %s, %s, %s, %s, %s::vector, now())
ON CONFLICT (source, sha256) DO UPDATE SET
    section     = EXCLUDED.section,
    chunk_index = EXCLUDED.chunk_index,
    char_offset = EXCLUDED.char_offset,
    text        = EXCLUDED.text,
    vector      = EXCLUDED.vector,
    updated_at  = now()
WHERE items.sha256 <> EXCLUDED.sha256 OR items.text IS DISTINCT FROM EXCLUDED.text
"""


def init_schema() -> None:
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(INIT_SQL)
        cur.execute("SELECT extversion FROM pg_extension WHERE extname='vector'")
        row = cur.fetchone()
    conn.commit()
    conn.close()
    print(f"[init] pgvector 扩展已就位｜版本 {row[0] if row else '未启用'}", file=sys.stderr)


def load_file(path: Path) -> int:
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        print("[load] 空输入", file=sys.stderr)
        return 0

    conn = get_conn()
    inserted = 0
    with conn.cursor() as cur:
        for r in rows:
            vec = "[" + ",".join(f"{x:.6f}" for x in r["vector"]) + "]"
            cur.execute(UPSERT_SQL, (
                r["source"], r["section"], r["chunk_index"], r.get("char_offset"),
                r["text"], r["sha256"], vec,
            ))
            inserted += 1
    conn.commit()

    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM items")
        total = cur.fetchone()[0]
    conn.close()
    print(f"[load] 处理 {inserted} 条｜items 表总行数 {total}", file=sys.stderr)
    return inserted


def prune_source(source: str) -> int:
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM items WHERE source = %s", (source,))
        deleted = cur.rowcount
    conn.commit()
    conn.close()
    print(f"[prune] source={source} 删除 {deleted} 行", file=sys.stderr)
    return deleted


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", help="chunks-embedded.jsonl")
    ap.add_argument("--prune-source", help="删除某源文件所有 chunk")
    ap.add_argument("--verify-count", action="store_true", help="只打印当前行数，用于幂等验证")
    ap.add_argument("--init-schema", action="store_true", help="建 pgvector 扩展 + items 表")
    args = ap.parse_args()

    load_env(Path(__file__).resolve().parent.parent / ".env")

    if args.init_schema:
        init_schema()
        return 0

    if args.verify_count:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM items")
            total = cur.fetchone()[0]
        conn.close()
        print(f"[verify] items 总行数 = {total}", file=sys.stderr)
        return 0

    if args.prune_source:
        prune_source(args.prune_source)
        return 0

    if not args.input:
        ap.error("需要 --input 或 --prune-source 或 --verify-count 或 --init-schema")

    load_file(Path(args.input))
    return 0


if __name__ == "__main__":
    sys.exit(main())
