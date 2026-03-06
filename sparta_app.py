"""
Local Sparta minutes app.

Serves the generated dashboard at `/`, exposes refresh status at `/api/status`,
and can rerun the full weekly pipeline through `/api/refresh`.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
from datetime import datetime
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Serve the Sparta minutes dashboard locally.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address.")
    parser.add_argument("--port", type=int, default=8000, help="Bind port.")
    parser.add_argument(
        "--python",
        dest="python_executable",
        default=None,
        help="Python executable to use when the app refreshes the pipeline.",
    )
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parent),
        help="Directory containing dashboard.html and generated assets.",
    )
    return parser.parse_args()


def make_handler(root: Path, python_executable: str | None):
    refresh_lock = threading.Lock()

    class SpartaAppHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(root), **kwargs)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/":
                self.path = "/dashboard.html"
            elif parsed.path == "/api/status":
                self.handle_status()
                return
            super().do_GET()

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/refresh":
                self.handle_refresh()
                return
            self.send_error(HTTPStatus.NOT_FOUND, "Unknown endpoint")

        def handle_status(self) -> None:
            state_path = root / "sparta_app_state.json"
            if state_path.exists():
                payload = json.loads(state_path.read_text(encoding="utf-8"))
            else:
                dashboard_path = root / "dashboard.html"
                payload = {
                    "last_refresh_status": "current-assets",
                    "last_refresh_at": datetime.fromtimestamp(
                        dashboard_path.stat().st_mtime
                    ).isoformat(timespec="seconds"),
                    "message": "Using the current generated dashboard assets.",
                }
            self.send_json(HTTPStatus.OK, payload)

        def handle_refresh(self) -> None:
            if not refresh_lock.acquire(blocking=False):
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {"error": "Refresh already in progress."},
                )
                return

            try:
                cmd = [sys.executable, "refresh_sparta_app.py"]
                if python_executable:
                    cmd.extend(["--python", python_executable])
                subprocess.run(cmd, cwd=root, check=True)
                state_path = root / "sparta_app_state.json"
                payload = json.loads(state_path.read_text(encoding="utf-8"))
                self.send_json(HTTPStatus.OK, payload)
            except subprocess.CalledProcessError as exc:
                self.send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {
                        "error": f"Refresh failed with exit code {exc.returncode}.",
                        "command": exc.cmd,
                    },
                )
            finally:
                refresh_lock.release()

        def send_json(self, status: HTTPStatus, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args) -> None:
            super().log_message(format, *args)

    return SpartaAppHandler


def main() -> None:
    args = parse_args()
    root = Path(args.root).resolve()
    if not (root / "dashboard.html").exists():
        raise FileNotFoundError(f"dashboard.html not found in {root}")

    handler = make_handler(root, args.python_executable)
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"Serving Sparta app on http://{args.host}:{args.port}")
    print(f"Root: {root}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
