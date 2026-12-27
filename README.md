# HIS 脱敏知识库问答 Demo

> **一句话**：面向 HIS 政策文档的 RAG 问答 Demo——文档切片入库 → 向量检索 → 带引用的生成式回答 → 越界拒答。
> **状态**：M0–M2 实测通过；M3 前端首版构建通过；Spring Boot 后端已跑通 3 个端点。**不构成诊疗建议，仅技术演示。**
> 项目定位：面向「企业级全栈（医疗业务）+ AI 应用落地」的可验证公开证据。

## 架构

```
  Vue 3 前端 (Vite + TypeScript)                        HisRagApplication (Spring Boot 3.3.6)
  ┌────────────────────┐                            ┌──────────────────────────────────────────────────┐
  │ 输入问题             │   /api (dev proxy)         │ RagController  @RestController  /api              │
  │ 回答区 [1][2]        │ ─────────────────────────▶ │   GET  /api/health                               │
  │ 来源侧栏             │                            │   GET  /api/search?q=&topK=                      │
  │ 越界拒答提示         │                            │   POST /api/ask?query=&topK=                     │
  └────────────────────┘                            └───────────────────┬───────────────────────────────┘
                                                                    │ JDK HttpClient（SSH 反向隧道）
                                                                    ▼
  Python 引擎 scripts/                                  ┌────────────────────────────────────────────────┐
   chunk.py  → 切片（语义+章节，方案 B）                │ http_api.py :8102  无框架纯 socket API       │
   embed.py  → 本地 bge-small-zh-v1.5（512 维）          │   GET /api/search /api/ask   POST /api/ask        │
   load_pg.py→ 幂等 upsert（UNIQUE source+sha256）       └───────────────────────┬────────────────────────────┘
   search.py → Top-K + 引用 + 阈值拒答(0.55)                                ▼
   ask.py    → 拼资料→LLM→[n] 引用 / 越界拒答        LLM 网关（OpenAI 兼容）
   eval.py   → 58 条评测                              Neon pgvector（pg16）· items 表 + vector(512)
```

## 实测数字（2026-12-24）

| 项 | 结果 |
|---|---|
| 语料 | 4 篇合成/示例文档 → **44 chunks**（1 份政策示例 + 3 份 DS-05 合成样例） |
| 入库幂等 | `incremental.sh` 连跑两次：44 → 44 行，`updated_at` 不动 |
| **检索** | Top-1 命中率 **93.9%**（46/49）· Top-3 含目标 **100%**（49/49） |
| **越界拒答** | 9/9 = **100%**（阈值 0.55；in-scope 实测 0.78–0.86 / out 0.26–0.47） |
| 评测集 | `eval/eval-set.jsonl` 58 条（49 in-scope + 9 out-of-scope） |
| LLM 回答 | 生成式带 `[1][2]` 引用 + 来源列表；拒答不调 LLM |
| 前端 | `bun run build` 构建通过；dev server + `/api` 代理实测 200 |
| 后端 | Tomcat 5200：`/api/health`、`/api/search`、`/api/ask` 均 200 |

知识库 8 个条款类别：总则（第 1–2 条）· 建立（第 3–4 条）· 使用（第 5–6 条）· 保存（第 7–8 条）＋ 挂号预约、住院病历、处方用药三个合成规范。

## 快速开始

```bash
# 依赖：sentence-transformers==3.0.0 psycopg[binary]==3.2.1 numpy<2
python3 scripts/load_pg.py --init-schema            # 建 pgvector 扩展 + items 表
bash scripts/incremental.sh                         # chunk → embed → 幂等 upsert
python3 scripts/search.py --query "电子病历保存多少年"  # Top-K 检索 + 引用
python3 scripts/ask.py --query "抗菌药品可以随便用吗"      # 问答；越界→拒答
python3 scripts/eval.py --eval eval/eval-set.jsonl   # 58 条评测
python3 scripts/http_api.py --port 8102             # API 层
```

> LLM 配置在 `.env`（gitignore）：`MODEL_BASE_URL / MODEL_API_KEY / MODEL_NAME`；未配时 `ask.py` 自动回落抽取式回答。
> 数据库连接 `DATABASE_URL` 也只存 `.env`（不进入仓库）。

### 前端（M3 首版）

```bash
cd frontend
bun install && bun run build      # 构建通过 → dist/
bun run dev                       # http://localhost:5180（/api 代理到 127.0.0.1:8101）
```

