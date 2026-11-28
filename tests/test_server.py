from __future__ import annotations

import http.client
import json
import shutil
import socket
import tempfile
import unittest
from pathlib import Path

from app.config import Settings
from app.font_scanner import sha256_file
from app.server import MAX_BODY, create_server, start_server
from tests.helpers import make_font_dir

TOKEN = "test-token-abcdefghijklmnop"


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.font_dir, cls.fonts = make_font_dir()
        if not cls.fonts:
            raise unittest.SkipTest("no sample fonts on this host")
        cls.dist = Path(tempfile.mkdtemp(prefix="qz-dist-"))
        (cls.dist / "index.html").write_text("<!doctype html><title>QASSIMZ FONTs</title>", encoding="utf-8")
        assets = cls.dist / "assets"
        assets.mkdir()
        (assets / "app.js").write_text("console.log('qz')", encoding="utf-8")
        cls.server = create_server(cls.dist, token=TOKEN, settings=Settings(show_system_fonts=True),
                                   scan_dirs=[cls.font_dir], use_cache=False)
        start_server(cls.server)
        cls.port = cls.server.server_address[1]
        cls.fonts_sha = [f.sha256 for f in cls.server.context.scan.fonts]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.dist, ignore_errors=True)
        shutil.rmtree(cls.font_dir, ignore_errors=True)

    # ---------- helpers ----------
    def request(self, method: str, path: str, *, headers: dict | None = None, body: bytes | None = None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            data = response.read()
            return response.status, dict(response.getheaders()), data
        finally:
            conn.close()

    def auth(self) -> dict:
        return {"X-QZ-Token": TOKEN}

    def post_json(self, path: str, payload: dict, *, headers: dict | None = None):
        merged = {"Content-Type": "application/json", **self.auth(), **(headers or {})}
        return self.request("POST", path, headers=merged, body=json.dumps(payload).encode())

    def raw(self, request_bytes: bytes) -> bytes:
        with socket.create_connection(("127.0.0.1", self.port), timeout=10) as sock:
            sock.sendall(request_bytes)
            chunks = []
            while True:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                chunks.append(chunk)
        return b"".join(chunks)

    # ---------- static ----------
    def test_index_is_served(self) -> None:
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("QASSIMZ FONTs", body.decode())
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("default-src 'self'", headers["Content-Security-Policy"])

    def test_spa_fallback_for_unknown_paths(self) -> None:
        status, _, body = self.request("GET", "/collections/anything")
        self.assertEqual(status, 200)
        self.assertIn("QASSIMZ FONTs", body.decode())

    def test_path_traversal_never_returns_source(self) -> None:
        response = self.raw(b"GET /../app/server.py HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
        self.assertNotIn(b"BaseHTTPRequestHandler", response)
        self.assertIn(b"200", response.split(b"\r\n")[0])

    # ---------- auth ----------
    def test_api_requires_token(self) -> None:
        status, _, body = self.request("GET", "/api/fonts")
        self.assertEqual(status, 403)
        self.assertFalse(json.loads(body)["ok"])

    def test_query_token_is_not_accepted_for_api(self) -> None:
        status, _, _ = self.request("GET", f"/api/fonts?t={TOKEN}")
        self.assertEqual(status, 403)

    def test_wrong_token_rejected(self) -> None:
        status, _, _ = self.request("GET", "/api/fonts", headers={"X-QZ-Token": TOKEN + "x"})
        self.assertEqual(status, 403)

    def test_fonts_endpoint_lists_scanned_fonts(self) -> None:
        status, _, body = self.request("GET", "/api/fonts", headers=self.auth())
        payload = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(len(payload["fonts"]), len(self.fonts))
        self.assertIn("stats", payload)
        self.assertEqual(payload["settings"]["language"], "ar")

    def test_font_file_requires_token_and_streams_bytes(self) -> None:
        sha = self.fonts_sha[0]
        status, _, _ = self.request("GET", f"/font-file/{sha}")
        self.assertEqual(status, 403)
        status, headers, body = self.request("GET", f"/font-file/{sha}?t={TOKEN}")
        self.assertEqual(status, 200)
        self.assertIn(headers["Content-Type"], ("font/ttf", "font/otf", "font/collection"))
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")

    def test_font_file_rejects_bad_id_and_traversal(self) -> None:
        for bad in ("..%2F..%2Fetc%2Fpasswd", "notahash", "A" * 63):
            status, _, _ = self.request("GET", f"/font-file/{bad}?t={TOKEN}")
            self.assertIn(status, (400, 404))

    def test_unknown_font_id_is_404(self) -> None:
        status, _, _ = self.request("GET", f"/font-file/{'c' * 64}?t={TOKEN}")
        self.assertEqual(status, 404)

    # ---------- post guards ----------
    def test_post_requires_token(self) -> None:
        status, _, _ = self.request("POST", "/api/rescan", headers={"Content-Type": "application/json"},
                                    body=b"{}")
        self.assertEqual(status, 403)

    def test_unknown_post_route_rejected(self) -> None:
        status, _, _ = self.post_json("/api/exec", {"cmd": "whoami"})
        self.assertEqual(status, 404)

    def test_get_on_post_route_is_rejected(self) -> None:
        status, _, _ = self.request("GET", "/api/install", headers=self.auth())
        self.assertEqual(status, 404)

    def test_body_size_cap(self) -> None:
        big = b'{"pad":"' + b"x" * (MAX_BODY + 10) + b'"}'
        status, _, _ = self.request("POST", "/api/rescan",
                                    headers={"Content-Type": "application/json", **self.auth()},
                                    body=big)
        self.assertEqual(status, 413)

    def test_content_type_is_enforced(self) -> None:
        status, _, _ = self.request("POST", "/api/rescan",
                                    headers={"Content-Type": "text/plain", **self.auth()}, body=b"{}")
        self.assertEqual(status, 415)

    def test_cross_origin_post_is_rejected(self) -> None:
        status, _, _ = self.post_json("/api/rescan", {}, headers={"Origin": "https://evil.example"})
        self.assertEqual(status, 403)

    def test_localhost_origin_is_allowed(self) -> None:
        status, _, _ = self.post_json("/api/rescan", {},
                                      headers={"Origin": f"http://127.0.0.1:{self.port}"})
        self.assertEqual(status, 200)

    def test_bad_host_header_is_rejected(self) -> None:
        response = self.raw(b"GET /api/health HTTP/1.1\r\nHost: evil.example\r\nConnection: close\r\n\r\n")
        self.assertIn(b"400", response.split(b"\r\n")[0])

    def test_unsupported_verbs_rejected(self) -> None:
        status, _, _ = self.request("PUT", "/api/rescan", headers=self.auth(), body=b"{}")
        self.assertEqual(status, 405)
        status, _, _ = self.request("OPTIONS", "/api/rescan")
        self.assertEqual(status, 405)

    # ---------- api behaviour ----------
    def test_rescan_returns_snapshot(self) -> None:
        status, _, body = self.post_json("/api/rescan", {"show_system_fonts": True})
        payload = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(len(payload["fonts"]), len(self.fonts))

    def test_settings_roundtrip(self) -> None:
        import os
        os.environ["QASSIMZ_FONTS_DATA_DIR"] = tempfile.mkdtemp(prefix="qz-data-")
        try:
            status, _, body = self.post_json("/api/settings", {"settings": {"specimen_size": 999,
                                                                            "theme": "neon"}})
            settings = json.loads(body)["settings"]
            self.assertEqual(status, 200)
            self.assertEqual(settings["specimen_size"], 72)
            self.assertEqual(settings["theme"], "dark")
        finally:
            os.environ.pop("QASSIMZ_FONTS_DATA_DIR", None)

    def test_install_on_linux_reports_unsupported(self) -> None:
        import sys
        if sys.platform == "win32":
            self.skipTest("linux-only expectation")
        status, _, body = self.post_json("/api/install", {"sha256": self.fonts_sha[0]})
        self.assertEqual(status, 501)
        self.assertEqual(json.loads(body)["error"], "unsupported_platform")

    def test_install_rejects_bad_sha(self) -> None:
        status, _, body = self.post_json("/api/install", {"sha256": "nope"})
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body)["error"], "bad_sha256")

    def test_fonts_expose_license_and_installed_fields(self) -> None:
        status, _, body = self.request("GET", "/api/fonts", headers=self.auth())
        payload = json.loads(body)
        self.assertEqual(status, 200)
        first = payload["fonts"][0]
        for key in ("license_badge", "license_text", "copyright", "installed"):
            self.assertIn(key, first)
        self.assertIsInstance(first["installed"], bool)

    def test_sync_is_not_implemented(self) -> None:
        # The old stub answered {"ok": True, "uploaded": 0} for work it never
        # did. /api/sync must never claim success again, signed in or not.
        status, _, body = self.post_json("/api/sync", {})
        self.assertEqual(status, 501)
        payload = json.loads(body)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"], "sync_not_implemented")

    def test_sync_get_is_unknown(self) -> None:
        # The dead GET branch is gone; /api/sync was never a GET route.
        status, _, _ = self.request("GET", "/api/sync", headers=self.auth())
        self.assertEqual(status, 404)

    def test_health(self) -> None:
        status, _, body = self.request("GET", "/api/health", headers=self.auth())
        payload = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertGreaterEqual(payload["fonts"], len(self.fonts))


if __name__ == "__main__":
    unittest.main()
