from __future__ import annotations

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

from openrouter_agent import complete_chat_stream, get_model_config
from pokemon_tools import search_pokemon


ROOT = Path(__file__).parent
SESSIONS: dict[str, list[dict]] = {}


class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self) -> None:
        route = self.path.split("?", 1)[0]
        files = {
            "/": "text/html; charset=utf-8",
            "/app.js": "text/javascript; charset=utf-8",
            "/styles.css": "text/css; charset=utf-8",
            "/favicon.svg": "image/svg+xml",
        }
        if route not in files:
            self.send_error(404)
            return

        self.send_response(200)
        self.send_header("Content-Type", files[route])
        self.end_headers()

    def do_GET(self) -> None:
        route = self.path.split("?", 1)[0]
        files = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/app.js": ("app.js", "text/javascript; charset=utf-8"),
            "/styles.css": ("styles.css", "text/css; charset=utf-8"),
            "/favicon.svg": ("favicon.svg", "image/svg+xml"),
        }
        if route not in files:
            self.send_error(404)
            return

        filename, content_type = files[route]
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write((ROOT / filename).read_bytes())

    def do_POST(self) -> None:
        if self.path != "/api/chat":
            self.send_error(404)
            return

        stream_started = False
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            message = payload["message"].strip()
            if not message:
                raise ValueError("消息不能为空")

            conversation_id = payload.get("conversation_id") or str(uuid4())
            history = SESSIONS.get(conversation_id, [])
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-transform")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            stream_started = True

            def send_event(event: str, data: dict) -> None:
                body = f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
                self.wfile.write(body.encode("utf-8"))
                self.wfile.flush()

            result, next_history = complete_chat_stream(
                history,
                message,
                lambda trace: send_event("trace", trace),
            )
            SESSIONS[conversation_id] = next_history[-20:]
            cards = [search_pokemon(name) for name in result.get("cards", [])[:6]]
            message_text = result.get("message", "")
            result_payload = {**result, "message": ""}
            send_event(
                "result",
                {
                    "conversation_id": conversation_id,
                    "result": result_payload,
                    "cards": cards,
                },
            )
            for char in message_text:
                send_event("delta", {"delta": char})
                time.sleep(0.012)
            send_event("done", {})
            self.close_connection = True
        except Exception as exc:
            if stream_started:
                body = f"event: error\ndata: {json.dumps({'error': str(exc)}, ensure_ascii=False)}\n\n"
                self.wfile.write(body.encode("utf-8"))
                self.wfile.flush()
                self.close_connection = True
            else:
                self.json_response({"error": str(exc)}, status=500)

    def json_response(self, data: dict, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    model_config = get_model_config()
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("bkm-agent running at http://127.0.0.1:8000")
    print(f"model base url: {model_config['base_url']}")
    print(f"model name: {model_config['model']}")
    print(f"api key source: {model_config['key_source'] or 'missing'}")
    server.serve_forever()


if __name__ == "__main__":
    main()
