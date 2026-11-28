from __future__ import annotations

import hashlib
import shutil
import unittest
from unittest import mock

from app import font_scanner
from app.font_scanner import (
    FontCache,
    classify_license,
    FontScanError,
    detect_language,
    read_font,
    scan_fonts,
    sha256_file,
)
from tests.helpers import make_font_dir


class ReadFontTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir, self.fonts = make_font_dir()
        if not self.fonts:
            self.skipTest("no sample fonts on this host")

    def tearDown(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_reads_family_style_weight(self) -> None:
        record = read_font(self.fonts[0])
        self.assertTrue(record.family_name)
        self.assertTrue(record.style_name)
        self.assertGreaterEqual(record.weight_class, 1)
        self.assertLessEqual(record.weight_class, 1000)
        self.assertEqual(record.file_ext, self.fonts[0].suffix.lower())
        self.assertGreater(record.file_size_bytes, 0)
        self.assertEqual(record.face_count, 1)

    def test_sha256_matches_hashlib(self) -> None:
        record = read_font(self.fonts[0])
        expected = hashlib.sha256(self.fonts[0].read_bytes()).hexdigest()
        self.assertEqual(record.sha256, expected)
        self.assertEqual(sha256_file(self.fonts[0]), expected)

    def test_language_detection(self) -> None:
        record = read_font(self.fonts[0])
        self.assertIn(record.language_tag, ("ar", "en", "both"))
        for path in self.fonts:
            rec = read_font(path)
            if "arabic" in rec.family_name.casefold():
                self.assertIn(rec.language_tag, ("ar", "both"))

    def test_rejects_unknown_extension(self) -> None:
        bogus = self.dir / "notes.txt"
        bogus.write_text("not a font")
        with self.assertRaises(FontScanError):
            read_font(bogus)

    def test_rejects_corrupt_font(self) -> None:
        broken = self.dir / "broken.ttf"
        broken.write_bytes(b"\x00\x01\x00\x00" + b"junk" * 40)
        with self.assertRaises(FontScanError):
            read_font(broken)


class ScanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir, self.fonts = make_font_dir()
        if not self.fonts:
            self.skipTest("no sample fonts on this host")

    def tearDown(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_scan_returns_sorted_unique_fonts(self) -> None:
        result = scan_fonts([self.dir], include_system=True)
        self.assertEqual(len(result.fonts), len(self.fonts))
        self.assertEqual(result.failures, 0)
        families = [f.family_name.casefold() for f in result.fonts]
        self.assertEqual(families, sorted(families))

    def test_duplicates_are_deduped_by_sha256(self) -> None:
        shutil.copyfile(self.fonts[0], self.dir / ("copy-" + self.fonts[0].name))
        result = scan_fonts([self.dir], include_system=True)
        self.assertEqual(len(result.fonts), len(self.fonts))
        self.assertEqual(result.duplicates, 1)

    def test_system_filter_hides_default_windows_families(self) -> None:
        baseline = scan_fonts([self.dir], include_system=True)
        fake_system = frozenset(f.family_name.casefold() for f in baseline.fonts) | {
            "dejavu sans", "dejavu serif", "noto sans arabic", "liberation sans"
        }
        with mock.patch.object(font_scanner, "SYSTEM_FONT_FAMILIES", fake_system):
            result = scan_fonts([self.dir], include_system=False)
        self.assertEqual(result.fonts, [])
        with mock.patch.object(font_scanner, "SYSTEM_FONT_FAMILIES", fake_system):
            full = scan_fonts([self.dir], include_system=True)
        self.assertEqual(len(full.fonts), len(self.fonts))
        self.assertTrue(all(f.is_system for f in full.fonts))

    def test_cache_reuses_metadata(self) -> None:
        cache_path = self.dir / "cache.json"
        cache = FontCache(cache_path)
        first = scan_fonts([self.dir], include_system=True, cache=cache)
        self.assertTrue(cache_path.exists())
        second = scan_fonts([self.dir], include_system=True, cache=FontCache(cache_path))
        self.assertEqual([f.sha256 for f in first.fonts], [f.sha256 for f in second.fonts])

    def test_limit_caps_work(self) -> None:
        result = scan_fonts([self.dir], include_system=True, limit=1)
        self.assertLessEqual(result.scanned_files, 1)

    def test_missing_directory_is_not_an_error(self) -> None:
        result = scan_fonts([self.dir / "nope"], include_system=True)
        self.assertEqual(result.fonts, [])
        self.assertEqual(result.scanned_dirs, [str(self.dir / "nope")])

    def test_scan_dirs_from_env(self) -> None:
        import os
        with mock.patch.dict(os.environ, {"QASSIMZ_FONTS_SCAN_DIRS": str(self.dir)}):
            self.assertEqual(font_scanner.default_scan_dirs(), [self.dir])


class LicenseTests(unittest.TestCase):
    def test_ofl_is_detected(self) -> None:
        self.assertEqual(classify_license("This Font Software is licensed under the SIL Open Font License, Version 1.1."), "ofl")
        self.assertEqual(classify_license("Licensed under the OFL."), "ofl")

    def test_free_licenses(self) -> None:
        self.assertEqual(classify_license("Licensed under the Apache License, Version 2.0"), "free")
        self.assertEqual(classify_license("Released under the MIT license"), "free")

    def test_copyright_without_open_license(self) -> None:
        self.assertEqual(classify_license("", "Copyright 2024 Example Foundry"), "copyrighted")
        self.assertEqual(classify_license("Commercial license available", ""), "copyrighted")

    def test_unknown_when_empty(self) -> None:
        self.assertEqual(classify_license("", ""), "unknown")

    def test_real_font_license_fields_are_read(self) -> None:
        import shutil
        from tests.helpers import make_font_dir

        folder, fonts = make_font_dir()
        try:
            if not fonts:
                self.skipTest("no sample fonts on this host")
            record = read_font(fonts[0])
            self.assertIn(record.license_badge, ("ofl", "free", "copyrighted", "unknown"))
            self.assertIsInstance(record.license_text, str)
            self.assertIsInstance(record.copyright, str)
        finally:
            shutil.rmtree(folder, ignore_errors=True)


class LanguageTests(unittest.TestCase):
    def test_latin_only(self) -> None:
        class FakeCmap:
            def getBestCmap(self):
                return {0x41: "A", 0x61: "a"}

        self.assertEqual(detect_language(FakeCmap()), "en")

    def test_arabic_and_latin(self) -> None:
        class FakeCmap:
            def getBestCmap(self):
                return {0x41: "A", 0x0627: "alef"}

        self.assertEqual(detect_language(FakeCmap()), "both")

    def test_arabic_only(self) -> None:
        class FakeCmap:
            def getBestCmap(self):
                return {0x0627: "alef", 0x0644: "lam"}

        self.assertEqual(detect_language(FakeCmap()), "ar")

    def test_broken_font_defaults_to_english(self) -> None:
        class Broken:
            def getBestCmap(self):
                raise ValueError("no cmap")

        self.assertEqual(detect_language(Broken()), "en")


if __name__ == "__main__":
    unittest.main()
