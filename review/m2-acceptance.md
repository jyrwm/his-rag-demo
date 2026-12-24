# M2 RAG 检索问答验收记录（W.159 求职 Demo）

**日期**：2026-12-24｜**验收人**：dsh-doubao（Doubao-Seed-Code）

## 验收标准（任务书 M2）

| 标准 | 结果 | 证据 |
|---|---|---|
| 回答附引用 | ✅ PASS | `scripts/ask.py` 输出回答带 `[1]` 引用 + 下附「来源」列表（source › section + score） |
| ≥30 条评测集首版跑通 | ✅ PASS | `eval/eval-set.jsonl` **58 条**（in 49 / out 9）→ `scripts/eval.py` 跑通，报告 `review/m2-eval-report.md` |
| 越界拒答 | ✅ PASS | 阈值 0.55；out-of-scope 9/9 拒答 |

## 语料（扩量后）

`data/samples/` 4 份（1 份示例 + 3 份 DS-05 合成样例，文首标「非真实文件」）→ **44 chunks**，入库 `items` 44 行（幂等连跑两次 44→44）。

| 文档 | chunks（约） |
|---|---|
| emr-regulation-sample.md（电子病历应用管理） | 9 |
| outpatient-registration-synthetic.md（门诊挂号与预约） | 13 |
| inpatient-record-synthetic.md（住院病历书写） | 12 |
| drug-prescription-synthetic.md（处方开具与用药） | 10 |

## 实测（58 条评测集）

| 指标 | 值 |
|---|---|
| in-scope Top-1 命中率 | **93.9%**（46/49） |
| in-scope Top-3 含目标章节 | **100%**（49/49） |
| out-of-scope 越界拒答正确率 | **100%**（9/9） |

三条例外（Top1 不对但 Top3 含目标）：
- q24「医疗机构应当建立电子病历什么机制」→ Top1 误中第三条 0.866，期望第八条
- q31「门诊预约挂号有哪些办理方式」→ Top1 误中总则第一条 0.767，期望预约挂号第三条
- q48「住院病历归档后可以修改吗」→ Top1 误中第十条 0.815，期望第十一条
→ 都属相邻条款语义相近，Top3 已含目标，属「首版」可接受。

## 交付物

| 文件 | 作用 |
|---|---|
| `scripts/search.py` | query → bge-small-zh 向量 → pgvector `<=>` 距 → Top-K + 引用（source/section/chunk_offset/score）+ 越界拒答 |
| `scripts/ask.py` | 问答：命中 → 拼资料上下文 →（配了 MODEL_* 走 OpenAI 兼容调 LLM；未配走抽取式回答）→ 回答带 [n] 引用；未命中 → 越界拒答 |
| `scripts/eval.py` | 评测：Top-1 / Top-K / 拒答三指标 + 写报告 |
| `eval/eval-set.jsonl` | 评测集 58 条（49 in-scope + 9 out-of-scope） |
| `review/m2-eval-report.md` | 首版评测报告（逐条表） |
| `docs/data-sources.md` | DS-05 合成样例登记（自造无第三方权利） |

## 未做 / 留后代

- ✅ LLM 答案生成已接并实测：本机 OFM 网关 `http://127.0.0.1:8326/v1`（OpenAI 兼容 `chat/completions`）→ `.env` 的 `MODEL_BASE_URL` / `MODEL_API_KEY` / `MODEL_NAME=trae/Doubao-Seed-Code`
- LangChain4j / Java Spring Boot 检索链未建（当前 Python 脚本阶段）
- 前端 Vue 问答页 → M3

## LLM 答案生成实测（M2.5）

| 问 | 答（生成式） | 引用 |
|---|---|---|
| 门（急）诊电子病历保存多少年 | 「……自患者最后一次就诊之日起不少于 15 年；住院……30 年。」 | [1] 第七条 score 0.8627 |
| 门诊处方最多开几天用量 | 「一般不得超过 7 日用量；慢性病可延长至 14 日……」 | [1] 处方开具 / 第四条 score 0.8234 |
| 帮我订一下明天的机票 | 越界拒答（最高相似度 0.4754 < 0.55） | — |

- 模型路由：本机 OFM 网关 `http://127.0.0.1:8326/v1`（key 存 `.env`，不入仓）；`MODEL_NAME=trae/Doubao-Seed-Code`
- 无 key/未配时自动回落抽取式回答（同一入口，不依赖外部服务）

## API 层（http_api.py，2026-12-24 补）

| 端点 | 方法 | 实测 |
|---|---|---|
| `/api/health` | GET | `{"status":"ok","service":"his-rag-demo-api"}` |
| `/api/search?q=…&topK=2` | GET | 命中第七条 score 0.8627（中文 URL 编码后正常） |
| `/api/ask`（body `{"query":"处方调配后由谁核发","topK":2}`） | POST | 生成式回答带 [1][2] + citations |

- 实现：`scripts/http_api.py`，Python 标准 socket，无第三方依赖；端口默认 8099（实测用 8101 避开本机占用）
- 后端就是同目录 `search.py` / `ask.py`（`--json` 模式）
- **未做**：Java / Spring Boot + LangChain4j 检索链——本机 Maven 本地仓只有定制 `spring-boot 3.3.6`（starter jar 为空壳、无示例文档），JDK `jdk.httpserver` 无样例，盲写风险高；留待补
