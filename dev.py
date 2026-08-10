"""Local development server.

Serves public/ as static files and handles POST /api/chat with the exact same
code that runs on Vercel (api/chat.py).

Usage:
    py dev.py            (Windows)
    python3 dev.py       (macOS / Linux)
"""

import json
import os
import sys
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
PUBLIC = ROOT / "public"
PORT = int(os.environ.get("PORT", "3000"))


PLACEHOLDER = "sk-ant-your-key-here"


def load_dotenv() -> None:
    """Minimal .env loader so you don't have to export variables by hand.

    A real value later in the file overrides an earlier one, and the template
    placeholder is ignored outright - otherwise a leftover placeholder line
    would silently shadow the real key pasted underneath it.
    """
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip("'\"")
        if not value or value == PLACEHOLDER:
            continue
        os.environ[key.strip()] = value


load_dotenv()

sys.path.insert(0, str(ROOT / "api"))
import chat  # noqa: E402  (imported after sys.path is set up)


class DevHandler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path.rstrip("/") != "/api/chat":
            self.send_error(404, "Not found")
            return

        status, payload = 200, {}
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > chat.MAX_REQUEST_BYTES:
                raise ValueError("That message is too long.")
            chat.check_limits(chat.client_ip_from(self.headers, self.client_address[0]))
            body = json.loads(self.rfile.read(length) or b"{}")
            payload = {"reply": chat.build_reply(body.get("messages"))}
        except chat.TooManyRequests as exc:
            status, payload = 429, {"error": str(exc)}
        except ValueError as exc:
            status, payload = 400, {"error": str(exc)}
        except chat.anthropic.AuthenticationError:
            status, payload = 500, {
                "error": "Your API key was rejected. Open the .env file in this folder and "
                         "check that the real key (starting with sk-ant-) is pasted after "
                         "ANTHROPIC_API_KEY= with no spaces or quotes. Then restart START.bat."
            }
        except chat.anthropic.RateLimitError:
            status, payload = 429, {"error": "Too many requests just now. Wait a few seconds and try again."}
        except Exception as exc:  # noqa: BLE001
            status, payload = 500, {"error": f"{type(exc).__name__}: {exc}"}
            print(f"[error] {type(exc).__name__}: {exc}", file=sys.stderr)

        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def main() -> None:
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        print("WARNING: no API key found. Open the .env file in this folder and paste "
              "your key after ANTHROPIC_API_KEY=\n")
    elif not key.startswith("sk-ant-"):
        print("WARNING: the key in .env doesn't look like an Anthropic key "
              "(it should start with 'sk-ant-'). Check for a typo or a partial paste.\n")
    else:
        print(f"API key loaded (ends in ...{key[-4:]}).\n")

    handler = partial(DevHandler, directory=str(PUBLIC))
    server = ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    url = f"http://127.0.0.1:{PORT}"

    # The socket is bound now, so the browser can't arrive too early.
    if os.environ.get("OPEN_BROWSER", "1") != "0":
        webbrowser.open(url)

    print(f"CV chatbot running at {url}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        server.server_close()


if __name__ == "__main__":
    main()
