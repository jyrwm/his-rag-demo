# M1 接入管线验收记录（W.159 求职 Demo）

**日期**：2026-12-24｜**验收人**：dsh-doubao（Doubao-Seed-Code）｜**环境**：macOS 13 Intel，Python 3.9

## 验收标准（任务书 M1）

| 标准 | 结果 | 证据 |
|---|---|---|
| 入库脚本可重复执行不重复写 | ✅ PASS | 连跑 `incremental.sh` 两次，`items` 行数 9 → 9；`updated_at` 第二次未变（min=max=06:29:52 UTC） |
| 切片策略有说明 | ✅ PASS | `docs/chunking-strategy.md`（方案 B 语义+章节，9 chunks 实测） |

## 管线实测

```
$ python3 scripts/load_pg.py --init-schema
[init] pgvector 扩展已就位｜版本 0.8.7

$ bash scripts/incremental.sh
▶ [1/4] chunk...        [chunk] files=1 chunks=9 max_chars=800
▶ [2/4] embed...        [embed] 完成 → chunks-embedded.jsonl（9 条 × 512 维）
▶ [3/4] load (upsert)... [load] 处理 9 条｜items 表总行数 9
▶ [4/4] verify count... [verify] items 总行数 = 9

（第二次再跑全部相同；行数 9 → 9）
```

## 幂等实现

- 唯一键 `UNIQUE (source, sha256)`，`sha256 = sha256(chunk_text)`
- `INSERT ... ON CONFLICT (source, sha256) DO UPDATE ... WHERE items.text IS DISTINCT FROM EXCLUDED.text`
  → 内容未变的重复写入是真正 no-op（包括 `updated_at` 不动）
- `--prune-source <file>` 清孤儿行（源文件删除时用）

## 跑通过程中的两个卡点（复现备忘）

1. `psycopg[binary]==3.2.0` 元数据 bug（钉到 `3.2.0.dev1` 不存在）→ 升 `3.2.1`
2. `sentence-transformers` 编译扩展要求 numpy 1.x，默认装到 numpy 2.0.2 报 `RuntimeError: Numpy is not available` → `pip3 install 'numpy<2'`（降到 1.26.4）

## 环境

- 数据库：Neon 免费层 pg16 + pgvector 0.8.7（Singapore region，连接串走 `.env` 不入库）
- Embedding：本地 BAAI/bge-small-zh-v1.5，512 维，归一化
- 数据：`data/samples/emr-regulation-sample.md`（公开政策节选示例，M1 阶段仅作管线演示用）
- 产物：`data/processed/chunks.jsonl`（9 chunks）、`chunks-embedded.jsonl`（含 vector）——均被 `.gitignore` 排除

## M1 里程碑状态
- ✅ M1.1 数据库就位（Neon 云 pgvector，替代本机 docker）
- ✅ M1.2 chunk.py 语义切片
- ✅ M1.3 embed.py + load_pg.py 幂等写入
- ✅ M1.4 increamental.sh 增量串 + reviewed 验收
