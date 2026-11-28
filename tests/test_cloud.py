"""Cloud account tests: Supabase auth client and its local endpoints.

A stub HTTP server stands in for a Supabase project, so the whole sign-in path
runs here without network access or a real project.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from app.auth_store import AuthStore
from app.config import Settings
from app.server import create_server, start_server
from app.font_scanner import read_font
from app.supabase_sync import CloudError, SupabaseAuth, SupabaseCloud, normalize_url
from tests.helpers import make_font_dir

TOKEN = "test-token-cloud-1234567890"
ANON = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoiYW5vbiIsInRlc3QiOjF9.c2lnbmF0dXJlLXRlc3Q"
PUBLISHABLE = "sb_publishable_test_0123456789abcdef"
EMAIL = "ahmed@example.com"
PASSWORD = "correct-horse-battery"


class StubSupabase(BaseHTTPRequestHandler):
    """Minimal Supabase auth surface: signup, password grant, refresh, logout."""

    protocol_version = "HTTP/1.1"
    calls: list[tuple[str, str]] = []
    last_headers: dict = {}
    objects: dict[str, bytes] = {}
    rows: list[dict] = []

    def log_message(self, *args):  # keep test output clean
        return

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _session(self, refresh: str = "refresh-1") -> dict:
        return {
            "access_token": "access-1",
            "refresh_token": refresh,
            "expires_in": 3600,
            "user": {"id": "user-uuid-1", "email": EMAIL},
        }

    def do_POST(self):  # noqa: N802
        parts = urlsplit(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        StubSupabase.calls.append((parts.path, parts.query))
        StubSupabase.last_headers = {k.lower(): v for k, v in self.headers.items()}
        if self.headers.get("apikey") not in {ANON, PUBLISHABLE}:
            self._json(401, {"msg": "Invalid API key"})
            return
        if parts.path.startswith("/storage/v1/object/"):
            if not self.headers.get("Authorization", "").startswith("Bearer access-"):
                self._json(401, {"message": "JWT required"})
                return
            StubSupabase.objects[parts.path[len("/storage/v1/object/"):]] = raw
            self._json(200, {"Key": parts.path})
            return
        if parts.path == "/rest/v1/fonts":
            if not self.headers.get("Authorization", "").startswith("Bearer access-"):
                self._json(401, {"message": "JWT required"})
                return
            row = json.loads(raw.decode() or "{}")
            StubSupabase.rows = [r for r in StubSupabase.rows
                                 if (r.get("user_id"), r.get("sha256")) != (row.get("user_id"), row.get("sha256"))]
            StubSupabase.rows.append(row)
            self._json(201, {})
            return
        body = json.loads(raw.decode() or "{}")
        if parts.path == "/auth/v1/token" and "grant_type=password" in parts.query:
            if body.get("email") == EMAIL and body.get("password") == PASSWORD:
                self._json(200, self._session())
            else:
                self._json(400, {"error_code": "invalid_credentials", "msg": "Invalid login credentials"})
            return
        if parts.path == "/auth/v1/token" and "grant_type=refresh_token" in parts.query:
            if body.get("refresh_token") == "refresh-1":
                self._json(200, self._session("refresh-2"))
            else:
                self._json(400, {"error_code": "invalid_grant", "msg": "Invalid Refresh Token"})
            return
        if parts.path == "/auth/v1/signup":
            if body.get("email") == "taken@example.com":
                self._json(422, {"error_code": "user_already_exists", "msg": "User already registered"})
            elif len(str(body.get("password", ""))) < 6:
                self._json(422, {"error_code": "weak_password", "msg": "Password too short"})
            else:
                self._json(200, self._session("refresh-signup"))
            return
        if parts.path == "/auth/v1/logout":
            self._json(204, {})
            return
        self._json(404, {"msg": "not found"})

    def do_GET(self):  # noqa: N802
        parts = urlsplit(self.path)
        StubSupabase.calls.append((parts.path, parts.query))
        if parts.path.startswith("/storage/v1/object/"):
            payload = StubSupabase.objects.get(parts.path[len("/storage/v1/object/"):])
            if payload is None:
                self._json(404, {"message": "Object not found"})
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if parts.path == "/rest/v1/fonts":
            self._json(200, StubSupabase.rows)
            return
        self._json(404, {"msg": "not found"})

    def do_DELETE(self):  # noqa: N802
        parts = urlsplit(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        StubSupabase.calls.append((parts.path, parts.query))
        if parts.path.startswith("/storage/v1/object/"):
            StubSupabase.objects.pop(parts.path[len("/storage/v1/object/"):], None)
            self._json(200, {"message": "removed"})
            return
        if parts.path == "/rest/v1/fonts":
            want = (parts.query.split("sha256=eq.")[-1] if "sha256=eq." in parts.query else "")
            StubSupabase.rows = [r for r in StubSupabase.rows if r.get("sha256") != want]
            self._json(204, {})
            return
        self._json(404, {"msg": "not found"})


class CloudDefaultsTests(unittest.TestCase):
    """The shipped project is built in: users never paste a URL or key."""

    def test_settings_ship_with_the_project(self) -> None:
        from app.config import DEFAULT_CLOUD_KEY, DEFAULT_CLOUD_URL, Settings

        settings = Settings()
        self.assertEqual(settings.cloud_url, DEFAULT_CLOUD_URL)
        self.assertEqual(settings.cloud_anon_key, DEFAULT_CLOUD_KEY)
        self.assertTrue(DEFAULT_CLOUD_URL.startswith("https://"))
        self.assertIn(".supabase.co", DEFAULT_CLOUD_URL)
        self.assertTrue(DEFAULT_CLOUD_KEY.startswith("sb_publishable_"))

    def test_blank_values_fall_back_to_the_built_in_project(self) -> None:
        from app.config import DEFAULT_CLOUD_KEY, DEFAULT_CLOUD_URL, Settings

        clean = Settings(cloud_url="", cloud_anon_key="").sanitized()
        self.assertEqual(clean.cloud_url, DEFAULT_CLOUD_URL)
        self.assertEqual(clean.cloud_anon_key, DEFAULT_CLOUD_KEY)

    def test_an_override_still_wins(self) -> None:
        from app.config import Settings

        clean = Settings(cloud_url="https://other.supabase.co", cloud_anon_key="sb_publishable_x").sanitized()
        self.assertEqual(clean.cloud_url, "https://other.supabase.co")
        self.assertEqual(clean.cloud_anon_key, "sb_publishable_x")

    def test_a_fresh_install_reports_configured(self) -> None:
        dist = Path(tempfile.mkdtemp(prefix="qz-dist-"))
        data = Path(tempfile.mkdtemp(prefix="qz-data-"))
        (dist / "index.html").write_text("<!doctype html><title>QASSIMZ FONTs</title>", encoding="utf-8")
        old = os.environ.get("QASSIMZ_FONTS_DATA_DIR")
        os.environ["QASSIMZ_FONTS_DATA_DIR"] = str(data)
        try:
            server = create_server(dist, token=TOKEN, settings=None, scan_dirs=[data], use_cache=False)
            start_server(server)
            port = server.server_address[1]
            import http.client

            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("GET", "/api/cloud", headers={"X-QZ-Token": TOKEN})
            data_json = json.loads(conn.getresponse().read().decode() or "{}")
            conn.close()
            server.shutdown()
            server.server_close()
            self.assertTrue(data_json["configured"])
            self.assertFalse(data_json["signed_in"])
        finally:
            if old is None:
                os.environ.pop("QASSIMZ_FONTS_DATA_DIR", None)
            else:
                os.environ["QASSIMZ_FONTS_DATA_DIR"] = old
            shutil.rmtree(dist, ignore_errors=True)
            shutil.rmtree(data, ignore_errors=True)


class CloudClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), StubSupabase)
        threading.Thread(target=cls.stub.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.stub.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.stub.shutdown()
        cls.stub.server_close()

    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="qz-cloud-"))
        self.store = AuthStore(self.dir / "auth.json")
        self.client = SupabaseAuth(self.base, ANON, store=self.store)

    def tearDown(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_url_normalisation(self) -> None:
        self.assertEqual(normalize_url("abc.supabase.co"), "https://abc.supabase.co")
        self.assertEqual(normalize_url("https://abc.supabase.co/"), "https://abc.supabase.co")
        self.assertEqual(normalize_url("https://abc.supabase.co/"), "https://abc.supabase.co")
        with self.assertRaises(CloudError):
            normalize_url("")
        with self.assertRaises(CloudError):
            normalize_url("ftp://abc.supabase.co")

    def test_sign_in_then_status(self) -> None:
        result = self.client.sign_in(EMAIL, PASSWORD)
        self.assertTrue(result["signed_in"])
        self.assertEqual(result["email"], EMAIL)
        self.assertEqual(self.client.status()["user_id"], "user-uuid-1")
        self.assertEqual(self.client.access_token(), "access-1")

    def test_bad_password_is_friendly(self) -> None:
        with self.assertRaises(CloudError) as ctx:
            self.client.sign_in(EMAIL, "wrong-password")
        self.assertEqual(ctx.exception.code, "invalid_credentials")
        self.assertFalse(self.client.status()["signed_in"])

    def test_failed_cloud_request_is_logged(self) -> None:
        # Cloud failures must reach the "qassimz.fonts.cloud" logger (codes
        # and paths only — never tokens or bodies) so a failed sync leaves
        # a trace in qassimz-fonts.log.
        with self.assertLogs("qassimz.fonts.cloud", level="WARNING") as logs:
            with self.assertRaises(CloudError):
                self.client.sign_in(EMAIL, "wrong-password")
        self.assertTrue(any("invalid_credentials" in line for line in logs.output))
        self.assertFalse(any("wrong-password" in line for line in logs.output))

    def test_sign_up_reports_existing_account(self) -> None:
        with self.assertRaises(CloudError) as ctx:
            self.client.sign_up("taken@example.com", PASSWORD)
        self.assertEqual(ctx.exception.code, "user_exists")

    def test_refresh_rotates_the_token(self) -> None:
        self.client.sign_in(EMAIL, PASSWORD)
        refreshed = self.client.refresh()
        self.assertIsNotNone(refreshed)
        session = self.store.load_session() or {}
        self.assertEqual(session["refresh_token"], "refresh-2")
        self.assertEqual(session["email"], EMAIL)

    def test_sign_out_clears_the_session(self) -> None:
        self.client.sign_in(EMAIL, PASSWORD)
        result = self.client.sign_out()
        self.assertFalse(result["signed_in"])
        self.assertIsNone(self.client.access_token())

    def test_publishable_key_is_sent_as_bearer(self) -> None:
        client = SupabaseAuth(self.base, PUBLISHABLE, store=self.store)
        result = client.sign_in(EMAIL, PASSWORD)
        self.assertTrue(result["signed_in"])
        self.assertEqual(StubSupabase.last_headers.get("apikey"), PUBLISHABLE)
        self.assertEqual(StubSupabase.last_headers.get("authorization"), f"Bearer {PUBLISHABLE}")

    def test_wrong_anon_key_is_rejected(self) -> None:
        client = SupabaseAuth(self.base, "x" * 48, store=self.store)
        with self.assertRaises(CloudError) as ctx:
            client.sign_in(EMAIL, PASSWORD)
        self.assertEqual(ctx.exception.status, 401)


class CloudEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), StubSupabase)
        threading.Thread(target=cls.stub.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.stub.server_address[1]}"
        cls.dist = Path(tempfile.mkdtemp(prefix="qz-dist-"))
        (cls.dist / "index.html").write_text("<!doctype html><title>QASSIMZ FONTs</title>", encoding="utf-8")
        cls.data = Path(tempfile.mkdtemp(prefix="qz-data-"))
        cls.server = create_server(cls.dist, token=TOKEN,
                                   settings=Settings(cloud_url=cls.base, cloud_anon_key=ANON),
                                   scan_dirs=[cls.data], use_cache=False)
        start_server(cls.server)
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.dist, ignore_errors=True)
        shutil.rmtree(cls.data, ignore_errors=True)

    def _call(self, method: str, path: str, payload: dict | None = None):
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"X-QZ-Token": TOKEN}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode()
            headers["Content-Type"] = "application/json"
            headers["Origin"] = f"http://127.0.0.1:{self.port}"
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        data = json.loads(response.read().decode() or "{}")
        conn.close()
        return response.status, data

    def test_status_configured_signed_out(self) -> None:
        status, data = self._call("GET", "/api/cloud")
        self.assertEqual(status, 200)
        self.assertTrue(data["configured"])
        self.assertFalse(data["signed_in"])

    def test_sign_in_and_out_through_the_api(self) -> None:
        status, data = self._call("POST", "/api/cloud/sign_in", {"email": EMAIL, "password": PASSWORD})
        self.assertEqual(status, 200, data)
        self.assertTrue(data["signed_in"])
        status, data = self._call("GET", "/api/cloud")
        self.assertTrue(data["signed_in"])
        self.assertEqual(data["email"], EMAIL)
        status, data = self._call("POST", "/api/cloud/sign_out", {})
        self.assertEqual(status, 200)
        self.assertFalse(data["signed_in"])

    def test_sign_in_rejects_bad_password(self) -> None:
        status, data = self._call("POST", "/api/cloud/sign_in", {"email": EMAIL, "password": "nope-nope"})
        self.assertEqual(status, 401)
        self.assertEqual(data["error"], "invalid_credentials")

    def test_sign_in_validates_input(self) -> None:
        status, data = self._call("POST", "/api/cloud/sign_in", {"email": "not-an-email", "password": PASSWORD})
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "invalid_input")
        status, data = self._call("POST", "/api/cloud/sign_up", {"email": EMAIL, "password": "123"})
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "weak_password")

    def test_config_accepts_a_project_url_and_rejects_junk(self) -> None:
        status, data = self._call("POST", "/api/cloud/config", {"url": self.base, "anon_key": ANON})
        self.assertEqual(status, 200, data)
        status, data = self._call("POST", "/api/cloud/config", {"url": "", "anon_key": ANON})
        self.assertEqual(status, 400)
        status, data = self._call("POST", "/api/cloud/config", {"url": self.base, "anon_key": "short"})
        self.assertEqual(status, 400)


class CloudFontClientTests(unittest.TestCase):
    """Upload, list, download and delete against the stub project."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), StubSupabase)
        threading.Thread(target=cls.stub.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.stub.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.stub.shutdown()
        cls.stub.server_close()

    def setUp(self) -> None:
        StubSupabase.objects.clear()
        StubSupabase.rows.clear()
        StubSupabase.calls.clear()
        self.dir = Path(tempfile.mkdtemp(prefix="qz-cloudfiles-"))
        self.font_dir, self.fonts = make_font_dir()
        if not self.fonts:
            self.skipTest("no sample font on this host")
        self.store = AuthStore(self.dir / "auth.json")
        self.client = SupabaseCloud(self.base, ANON, store=self.store)
        self.client.sign_in(EMAIL, PASSWORD)
        self.record = read_font(self.fonts[0])

    def tearDown(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)
        shutil.rmtree(self.font_dir, ignore_errors=True)

    def test_upload_writes_object_and_row(self) -> None:
        self.assertTrue(self.client.upload(self.record))
        obj = f"user-fonts/user-uuid-1/{self.record.sha256}{self.record.file_ext.lower()}"
        self.assertIn(obj, StubSupabase.objects)
        self.assertEqual(len(StubSupabase.rows), 1)
        row = StubSupabase.rows[0]
        self.assertEqual(row["sha256"], self.record.sha256)
        self.assertEqual(row["user_id"], "user-uuid-1")
        self.assertEqual(row["storage_path"], f"user-uuid-1/{self.record.sha256}{self.record.file_ext.lower()}")
        self.assertTrue(any("on_conflict" in query for _path, query in StubSupabase.calls))

    def test_upload_needs_a_session(self) -> None:
        self.client.sign_out()
        with self.assertRaises(CloudError) as ctx:
            self.client.upload(self.record)
        self.assertEqual(ctx.exception.code, "not_signed_in")

    def test_list_returns_uploaded_rows(self) -> None:
        self.client.upload(self.record)
        rows = self.client.list_fonts()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["family"], self.record.family_name)

    def test_download_verifies_and_writes_the_file(self) -> None:
        self.client.upload(self.record)
        row = self.client.list_fonts()[0]
        out = self.client.download(row, self.dir / "cache")
        self.assertTrue(out.is_file())
        self.assertEqual(out.name, f"{self.record.sha256}{self.record.file_ext.lower()}")
        self.assertEqual(out.read_bytes(), self.fonts[0].read_bytes())
        self.assertEqual(read_font(out).sha256, self.record.sha256)

    def test_download_rejects_a_checksum_mismatch(self) -> None:
        self.client.upload(self.record)
        row = self.client.list_fonts()[0]
        obj = f"user-fonts/{row['storage_path']}"
        StubSupabase.objects[obj] = b"not the font you asked for"
        with self.assertRaises(CloudError) as ctx:
            self.client.download(row, self.dir / "cache")
        self.assertEqual(ctx.exception.code, "checksum_mismatch")
        self.assertFalse((self.dir / "cache" / f"{self.record.sha256}.ttf").exists())

    def test_download_rejects_a_row_outside_the_account(self) -> None:
        self.client.upload(self.record)
        row = dict(self.client.list_fonts()[0])
        row["storage_path"] = "someone-else/abc.ttf"
        with self.assertRaises(CloudError) as ctx:
            self.client.download(row, self.dir / "cache")
        self.assertEqual(ctx.exception.code, "bad_response")

    def test_download_rejects_a_bad_checksum(self) -> None:
        with self.assertRaises(CloudError) as ctx:
            self.client.download({"sha256": "xyz", "storage_path": "user-uuid-1/a.ttf"}, self.dir)
        self.assertEqual(ctx.exception.code, "bad_response")

    def test_delete_removes_object_and_row(self) -> None:
        self.client.upload(self.record)
        row = self.client.list_fonts()[0]
        self.client.delete(self.record.sha256, row["storage_path"])
        self.assertEqual(StubSupabase.rows, [])
        self.assertEqual(StubSupabase.objects, {})


