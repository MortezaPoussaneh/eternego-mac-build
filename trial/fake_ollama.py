"""A stand-in for Ollama, for the install tests: it answers what creating an ego asks of a local engine.

Creating an ego with ollama as her mind asks the engine four things at its address
(application/core/local_inference_engine.py): `GET /` must answer 200; `GET /api/tags` must list the
model under its tagged name (`stub` is listed as `stub:latest`), or she pulls it; `POST /api/generate`,
asked for one answer with `stream` false, must carry a `response`; and `GET /api/ps` gives the
model's `context_length`, which may not be below LOCAL_MIN_CTX (32768). This answers those four the
way Ollama does, with no model behind it, and 404 to every other path, as Ollama answers a path it
does not know.

    python3 -I fake_ollama.py [--host 127.0.0.1] [--port 11434] [--model stub] [--context 131072]

Standard library only, so it runs on any Python 3, the one in Eternego's Docker image included.
"""

import argparse
import json
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

parser = argparse.ArgumentParser(description="A stand-in for Ollama that answers what creating an ego asks.")
parser.add_argument("--host", default="127.0.0.1")
parser.add_argument("--port", type=int, default=11434)
parser.add_argument("--model", default="stub", help="the model it holds; a name with no tag is listed as <name>:latest")
parser.add_argument("--context", type=int, default=131072, help="the context_length /api/ps reports")
arguments = parser.parse_args()

MODEL = arguments.model if ":" in arguments.model else f"{arguments.model}:latest"
DETAILS = {"parent_model": "", "format": "gguf", "family": "stub", "families": ["stub"], "parameter_size": "0B", "quantization_level": "Q4_0"}
DIGEST = "0" * 64


class Ollama(BaseHTTPRequestHandler):
    def reply(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        now = datetime.now(timezone.utc)
        if self.path == "/":
            self.reply(200, b"Ollama is running", "text/plain; charset=utf-8")
        elif self.path == "/api/tags":
            models = [{"name": MODEL, "model": MODEL, "modified_at": now.isoformat(), "size": 0, "digest": DIGEST, "details": DETAILS}]
            self.reply(200, json.dumps({"models": models}).encode(), "application/json; charset=utf-8")
        elif self.path == "/api/ps":
            models = [{"name": MODEL, "model": MODEL, "size": 0, "digest": DIGEST, "details": DETAILS,
                       "expires_at": (now + timedelta(minutes=5)).isoformat(), "size_vram": 0, "context_length": arguments.context}]
            self.reply(200, json.dumps({"models": models}).encode(), "application/json; charset=utf-8")
        else:
            self.reply(404, b"404 page not found", "text/plain")

    def do_POST(self) -> None:
        if self.path != "/api/generate":
            self.reply(404, b"404 page not found", "text/plain")
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            request = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError as e:
            self.reply(400, json.dumps({"error": f"invalid JSON: {e}"}).encode(), "application/json; charset=utf-8")
            return
        asked = str(request.get("model", ""))
        if (asked if ":" in asked else f"{asked}:latest") != MODEL:
            self.reply(404, json.dumps({"error": f"model '{asked}' not found"}).encode(), "application/json; charset=utf-8")
            return
        now = datetime.now(timezone.utc).isoformat()
        if request.get("stream", True) is False:
            answer = {"model": asked, "created_at": now, "response": "Hello.", "done": True, "done_reason": "stop",
                      "total_duration": 1000000, "load_duration": 0, "prompt_eval_count": 1, "eval_count": 2}
            self.reply(200, json.dumps(answer).encode(), "application/json; charset=utf-8")
            return
        lines = [{"model": asked, "created_at": now, "response": "Hello.", "done": False},
                 {"model": asked, "created_at": now, "response": "", "done": True, "done_reason": "stop"}]
        self.reply(200, "".join(json.dumps(line) + "\n" for line in lines).encode(), "application/x-ndjson")


server = ThreadingHTTPServer((arguments.host, arguments.port), Ollama)
print(f"a stand-in for Ollama on {arguments.host}:{arguments.port}, holding {MODEL}", flush=True)
try:
    server.serve_forever()
except KeyboardInterrupt:
    pass
