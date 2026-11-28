"""Splash -> main handoff and the boot_status endpoint (spec section 2)."""
from __future__ import annotations

import time
import unittest

import app.main as main_module
from app.main import BootBridge, WindowApi, reveal_delay
from app.server import ALLOWED_GET, ALLOWED_POST


class RevealDelayTests(unittest.TestCase):
    def test_waits_the_remaining_time(self) -> None:
        self.assertAlmostEqual(reveal_delay(0.3), 1.0, places=3)

    def test_never_negative(self) -> None:
        self.assertEqual(reveal_delay(4.0), 0.0)

    def test_unshown_splash_uses_full_minimum(self) -> None:
        self.assertEqual(reveal_delay(-1.0), main_module.MIN_SPLASH_S)


class FakeWindow:
    def __init__(self) -> None:
        self.shown = 0
        self.destroyed = 0
        self.scripts: list[str] = []

    def show(self) -> None:
        self.shown += 1

    def destroy(self) -> None:
        self.destroyed += 1

    def evaluate_js(self, script: str) -> None:
        self.scripts.append(script)


class BootBridgeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._min = main_module.MIN_SPLASH_S
        main_module.MIN_SPLASH_S = 0.02
        self.splash = FakeWindow()
        self.main = FakeWindow()
        self.bridge = BootBridge()
        self.bridge.attach(self.splash, self.main)

    def tearDown(self) -> None:
        main_module.MIN_SPLASH_S = self._min

    def _wait_reveal(self, timeout: float = 2.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.main.shown and self.splash.destroyed:
                return
            time.sleep(0.01)

    def test_splash_ready_shows_the_splash(self) -> None:
        self.assertEqual(self.bridge.splash_ready(), {"ok": True})
        self.assertEqual(self.splash.shown, 1)

    def test_ui_ready_swaps_windows_once(self) -> None:
        self.bridge.splash_ready()
        first = self.bridge.ui_ready()
        self.assertTrue(first["ok"])
        self._wait_reveal()
        self.assertEqual(self.main.shown, 1)
        self.assertEqual(self.splash.destroyed, 1)
        self.assertTrue(any("__qzExit" in script for script in self.splash.scripts))

    def test_ui_ready_is_idempotent(self) -> None:
        self.bridge.splash_ready()
        self.bridge.ui_ready()
        second = self.bridge.ui_ready()
        self.assertFalse(second["ok"])
        self.assertEqual(second["error"], "already_ready")

    def test_splash_ready_after_reveal_is_refused(self) -> None:
        self.bridge.splash_ready()
        self.bridge.ui_ready()
        self._wait_reveal()
        self.assertEqual(self.bridge.splash_ready()["error"], "already_revealed")

    def test_reveal_survives_a_missing_splash_window(self) -> None:
        bridge = BootBridge()
        bridge.attach(None, self.main)
        bridge.splash_ready()
        bridge.ui_ready()
        self._wait_reveal()
        self.assertEqual(self.main.shown, 1)


class WindowApiSurfaceTests(unittest.TestCase):
    def test_api_exposes_the_handoff_methods(self) -> None:
        api = WindowApi(None)
        for name in ("splash_ready", "splash_stage", "ui_ready", "window_action", "open_external"):
            self.assertTrue(callable(getattr(api, name)), name)

    def test_splash_stage_echoes(self) -> None:
        self.assertEqual(WindowApi(None).splash_stage("scanning")["stage"], "scanning")


class EndpointAllowListTests(unittest.TestCase):
    def test_boot_status_is_allowed(self) -> None:
        self.assertIn("/api/boot_status", ALLOWED_GET)

    def test_sync_is_still_the_only_new_post(self) -> None:
        self.assertIn("/api/sync", ALLOWED_POST)
        self.assertNotIn("/api/boot_status", ALLOWED_POST)


if __name__ == "__main__":
    unittest.main()
