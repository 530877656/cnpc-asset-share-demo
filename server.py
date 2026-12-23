from __future__ import annotations

import json
import os
import sqlite3
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("ASSET_SHARE_DB", str(ROOT / "shared-demo.sqlite3"))).resolve()
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8787"))
MAX_BODY = 20 * 1024 * 1024
STATIC_FILES = {
    "index.html", "app.js", "styles.css", "xlsx.full.min.js",
    "cnpc-logo.png", "gas-station-bg.png", "cnpc-background.jpg",
    "asset-computer.jpg", "asset-meeting.jpg", "asset-desk.jpg",
    "asset-monitor.jpg", "asset-meter.jpg", "asset-cabinet.jpg", "asset-printer.jpg",
    "asset-computer-user.jpg", "asset-meeting-user.jpg", "asset-desk-user.jpg",
    "asset-monitor-user.jpg", "asset-meter-user.jpg", "asset-cabinet-user.jpg",
}
PAGE_ROUTES = {"assets", "assetDemands", "entry", "requests", "approvals", "goods", "goodsEntry", "goodsDemands", "goodsRequests", "goodsApprovals"}


def connect_db() -> sqlite3.Connection:
    db = sqlite3.connect(DB_PATH, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute(
        "CREATE TABLE IF NOT EXISTS shared_state ("
        "id INTEGER PRIMARY KEY CHECK(id = 1), "
        "revision INTEGER NOT NULL, state_json TEXT NOT NULL)"
    )
    return db


def encode(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class Handler(SimpleHTTPRequestHandler):
    server_version = "AssetShareTrial/1.0"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: https:; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
        super().end_headers()

    def translate_path(self, path: str) -> str:
        relative = unquote(urlsplit(path).path).lstrip("/")
        if relative == "":
            relative = "index.html"
        if relative not in STATIC_FILES:
            return str(ROOT / "__not_found__")
        return str(ROOT / relative)

    def list_directory(self, path):
        self.send_error(404, "Not Found")
        return None

    def send_json(self, status: int, value: object):
        body = encode(value)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = urlsplit(self.path).path
        if route.lstrip("/") in PAGE_ROUTES:
            target = "/?page=" + route.lstrip("/")
            self.send_response(302)
            self.send_header("Location", target)
            self.end_headers()
            return
        if route == "/api/state":
            with connect_db() as db:
                row = db.execute("SELECT revision, state_json FROM shared_state WHERE id = 1").fetchone()
            if row is None:
                self.send_json(200, {"revision": 0, "state": None})
            else:
                self.send_json(200, {"revision": row["revision"], "state": json.loads(row["state_json"])})
            return
        if route == "/health":
            self.send_json(200, {"ok": True})
            return
        super().do_GET()

    def do_PUT(self):
        if urlsplit(self.path).path != "/api/state":
            self.send_json(404, {"error": "not_found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            self.send_json(413, {"error": "invalid_body_size"})
            return
        try:
            payload = json.loads(self.rfile.read(length))
            state = payload["state"]
            expected = int(payload["expectedRevision"])
            if not isinstance(state, dict) or not isinstance(state.get("assets"), list) or not isinstance(state.get("requests"), list):
                raise ValueError("invalid_state")
            state_json = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            self.send_json(400, {"error": "invalid_payload"})
            return

        db = connect_db()
        try:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT revision, state_json FROM shared_state WHERE id = 1").fetchone()
            current = row["revision"] if row else 0
            if current != expected:
                db.rollback()
                self.send_json(409, {"error": "revision_conflict", "revision": current})
                return
            revision = current + 1
            db.execute(
                "INSERT INTO shared_state(id, revision, state_json) VALUES(1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET revision=excluded.revision, state_json=excluded.state_json",
                (revision, state_json),
            )
            db.commit()
            self.send_json(200, {"revision": revision})
        except sqlite3.Error:
            db.rollback()
            self.send_json(500, {"error": "storage_error"})
        finally:
            db.close()

    def log_message(self, fmt: str, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    with ThreadingHTTPServer((HOST, PORT), Handler) as server:
        server.daemon_threads = True
        print(f"Shared demo server listening at http://{HOST}:{PORT}", flush=True)
        server.serve_forever()

