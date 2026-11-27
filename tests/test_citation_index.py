"""
Tests of the plugin's citation index.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cci.citation_index import (
    COLUMNS,
    build_citation_index,
    citation_key,
    docket_keys,
    name_shard,
)


def _document(
    item_id: int,
    case_name: str,
    citation: str | None,
    docket: str,
    language: str = "en",
) -> str:
    citation_line = f"neutral_citation: {citation}\n" if citation else ""
    return (
        "---\n"
        "format_version: 1\n"
        f"doc_id: tcc-cci-{item_id}-{language}\n"
        f"source_url: https://decision.tcc-cci.ca/tcc-cci/decisions/{language}/item/{item_id}/index.do\n"
        f"item_id: {item_id}\n"
        f"language: {language}\n"
        "court: Tax Court of Canada\n"
        "collection: Tax Court of Canada Judgments\n"
        f"case_name: \"{case_name}\"\n"
        f"{citation_line}"
        "decision_date: '2020-07-24'\n"
        "docket_numbers:\n"
        f"- {docket}\n"
        "judges:\n"
        "- A Judge\n"
        "subjects:\n"
        "- Income Tax Act\n"
        "retrieved_at: '2026-11-17T13:13:46Z'\n"
        "---\n\n# Body\n"
    )


class TestKeys(unittest.TestCase):
    def test_citation_key(self) -> None:
        self.assertEqual(citation_key("2020 TCC 69"), ("2020 TCC 69", 69))
        self.assertEqual(citation_key("2020 CCI 169"), ("2020 TCC 169", 169))
        self.assertIsNone(citation_key("not a citation"))

    def test_docket_keys_handle_irregular_formats(self) -> None:
        self.assertEqual(docket_keys("2012-4373(IT)G"), [("2012-4373", 4373)])
        self.assertEqual(docket_keys("98-707-IT-I"), [("1998-707", 707)])
        self.assertEqual(docket_keys("2014 3359(EI)"), [("2014-3359", 3359)])
        self.assertEqual(docket_keys("2015‑393(IT)I"), [("2015-393", 393)])
        self.assertEqual(docket_keys("et 2013-3076(IT)G"), [("2013-3076", 3076)])

    def test_name_shard(self) -> None:
        self.assertEqual(name_shard("Burley v. The Queen"), "BU")
        self.assertEqual(name_shard("Déneige-Toit Inc."), "DE")
        self.assertEqual(name_shard("9267-2245 Quebec Inc."), "92")
        self.assertEqual(name_shard("---"), "_")


class TestBuild(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.input_dir = Path(directory.name) / "input"
        self.output_dir = Path(directory.name) / "output"
        self.input_dir.mkdir()

    def _write(self, name: str, content: str) -> None:
        (self.input_dir / name).write_text(content, encoding="utf-8")

    def test_indexes_citation_docket_and_name(self) -> None:
        self._write("482894.en.md", _document(482894, "Burley v. The Queen", "2020 TCC 168", "2019-1007(IT)I"))

        self.assertEqual(build_citation_index(self.input_dir, self.output_dir), 1)

        lines = (self.output_dir / "citations/2020/001.tsv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0].split("\t"), list(COLUMNS))
        row = dict(zip(COLUMNS, lines[1].split("\t")))
        self.assertEqual(row["key"], "2020 TCC 168")
        self.assertEqual(row["dockets"], "2019-1007(IT)I")
        self.assertEqual(row["file_name"], "482894.en.md")
        self.assertIn("2019-1007\t", (self.output_dir / "dockets/2019/010.tsv").read_text(encoding="utf-8"))
        self.assertIn("Burley", (self.output_dir / "names/BU.tsv").read_text(encoding="utf-8"))
        self.assertIn("482894.en.md\t2020 TCC 168", (self.output_dir / "files/94.tsv").read_text(encoding="utf-8"))

    def test_decision_without_citation_is_found_by_docket(self) -> None:
        self._write("1.en.md", _document(1, "Old Case v. M.N.R.", None, "98-707-IT-I"))

        build_citation_index(self.input_dir, self.output_dir)

        self.assertFalse((self.output_dir / "citations").exists())
        self.assertIn("1998-707\t", (self.output_dir / "dockets/1998/007.tsv").read_text(encoding="utf-8"))

    def test_skips_invalid_documents_and_stray_files(self) -> None:
        self._write("1.en.md", "")
        self._write("2.en.md", "---\nitem_id: not valid\n---\n")
        self._write("3.md", _document(3, "Stray v. The Queen", "2020 TCC 3", "2019-3(IT)I"))

        self.assertEqual(build_citation_index(self.input_dir, self.output_dir), 0)

    def test_rebuild_removes_stale_files(self) -> None:
        stale = self.output_dir / "names" / "ZZ.tsv"
        stale.parent.mkdir(parents=True)
        stale.write_text("stale", encoding="utf-8")
        self._write("1.en.md", _document(1, "Burley v. The Queen", "2020 TCC 1", "2019-1(IT)I"))

        build_citation_index(self.input_dir, self.output_dir)

        self.assertFalse(stale.exists())

    def test_cell_cannot_break_the_format(self) -> None:
        self._write("1.en.md", _document(1, "Tab\\tName v. The Queen", "2020 TCC 1", "2019-1(IT)I"))

        build_citation_index(self.input_dir, self.output_dir)

        line = (self.output_dir / "citations/2020/000.tsv").read_text(encoding="utf-8").splitlines()[1]
        self.assertEqual(len(line.split("\t")), len(COLUMNS))

    def _first_row(self) -> dict[str, str]:
        lines = (self.output_dir / "files/01.tsv").read_text(encoding="utf-8").splitlines()
        return dict(zip(COLUMNS, lines[1].split("\t")))

    def test_records_french_version_and_translation(self) -> None:
        link = "https://decision.tcc-cci.ca/tcc-cci/decisions/fr/item/1/index.do"
        content = _document(1, "Burley v. The Queen", "2020 TCC 1", "2019-1(IT)I")
        content = content.replace("court:", f"other_languages:\n  fr: {link}\ncourt:", 1)
        content = content.replace("# Body", "# Body\n\n[OFFICIAL ENGLISH TRANSLATION]")
        self._write("1.en.md", content)

        build_citation_index(self.input_dir, self.output_dir)

        row = self._first_row()
        self.assertEqual(row["other_versions"], "fr")
        self.assertEqual(row["translated_from"], "fr")

    def test_ignores_unexpected_language_link(self) -> None:
        content = _document(1, "Burley v. The Queen", "2020 TCC 1", "2019-1(IT)I")
        content = content.replace("court:", "other_languages:\n  fr: https://example.com/x\ncourt:", 1)
        self._write("1.en.md", content)

        build_citation_index(self.input_dir, self.output_dir)

        self.assertEqual(self._first_row()["other_versions"], "")

    def test_inline_translation_note_is_not_a_translated_decision(self) -> None:
        content = _document(1, "Burley v. The Queen", "2020 TCC 1", "2019-1(IT)I")
        content = content.replace("# Body", "# Body\n\n[TRANSLATION] In practice, one looks for indicia.")
        self._write("1.en.md", content)

        build_citation_index(self.input_dir, self.output_dir)

        self.assertEqual(self._first_row()["translated_from"], "")

    def test_missing_input_raises(self) -> None:
        with self.assertRaises(NotADirectoryError):
            build_citation_index(self.input_dir / "missing", self.output_dir)
