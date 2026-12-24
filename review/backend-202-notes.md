# Spring Boot 后端在 202 上实录（W.159 Demo backend）

**日期**：2026-12-24｜**人**：dsh-doubao｜**位置**：202 `/data/dev/workspace/his-rag-demo/backend`

## 状态：已跑起来（/api/health 实测 200）
服务：Spring Boot 3.3.6（定制）· Tomcat 内嵌 · 端口 5200 · 进程 PID 已启（nohup java -jar）

## HIS 代码里查到的写法（来源）

- 入口：`hospital-app/.../HospitalApplication.java`
  ```java
  @EnableConfigurationProperties @EnableScheduling
  @SpringBootApplication(scanBasePackages = { "com.dzg" })
  public class HospitalApplication {
      public static void main(String[] args) { SpringApplication.run(HospitalApplication.class, args); }
  }
  ```
- RST 控制器：`hospital-charge-biz/.../ChargeProjectController.java`
  ```java
  @RestController @RequestMapping(".../charge/project")
  public class ChargeProjectController {
      @GetMapping(value = "/list")
      public ResponseResult<List<ChargeProjectModel>> list(ChargeProjectQuery query) { ... }
  }
  ```
- 注解包 `org.springframework.web.bind.annotation.*`；业务模块 loc `hospital-*/hospital-*-biz/src/main/java/...`
- 配置 `src/main/resources/application*.yml`（server.port / spring.application.name）

## 本 demo 的骨架（backend/）

| 文件 | 说明 |
|---|---|
| `pom.xml` | groupId `his.rag.demo` · artifact `his-rag-backend` · Java 17 · dep `org.springframework.boot:spring-boot-starter-web:3.3.6` · build 段：`spring-boot-maven-plugin:repackage`（phase package）+ `finalName` |
| `HisRagApplication.java` | `@SpringBootApplication(scanBasePackages={"his.rag.demo"})` + `SpringApplication.run(...)` |
| `controller/RagController.java` | `@RestController @RequestMapping("/api")`；`@GetMapping("/health")` 返回 `java.util.HashMap`（注意：`java.util.Map` 是抽象类不能 new） |
| `resources/application.yml` | `spring.application.name: his-rag-backend` · `server.port: 5200` |

## 202 上实跑命令 / 结果

```
cd /data/dev/workspace/his-rag-demo/backend
mvn -f pom.xml compile   → BUILD SUCCESS（2 sources，java 17）
mvn -f pom.xml package   → BUILD SUCCESS
  target/his-rag-backend-0.1.0.jar  (3.5KB 薄 jar)
  target/his-rag-backend.jar        (20MB 肥 jar，repackage 产出)
java -jar target/his-rag-backend.jar
  → Spring Boot v3.3.6 起，Tomcat port 5200，Started HisRagApplication in 1.263s
curl http://127.0.0.1:5200/api/health
  → {"service":"his-rag-demo-backend","status":"ok"}   ✅
```

**肥 jar 关键**：pom 的 `<build><plugins>` 里加 `spring-boot-maven-plugin:repackage`（phase package）才打得出可 `java -jar` 的肥包；光依赖 `compile` 是薄 jar。

## 未完（下一手）

1. `/api/search` `/api/ask` 两个端点还没写进 controller（Java 侧调 Python 引擎的方式未定：JDK `java.net.http.HttpClient` 无使用示例；JDK 无 subprocess 模块）
2. 202 上无 sentence-transformers / 无本地 LLM 网关 → 若 Java 直接调 Python 需先装 Python 依赖到 202；或 Java 经可配置 upstream HTTP 调 mac 上的 `http_api`（8101）
3. 本机（mac）上跑同一个 fat jar 是否 OK 未试（JDK 17.0.19 vs 202 的 17.0.21）

## 补录（同日）：/api/search 与 /api/ask 端点已跑通

- 控制器：`RagController` 增 `@GetMapping("/search")`（`@RequestParam(name="q") String q`、`@RequestParam(name="topK") Integer topK`）与 `@PostMapping("/ask")`（`@RequestParam(name="query")`）
- Java 调上游：JDK 内置 `java.net.http.HttpRequest.newBuilder(URI.create(url)).GET().build()` + `HttpClient.newBuilder().build().send(req, HttpResponse.BodyHandlers.ofString())`
- 上游：本机 Python `http_api.py`（8102）经 **SSH 反向隧道** `ssh -fN -R 8102:127.0.0.1:8102 202` 暴露到 202 的 127.0.0.1:8102；`UPSTREAM` 常量指向它
- Python `http_api.py` 增 `GET /api/ask?q=&topK=`（供 Java 便捷调用；原 POST 保留）

### 202 实测
```
GET  /api/health                                  → 200 {"service":"his-rag-demo-backend","status":"ok"}
GET  /api/search?q=出院后多久归档病历&topK=2      → 200 {"query":"出院后多久归档病历","refused":false,"hits":[...score 0.8211 ...]}
POST /api/ask?query=抗菌药品可以随便用吗&topK=2   → 200 {"query":"抗菌药品可以随便用吗","refused":false,"answer":"抗菌药品不可以随便使用……[1][2]","citations":[...]}
```

### 注意事项
- 启动前必须先起本机 `python3 scripts/http_api.py --port 8102` 与反向隧道；否则 `/api/search` `/api/ask` 返回 `{"error":"upstream: ..."}`
- 重启前查 pid：`lsof -nPiTCP -sTCP:LISTEN | grep 5200` → kill（别用 pkill -f 模糊匹配，会误杀 ssh 会话）
- `mvn package` 后产物 `target/his-rag-backend.jar`（肥 jar）；改代码后必须先 compile 再 package（否则 repackage 可能带旧 class）
