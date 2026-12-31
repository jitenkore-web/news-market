"""Lightweight local HTTP server for instant Live Refresh & on-demand Hindi/English Neural TTS."""
from __future__ import annotations

import json
import mimetypes
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from news_engine import (
    AUDIO_DIR,
    DASHBOARD_HTML,
    ensure_audio_mp3,
    ensure_dirs,
    load_store,
    run_news_update,
)

HOST = "127.0.0.1"
PORT = 8765
REFRESH_LOCK = threading.Lock()


class NewsHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def _send_json(self, obj: dict, code: int = 200) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html", "/News_Market_Dashboard.html"):
            if not os.path.exists(DASHBOARD_HTML):
                run_news_update(pregen_audio=True, notify_urgent=False)
            with open(DASHBOARD_HTML, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return

        if parsed.path.startswith("/audio/"):
            fname = os.path.basename(parsed.path)
            fpath = os.path.join(AUDIO_DIR, fname)
            if not os.path.exists(fpath):
                self.send_error(404)
                return
            mime = mimetypes.guess_type(fpath)[0] or "audio/mpeg"
            file_size = os.path.getsize(fpath)
            range_hdr = self.headers.get("Range")
            if range_hdr and range_hdr.startswith("bytes="):
                spec = range_hdr[6:].split(",")[0].strip()
                parts = spec.split("-", 1)
                start = int(parts[0]) if parts[0] else 0
                end = int(parts[1]) if len(parts) > 1 and parts[1] else file_size - 1
                start = max(0, min(start, file_size - 1))
                end = max(start, min(end, file_size - 1))
                length = end - start + 1
                with open(fpath, "rb") as f:
                    f.seek(start)
                    chunk = f.read(length)
                self.send_response(206)
                self.send_header("Content-Type", mime)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                self.send_header("Content-Length", str(len(chunk)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(chunk)
                return
            with open(fpath, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)
            return

        if parsed.path == "/api/tts":
            qs = parse_qs(parsed.query)
            iid = (qs.get("id") or [""])[0].strip()
            lang = (qs.get("lang") or ["hi"])[0].strip()
            item = load_store().get(iid)
            if not item:
                self._send_json({"error": "not_found"}, 404)
                return
            rel = ensure_audio_mp3(item, lang=lang)
            self._send_json({"audio_url": rel or ""})
            return

        if parsed.path == "/api/health":
            self._send_json({"ok": True})
            return

        self.send_error(404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/refresh":
            with REFRESH_LOCK:
                res = run_news_update(pregen_audio=True, notify_urgent=False)
            self._send_json(res)
            return
        self.send_error(404)


def main() -> None:
    ensure_dirs()
    if "--no-browser" not in sys.argv:
        if not os.path.exists(DASHBOARD_HTML):
            run_news_update(pregen_audio=True, notify_urgent=False)
        else:
            threading.Thread(target=run_news_update, kwargs={"pregen_audio": True, "notify_urgent": False}, daemon=True).start()
        threading.Timer(0.8, lambda: webbrowser.open(f"http://{HOST}:{PORT}/")).start()
    server = ThreadingHTTPServer((HOST, PORT), NewsHandler)
    print(f"[News Market] Running at http://{HOST}:{PORT}/")
    server.serve_forever()


if __name__ == "__main__":
    main()