class CloudFontEndpointTests(unittest.TestCase):
    """The /api/cloud/* font routes end to end over HTTP."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), StubSupabase)
        threading.Thread(target=cls.stub.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.stub.server_address[1]}"
        cls.data_dir = Path(tempfile.mkdtemp(prefix="qz-clouddata-"))
        cls.old_data_env = os.environ.get("QASSIMZ_FONTS_DATA_DIR")
        os.environ["QASSIMZ_FONTS_DATA_DIR"] = str(cls.data_dir)
        cls.font_dir, cls.fonts = make_font_dir()
        cls.dist = Path(tempfile.mkdtemp(prefix="qz-dist-"))
        (cls.dist / "index.html").write_text("<!doctype html><title>QASSIMZ FONTs</title>", encoding="utf-8")
        cls.server = create_server(cls.dist, token=TOKEN,
                                   settings=Settings(cloud_url=cls.base, cloud_anon_key=ANON, show_system_fonts=True),
                                   scan_dirs=[cls.font_dir], use_cache=False)
        start_server(cls.server)
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        if cls.old_data_env is None:
            os.environ.pop("QASSIMZ_FONTS_DATA_DIR", None)
        else:
            os.environ["QASSIMZ_FONTS_DATA_DIR"] = cls.old_data_env
        for path in (cls.dist, cls.font_dir, cls.data_dir):
            shutil.rmtree(path, ignore_errors=True)

    def setUp(self) -> None:
        StubSupabase.objects.clear()
        StubSupabase.rows.clear()
        self._call("POST", "/api/cloud/sign_out", {})

    def _call(self, method: str, path: str, payload: dict | None = None):
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"X-QZ-Token": TOKEN}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode()
            headers["Content-Type"] = "application/json"
            headers["Origin"] = f"http://127.0.0.1:{self.port}"
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        data = json.loads(response.read().decode() or "{}")
        conn.close()
        return response.status, data

    def _sign_in(self) -> None:
        status, data = self._call("POST", "/api/cloud/sign_in", {"email": EMAIL, "password": PASSWORD})
        self.assertEqual(status, 200, data)

    def test_font_list_needs_a_session(self) -> None:
        status, data = self._call("GET", "/api/cloud/fonts")
        self.assertEqual(status, 401, data)
        self.assertEqual(data["error"], "not_signed_in")

    def test_sync_up_uploads_the_library_once(self) -> None:
        if not self.fonts:
            self.skipTest("no sample font on this host")
        self._sign_in()
        status, data = self._call("POST", "/api/cloud/sync_up", {})
        self.assertEqual(status, 200, data)
        self.assertEqual(data["total"], len(self.fonts))
        self.assertEqual(data["uploaded"], len(self.fonts))
        self.assertEqual(data["failed"], [])
        status, data = self._call("POST", "/api/cloud/sync_up", {})
        self.assertEqual(status, 200, data)
        self.assertEqual(data["uploaded"], 0)
        self.assertEqual(data["skipped"], len(self.fonts))

    def test_sync_up_success_means_real_uploads(self) -> None:
        """Any ok: True from a sync must mean fonts really reached the cloud.

        The old /api/sync stub reported success with zero uploads; this pins
        the opposite contract on the real route — every reported upload is
        backed by one stored object and one stored row in the stub project.
        """
        if not self.fonts:
            self.skipTest("no sample font on this host")
        self._sign_in()
        status, data = self._call("POST", "/api/cloud/sync_up", {})
        self.assertEqual(status, 200, data)
        self.assertTrue(data["ok"])
        self.assertEqual(data["uploaded"], len(self.fonts))
        self.assertEqual(len(StubSupabase.objects), len(self.fonts))
        self.assertEqual(len(StubSupabase.rows), len(self.fonts))
        expected = {record.sha256 for record in self.server.context.scan.fonts}
        self.assertEqual({row["sha256"] for row in StubSupabase.rows}, expected)

    def test_legacy_sync_never_claims_success(self) -> None:
        """The retired /api/sync route answers 501, never a fake ok: True."""
        status, data = self._call("POST", "/api/sync", {})
        self.assertEqual(status, 501, data)
        self.assertFalse(data["ok"])
        self.assertEqual(data["error"], "sync_not_implemented")

    def test_cloud_list_then_delete(self) -> None:
        if not self.fonts:
            self.skipTest("no sample font on this host")
        self._sign_in()
        self._call("POST", "/api/cloud/sync_up", {})
        status, data = self._call("GET", "/api/cloud/fonts")
        self.assertEqual(status, 200, data)
        self.assertEqual(data["count"], len(self.fonts))
        row = data["fonts"][0]
        status, data = self._call("POST", "/api/cloud/delete",
                                  {"sha256": row["sha256"], "storage_path": row["storage_path"]})
        self.assertEqual(status, 200, data)
        status, data = self._call("GET", "/api/cloud/fonts")
        self.assertEqual(data["count"], len(self.fonts) - 1)

    def _raw(self, path: str, token: str | None = TOKEN):
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        suffix = f"?t={token}" if token else ""
        conn.request("GET", f"{path}{suffix}")
        response = conn.getresponse()
        body = response.read()
        status = response.status
        conn.close()
        return status, body

    def test_preview_streams_the_file_without_writing_it(self) -> None:
        if not self.fonts:
            self.skipTest("no sample font on this host")
        self._sign_in()
        self._call("POST", "/api/cloud/sync_up", {})
        row = self._call("GET", "/api/cloud/fonts")[1]["fonts"][0]
        cache = self.data_dir / "cloud"
        shutil.rmtree(cache, ignore_errors=True)
        status, body = self._raw(f"/cloud-font-file/{row['sha256']}")
        self.assertEqual(status, 200)
        self.assertEqual(len(body), row["size_bytes"])
        source = next(f for f in self.fonts if hashlib.sha256(f.read_bytes()).hexdigest() == row["sha256"])
        self.assertEqual(body, source.read_bytes())
        self.assertFalse((cache / f"{row['sha256']}.ttf").exists(), "preview must not cache the file")
        self.assertFalse((cache / f"{row['sha256']}.otf").exists(), "preview must not cache the file")

    def test_preview_needs_the_session_token(self) -> None:
        status, _body = self._raw("/cloud-font-file/" + "a" * 64, token=None)
        self.assertEqual(status, 403)

    def test_preview_rejects_a_bad_checksum(self) -> None:
        self._sign_in()
        status, _body = self._raw("/cloud-font-file/not-a-hash")
        self.assertEqual(status, 400)

    def test_preview_of_a_font_outside_the_cloud_is_a_clean_error(self) -> None:
        self._sign_in()
        status, body = self._raw("/cloud-font-file/" + "c" * 64)
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body.decode())["error"], "font_not_in_cloud")

    def test_single_upload_route(self) -> None:
        if not self.fonts:
            self.skipTest("no sample font on this host")
        self._sign_in()
        local = self._call("GET", "/api/fonts")[1]["fonts"][0]
        status, data = self._call("POST", "/api/cloud/upload", {"sha256": local["sha256"]})
        self.assertEqual(status, 200, data)
        self.assertEqual(self._call("GET", "/api/cloud/fonts")[1]["count"], 1)
        status, data = self._call("POST", "/api/cloud/upload", {"sha256": "b" * 64})
        self.assertEqual(status, 404)
        self.assertEqual(data["error"], "font_not_found")

    def test_the_download_route_is_gone(self) -> None:
        self._sign_in()
        status, data = self._call("POST", "/api/cloud/download", {"sha256": "a" * 64})
        self.assertEqual(status, 404)
        self.assertEqual(data["error"], "not_found")

    def test_install_validates_the_checksum_argument(self) -> None:
        self._sign_in()
        status, data = self._call("POST", "/api/cloud/install", {"sha256": "nope"})
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "bad_sha256")

    def test_install_of_an_unknown_font_is_a_clean_error(self) -> None:
        self._sign_in()
        status, data = self._call("POST", "/api/cloud/install", {"sha256": "a" * 64})
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "font_not_in_cloud")

    def test_install_from_cloud_is_windows_only(self) -> None:
        if not self.fonts:
            self.skipTest("no sample font on this host")
        self._sign_in()
        self._call("POST", "/api/cloud/sync_up", {})
        row = self._call("GET", "/api/cloud/fonts")[1]["fonts"][0]
        status, data = self._call("POST", "/api/cloud/install", {"sha256": row["sha256"]})
        if sys.platform == "win32":
            self.assertEqual(status, 200, data)
            self.assertTrue(data["installed"])
        else:
            self.assertEqual(status, 501, data)
            self.assertEqual(data["error"], "unsupported_platform")



if __name__ == "__main__":
    unittest.main()
