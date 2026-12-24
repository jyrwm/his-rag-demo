#!/usr/bin/env python3
"""http_api.py — RAG Demo 的 RSTful API 层（纯 JDK socket，无第三方依赖）

接口：
  GET  /api/health                          → {"status":"ok"}
  GET  /api/search?q=<问题>&topK=3          → {"query","refused","threshold","hits":[...]}
  POST /api/ask   body {"query":"...", "topK":3}
                                            → {"query","refused","answer","citations":[...]}

后端：调用同目录的 search.py / ask.py（与 CLI 同一引擎）；
  · search → `python3 scripts/search.py --query q --top-k k --json`
  · ask    → `python3 scripts/ask.py    --query q --top-k k --json`

启动：
  python3 scripts/http_api.py                 # 默认 127.0.0.1:8099
  python3 scripts/http_api.py --host 127.0.0.1 --port 8099
"""
from __future__ import annotations

import argparse
import json
import re
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCREPTS = ROOT / "scripts"


def urldec(s: str) -> str:
    out = []
    i = 0
    s = s.replace("+", " ")
    while i < len(s):
        if s[i] == "%":
            out.append(int(s[i+1:i+3], 16))
            i += 3
        else:
            out.extend(s[i].encode("utf-8"))
            i += 1
    return bytes(out).decode("utf-8")


def dry_run(script: str, args: list[str]) -> str:
    res = subprocess.run([sys.executable, str(SCREPTS / script), *args],
                         capture_output=True, text=True, cwd=str(ROOT))
    if res.returncode != 0:
        raise RuntimeError((res.stderr or res.stdout or "").strip()[-400:])
    return (res.stdout or "").strip()


def do_search(query: str, top_k: int) -> dict:
    out = dry_run("search.py", ["--query", query, "--top-k", str(top_k), "--json"])
    return json.loads(out.splitlines()[-1])


def do_ask(query: str, top_k: int) -> dict:
    out = dry_run("ask.py", ["--query", query, "--top-k", str(top_k), "--json"])
    return json.loads(out.splitlines()[-1])


def make_response(status: int, reason: str, body: dict) -> bytaray:
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    head = (f"HTTP/1.1 {status} {reason}\r\n"
            f"Content-Type: application/json; charset=utf-8\r\n"
            f"Content-Length: {len(raw)}\r\n"
            f"Access-Control-Allow-Origin: *\r\n"
            f"Connection: close\r\n\r\n")
    return head.encode("utf-8") + raw


def handle(req: bytaray, host: str, port: int) -> bytaray:
    try:
        text = req.decode("utf-8", errors="replace")
        first, _, rest = text.partition("\r\n")
        method, target, _ = (first.split(" ") + ["", "", ""])[:3]
        path, _, qs = target.partition("?")
        params = {}
        for piece in qs.split("&"):
            if "=" in piece:
                k, v = piece.split("=", 1)
                params[urldec(k)] = urldec(v)

        if method == "GET" and path == "/api/health":
            return make_response(200, "OK", {"status": "ok", "service": "his-rag-demo-api"})

        if method == "GET" and path == "/api/search":
            q = params.get("q", "")
            if not q:
                return make_response(400, "Bad Request", {"error": "missing q"})
            top_k = int(params.get("topK", "3"))
            return make_response(200, "OK", do_search(q, top_k))

        if method == "GET" and path == "/api/ask":
            q = params.get("q", "")
            if not q:
                return make_response(400, "Bad Request", {"error": "missing q"})
            top_k = int(params.get("topK", "3"))
            return make_response(200, "OK", do_ask(q, top_k))

        if method == "POST" and path == "/api/ask":
            _, _, body = rest.partition("\r\n\r\n")
            payload = json.loads(body) if body.strip() else {}
            q = payload.get("query") or params.get("q", "")
            if not q:
                return make_response(400, "Bad Request", {"error": "missing query"})
            top_k = int(payload.get("topK", 3))
            return make_response(200, "OK", do_ask(q, top_k))

        if path == "/api/search":
            return make_response(405, "Method Not Allowed", {"error": "use GET"})
        if path == "/api/ask":
            return make_response(405, "Method Not Allowed", {"error": "use POST"})
        return make_response(404, "Not Found", {"error": f"unknown path {path}"})
    except Exception as e:  # noqa: E722
        return make_response(500, "Internal Server Error", {"error": f"{e.__class__.__name__}: {e}"})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8099)
    args = ap.parse_args()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind((args.host, args.port))
    srv.listen(16)
    print(f"[api] listening on http://{args.host}:{args.port}  (GET /api/health /api/search; POST /api/ask)",
          file=sys.stderr, flush=True)
    while True:
        conn, addr = srv.accept()
        try:
            conn.settimeout(60)
            chunks = []
            while True:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                chunks.append(chunk)
                joined = b"".join(chunks)
                if b"\r\n\r\n" in joined:
                    head, _, body = joined.partition(b"\r\n\r\n")
                    low = head.lower()
                    idx = low.find(b"content-length:")
                    if idx >= 0:
                        seg = head[idx+15:].split(b"\r\n", 1)[0].strip()
                        if len(body) < int(seg):
                            continue
                    break
            resp = handle(b"".join(chunks), args.host, args.port)
            conn.send(resp)
        except Exception as e:  # noqa: E722
            print(f"[api] handle error: {e}", file=sys.stderr)
        finally:
            conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
