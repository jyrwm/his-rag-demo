-- M1.3 用：items 表 + pgvector 扩展
-- 由 docker-entrypoint-initdb.d 首次启动自动执行（幂等）

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS items (
    id           BIGSERIAL PRIMARY KEY,
    source       TEXT NOT NULL,               -- 源文档文件名（如 emr-regulation-2017.md）
    section      TEXT,                        -- 章节路径（如 "## 总则 / ### 第一条"）
    chunk_index  INT  NOT NULL,               -- 该源文件内的序号
    char_offset  INT,                         -- 起始字符偏移
    text         TEXT NOT NULL,
    sha256       CHAR(64) NOT NULL,           -- 幂等键之一
    vector       vector(512),                 -- bge-small-zh 输出维度；换模型改这里
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source, sha256)
);

CREATE INDEX IF NOT EXISTS items_source_idx ON items (source);
CREATE INDEX IF NOT EXISTS items_sha256_idx ON items (sha256);
