"""Local web server behind the app's window. Listens on this computer only."""

import json
import os
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import paths
import updater

PAGE = paths.RESOURCES / "static" / "index.html"


class Backend:
    """Loads the download engine in the background; requests wait until it is ready."""

    def __init__(self):
        self._ready = threading.Event()
        self._error = None
        self.engine = self.jobs = None
        threading.Thread(target=self._load, daemon=True).start()

    def _load(self):
        try:
            updater.prepare()
            import engine
            self.engine, self.jobs = engine, engine.Jobs()
        except Exception as exc:
            self._error = exc
        finally:
            self._ready.set()

    def wait(self):
        self._ready.wait()
        if self._error:
            raise RuntimeError(f"The app could not start its engine: {self._error}")
        return self

    def busy(self):
        return bool(self.jobs and self.jobs.active())


backend = Backend()


def show_file(data):
    job = backend.wait().jobs.get(data.get("id")) if data.get("id") else None
    path = Path(job["file"]) if job and job["file"] else None
    if path and path.is_file():
        if paths.WINDOWS:
            subprocess.Popen(f'explorer /select,"{path}"')
        else:
            subprocess.Popen(["open", "-R", str(path)])
    else:
        paths.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        if paths.WINDOWS:
            os.startfile(paths.OUTPUT_DIR)
        else:
            subprocess.Popen(["open", str(paths.OUTPUT_DIR)])
    return {"ok": True}


def start_download(data):
    return {"id": backend.wait().jobs.start(
        data.get("url"), data.get("kind"), data.get("res"),
        data.get("audio_format", "mp3"), data.get("title", ""), data.get("label", ""),
    )}


def cancel_download(data):
    backend.wait().jobs.cancel(data.get("id"))
    return {"ok": True}


def health():
    """Checks that every packaged part really runs. Used to test builds."""
    def runs(*command):
        flags = subprocess.CREATE_NO_WINDOW if paths.WINDOWS else 0
        done = subprocess.run(command, capture_output=True, timeout=60, creationflags=flags)
        return done.returncode == 0

    import yt_dlp
    import yt_dlp_ejs
    return {
        "engine": yt_dlp.version.__version__,
        "engine_path": str(Path(yt_dlp.__file__).parent),
        "solver": yt_dlp_ejs.version,
        "mp3": runs(shutil.which("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "sine=d=0.2",
                    "-c:a", "libmp3lame", "-f", "null", "-"),
        "javascript": runs(shutil.which("deno"), "eval", "1 + 1"),
        "tools": [shutil.which("ffmpeg"), shutil.which("deno")],
    }


ACTIONS = {
    "/api/info": lambda data: backend.wait().engine.get_info(data.get("url")),
    "/api/download": start_download,
    "/api/cancel": cancel_download,
    "/api/show": show_file,
}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def _trusted(self):
        """Refuse websites that try to reach this server through a browser."""
        host = f"127.0.0.1:{self.server.server_port}"
        return self.headers.get("Host") == host and self.headers.get("Origin") in (None, f"http://{host}")

    def do_GET(self):
        if not self._trusted():
            return self._send(403, {"error": "forbidden"})
        if self.path == "/":
            return self._send(200, PAGE.read_bytes(), "text/html")
        try:
            if self.path == "/api/jobs":
                return self._send(200, backend.jobs.list() if backend.jobs else [])
            if self.path == "/api/health":
                backend.wait()
                return self._send(200, health())
        except Exception as exc:
            return self._send(500, {"error": str(exc)})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._trusted() or self.headers.get("Content-Type") != "application/json":
            return self._send(403, {"error": "forbidden"})
        action = ACTIONS.get(self.path)
        if not action:
            return self._send(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > 20_000:
                raise ValueError("body too large")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("expected an object")
            self._send(200, action(data))
        except Exception as exc:
            message = backend.engine.friendly_error(exc) if backend.engine else str(exc)
            self._send(400, {"error": message})

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows, reuse would let two copies share a port.
    allow_reuse_address = not paths.WINDOWS


def start(port=0):
    server = Server(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/"
