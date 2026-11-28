from __future__ import annotations

import shutil
import sys
import unittest

from app import font_installer
from app.font_installer import (
    InstallError,
    PlatformUnsupportedError,
    install_font,
    registry_value_name,
    target_file_name,
    uninstall_font,
    verify_sha256,
)
from tests.helpers import make_font_dir

SHA = "a" * 64


class NamingTests(unittest.TestCase):
    def test_target_name_is_sanitized_and_deterministic(self) -> None:
        name = target_file_name("Noto Sans Arabic", "Bold Italic", ".TTF", SHA)
        self.assertEqual(name, "QZ-Noto-Sans-Arabic-Bold-Italic-aaaaaaaa.ttf")

    def test_target_name_handles_empty_and_odd_characters(self) -> None:
        self.assertEqual(target_file_name("", "", "otf", SHA), "QZ-Font-Font-aaaaaaaa.otf")
        self.assertEqual(target_file_name("خط عربي", "عادي", ".ttf", SHA), "QZ-Font-Font-aaaaaaaa.ttf")

    def test_registry_value_names(self) -> None:
        self.assertEqual(registry_value_name("Cairo", "Bold", ".ttf"), "Cairo Bold (TrueType)")
        self.assertEqual(registry_value_name("Cairo", "Bold", ".OTF"), "Cairo Bold (OpenType)")
        self.assertEqual(registry_value_name("Cairo", "Regular", ".ttc"), "Cairo Regular (OpenType)")


class IntegrityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir, self.fonts = make_font_dir()
        if not self.fonts:
            self.skipTest("no sample fonts on this host")

    def tearDown(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_verify_accepts_matching_hash(self) -> None:
        from app.font_scanner import sha256_file
        verify_sha256(self.fonts[0], sha256_file(self.fonts[0]).upper())

    def test_verify_fails_closed_on_mismatch(self) -> None:
        with self.assertRaises(InstallError):
            verify_sha256(self.fonts[0], "b" * 64)


@unittest.skipIf(sys.platform == "win32", "non-Windows behaviour only")
class PlatformGuardTests(unittest.TestCase):
    def test_install_refuses_off_windows(self) -> None:
        with self.assertRaises(PlatformUnsupportedError):
            install_font("C:/fonts/Cairo.ttf", family="Cairo", style="Regular", sha256=SHA)

    def test_uninstall_refuses_off_windows(self) -> None:
        with self.assertRaises(PlatformUnsupportedError):
            uninstall_font("C:/fonts/Cairo.ttf", family="Cairo", style="Regular")

    def test_is_supported_false(self) -> None:
        self.assertFalse(font_installer.is_supported())


if __name__ == "__main__":
    unittest.main()
