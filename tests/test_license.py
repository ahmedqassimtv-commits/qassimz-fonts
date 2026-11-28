"""License/rights extraction from the font name table (spec section 5)."""
from __future__ import annotations

import unittest

from app.font_scanner import classify_license, read_license_fields


class FakeNameTable:
    def __init__(self, values: dict[int, str]) -> None:
        self._values = values

    def getDebugName(self, name_id: int) -> str | None:  # noqa: N802 (fontTools API)
        return self._values.get(name_id)


class FakeFont:
    def __init__(self, values: dict[int, str]) -> None:
        self._name = FakeNameTable(values)

    def __getitem__(self, key: str) -> FakeNameTable:
        if key != "name":
            raise KeyError(key)
        return self._name


class ClassifyLicenseTests(unittest.TestCase):
    def test_ofl_from_full_name(self) -> None:
        self.assertEqual(classify_license("This Font Software is licensed under the SIL Open Font License, Version 1.1."), "ofl")

    def test_ofl_from_short_code(self) -> None:
        self.assertEqual(classify_license("OFL"), "ofl")

    def test_apache_is_free(self) -> None:
        self.assertEqual(classify_license("Licensed under the Apache License, Version 2.0"), "free")

    def test_mit_is_free(self) -> None:
        self.assertEqual(classify_license("MIT License"), "free")

    def test_copyright_only(self) -> None:
        self.assertEqual(classify_license("", "Copyright 2020 Example Foundry"), "copyrighted")

    def test_nothing_known(self) -> None:
        self.assertEqual(classify_license("", ""), "unknown")


class ReadLicenseFieldsTests(unittest.TestCase):
    def test_reads_all_five_ids(self) -> None:
        font = FakeFont({
            0: "Copyright 2019 Google LLC",
            8: "Example Foundry Inc.",
            9: "Jane Doe",
            13: "Licensed under the SIL Open Font License, Version 1.1",
            14: "https://scripts.sil.org/OFL",
        })
        fields = read_license_fields(font)
        self.assertEqual(fields["copyright"], "Copyright 2019 Google LLC")
        self.assertEqual(fields["manufacturer"], "Example Foundry Inc.")
        self.assertEqual(fields["designer"], "Jane Doe")
        self.assertIn("SIL Open Font License", fields["license_text"])
        self.assertEqual(fields["license_url"], "https://scripts.sil.org/OFL")
        self.assertEqual(fields["license_badge"], "ofl")

    def test_missing_table_degrades_to_unknown(self) -> None:
        fields = read_license_fields(FakeFont({}))
        self.assertEqual(fields["copyright"], "")
        self.assertEqual(fields["license_badge"], "unknown")

    def test_broken_font_object_never_raises(self) -> None:
        class Broken:
            def __getitem__(self, key: str):
                raise RuntimeError("no name table")

        fields = read_license_fields(Broken())
        self.assertEqual(fields["license_badge"], "unknown")

    def test_whitespace_is_collapsed(self) -> None:
        font = FakeFont({0: "Copyright  2020\n  Example"})
        self.assertEqual(read_license_fields(font)["copyright"], "Copyright 2020 Example")


if __name__ == "__main__":
    unittest.main()
