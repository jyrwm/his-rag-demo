# M3 前端与评测——首版验收（部分）

**日期**：2026-12-24｜**验收人**：dsh-doubao

| 任务书 M3 标准 | 结果 |
|---|---|
| 前端构建通过 | ✅ `bun run build` → vitte 5.4.21, 12 modules, dist/index.html + JS 70.09KB + CSS 0.42KB, 633ms |
| docs/eval-report.md 首版数据 | ✅ 复制自 `review/m2-eval-report.md`（58 条：Top1 93.9% / Top3 100% / 拒答 100%） |
| Vue 问答页 | ✅ 首版：输入框 + 回答区 + 来源侧栏 + 越界拒答提示 |
| 反馈标注 | ❌ 未做 |

## 前端实测
- dev server: `bun run dev` → http://localhost:5180/ 200（HTML 含 `__VITE__` client 注入）
- `/api` 代理：POST `http://localhost:5180/api/ask` `{"query":"抗菌药品可以随便用吗","topK":2}` → 200，生成式回答带 [1][2] + citations（代理到 `127.0.0.1:8101` http_api.py）
- 构建产物：`frontend/dist/`

## 未做
- 反馈标注（点赞/点恶）
- 截图与交互 e2e 断言（未起浏览器验证渲染）
- 后端 Java/Spring Boot + LangChain4j