### 后端（Spring Boot 3.3.6）

源码在 `backend/`；另有部署副本在内网开发服务器

```bash
mvn -f pom.xml compile && mvn -f pom.xml package   # → target/his-rag-backend.jar（肥 jar）
java -jar target/his-rag-backend.jar               # Tomcat 5200
curl http://127.0.0.1:5200/api/health
```

前提：本机 `python3 scripts/http_api.py --port 8102` 已起；后端若在另一台机，用反向隧道把 8102 暴露过去：`ssh -fN -R 8102:127.0.0.1:8102 <dev-host>`。
细节与踩坑：`review/backend-dev-notes.md`。

## 技术栈

| 层 | 选型 | 状态 |
|---|---|---|
| 后端 | Java 17 / Spring Boot 3.3.6 / RESTful | ✅ 3 端点跑通 |
| AI 编排 | 自研检索链（Python）+ OpenAI 兼容 LLM 网关 | ✅ |
| 向量库 | PGvector（Neon 云 pg16 免费层，扩展 0.8.7） | ✅ |
| 前端 | Vue 3 + TypeScript + Vite | ✅ 构建通过 |
| 部署 | 后端 `java -jar` 单命令启动；前端/引擎本地起 | ✅ |

## 数据来源与免责声明

- **数据来源**：4 份文档全为公开政策节选或完全自造合成样例（DS-05，文首标注「非真实机构文件」），逐项登记见 [`docs/data-sources.md`](docs/data-sources.md)。
- **硬红线**：禁止入库医院真实数据、患者个人信息（姓名/身份证/就诊号/处方）、内网代码、生产环境连接串与凭据。
- **免责声明**：本项目为技术演示，回答仅供参考，**不构成诊疗建议**；不得用于真实临床决策。

## 合规自检（提交前必跑）

```bash
bash scripts/compliance-check.sh   # 全绿输出 PASS: 0 findings 方可提交
```
规则与例外见 [`docs/compliance-checklist.md`](docs/compliance-checklist.md)。

## 目录结构

```
backend/            Spring Boot 3.3.6 后端（pom.xml + HisRagApplication + RagController + application.yml）
frontend/           Vue 3 前端（App.vue + main.ts + vite.config.ts）
scripts/            chunk / embed / load_pg / search / ask / eval / http_api / increamental / compliance-check
data/samples/       4 份示例/合成文档（入仓）
data/raw/           原始公开资料（.gitignore 排除）
data/processed/     切片与向量产物（.gitignore 排除）
eval/eval-set.jsonl 58 条评测集
docs/               数据源清单、合规清单、评测报告、切片策略
review/             验收记录、评测报告、后端 notes
```

## 里程碑

| 阶段 | 状态 |
|---|---|
| M0 选题与合规基线 | ✅ |
| M1 文档入库管线 | ✅ 幂等通过，切片策略有说明 |
| M2 RAG 检索问答 | ✅ 引用 + 拒答 + 58 条评测首版 |
| M3 前端与评测 | ✅ 问答页构建通过 + 评测报告 |
| M4 私有化与工程化 | 规划中（Docker Compose 一键起 / 本地开源模型） |
| M5 开源与简历联动 | ✅ GitHub 公开，README / 评测 / 验收留痕 |

## License

本仓库采用**双许可**：代码与配置用 MIT，文档与数据用 CC BY 4.0。

| 范围 | 许可 | 文件 |
|---|---|---|
| 代码与配置（`backend/`、`frontend/`、`scripts/`、`eval/` 下的脚本、`docker-compose.yml`、`pom.xml` 等） | MIT | [LICENSE](LICENSE) |
| 文档与数据（`docs/`、`data/samples/`、`review/`、评测集 `eval/eval-set.jsonl`） | CC BY 4.0 | [LICENSE-CC-BY-4.0.txt](LICENSE-CC-BY-4.0.txt) |

- MIT：可自由使用、修改、商用、再分发，保留版权声明即可。
- CC BY 4.0：可自由使用与改编（含商用），**需注明出处**（注明作者与仓库链接）**并标注是否作过修改**。

> 本项目为技术演示，不提供任何形式的诊疗建议、医疗器械资质或生产环境可用性担保；使用者须自行确保其符合所在地区的数据与医疗相关法规。

