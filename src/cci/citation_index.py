"""
Build the citation index shipped in the Claude plugin.

The RAG finds decisions by meaning and is unreliable for exact identifiers such as
"2020 TCC 69". This index maps citations, docket numbers and case names to their decision.
It is split into small tab-separated files so that an agent can read only the one it needs:

- ``citations/<year>/<hundreds>.tsv``, e.g. 2020 TCC 169 is in ``citations/2020/001.tsv``
- ``dockets/<year>/<hundreds>.tsv``, e.g. 2012-4373(IT)G is in ``dockets/2012/043.tsv``
- ``names/<first two letters>.tsv``, e.g. Burley v. The Queen is in ``names/BU.tsv``
- ``files/<last two digits of the item>.tsv``, e.g. 482894.en.md is in ``files/94.tsv``
"""
from __future__ import annotations

import logging
import re
import shutil
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Final, Iterable

import yaml

from ._metadata import MetadataSchema

_logger = logging.getLogger(__name__)

COLUMNS: Final[tuple[str, ...]] = (
    "key",
    "citation",
    "case_name",
    "decision_date",
    "language",
    "dockets",
    "judges",
    "subjects",
    "file_name",
)

_SUBDIRECTORIES: Final[tuple[str, ...]] = ("citations", "dockets", "names", "files")
_DOCUMENT_PATTERNS: Final[tuple[str, ...]] = ("*.en.md", "*.fr.md")
_CITATION: Final[re.Pattern[str]] = re.compile(r"^(\d{4}) (?:TCC|CCI) (\d+)$")

# Docket numbers are irregular: 2012-4373(IT)G, 98-707-IT-I, 2014 3359(EI), 2015‑393(IT)I.
_DOCKET: Final[re.Pattern[str]] = re.compile(r"(?<!\d)(\d{4}|\d{2})[^\dA-Za-z]{1,3}(\d{1,6})(?!\d)")
_FIRST_CENTURY_YEAR: Final[int] = 50


def citation_key(citation: str) -> tuple[str, int] | None:
    """
    Return the normalized key and number of a neutral citation, or None if malformed.
    """
    match = _CITATION.match(citation.strip())
    if match is None:
        return None
    number = int(match[2])
    return f"{match[1]} TCC {number}", number


def docket_keys(docket: str) -> list[tuple[str, int]]:
    """
    Return the normalized keys (``YYYY-N``) and numbers found in a raw docket string.
    """
    keys: list[tuple[str, int]] = []
    for match in _DOCKET.finditer(docket):
        year = int(match[1])
        if len(match[1]) == 2:
            year += 1900 if year >= _FIRST_CENTURY_YEAR else 2000
        number = int(match[2])
        keys.append((f"{year}-{number}", number))
    return keys


def name_shard(case_name: str) -> str:
    """
    Return the name shard of a case: its first two letters or digits, without accents.
    """
    decomposed = unicodedata.normalize("NFKD", case_name)
    letters = "".join(c for c in decomposed if c.isascii() and c.isalnum())
    return letters[:2].upper() or "_"


def _clean(value: str) -> str:
    """
    Collapse whitespace so that untrusted text cannot break the tab-separated format.
    """
    return " ".join(value.split())


def _join(values: Iterable[str]) -> str:
    return "; ".join(_clean(value) for value in values)


def _row(key: str, metadata: MetadataSchema, file_name: str) -> tuple[str, ...]:
    return (
        key,
        _clean(metadata.neutral_citation or ""),
        _clean(metadata.case_name),
        _clean(metadata.decision_date),
        _clean(metadata.language),
        _join(metadata.docket_numbers),
        _join(metadata.judges),
        _join(metadata.subjects),
        file_name,
    )


def _read_metadata(path: Path) -> MetadataSchema | None:
    """
    Read the metadata of a document; downloaded data may be malformed.
    """
    try:
        metadata = MetadataSchema.load_and_fix(path)
    except (ValueError, yaml.YAMLError) as error:
        _logger.warning("Skipping %s: invalid metadata: %s", path, error)
        return None
    return metadata


def build_citation_index(input_dir: Path, output_dir: Path) -> int:
    """
    Rebuild the index in ``output_dir`` and return the number of decisions indexed.
    """
    if not input_dir.is_dir():
        raise NotADirectoryError(f"Input directory not found: {input_dir}")

    shards: defaultdict[Path, set[tuple[str, ...]]] = defaultdict(set)
    paths = sorted(path for pattern in _DOCUMENT_PATTERNS for path in input_dir.glob(pattern))
    count = 0

    for path in paths:
        metadata = _read_metadata(path)
        if metadata is None:
            continue
        count += 1

        shards[Path("names") / f"{name_shard(metadata.case_name)}.tsv"].add(
            _row(_clean(metadata.case_name), metadata, path.name)
        )

        shards[Path("files") / f"{metadata.item_id % 100:02d}.tsv"].add(
            _row(path.name, metadata, path.name)
        )

        if metadata.neutral_citation:
            parsed = citation_key(metadata.neutral_citation)
            if parsed is None:
                _logger.warning("Unrecognized citation in %s: %s", path, metadata.neutral_citation)
            else:
                key, number = parsed
                shard = Path("citations") / key[:4] / f"{number // 100:03d}.tsv"
                shards[shard].add(_row(key, metadata, path.name))

        for docket in metadata.docket_numbers:
            for key, number in docket_keys(docket):
                shard = Path("dockets") / key[:4] / f"{number // 100:03d}.tsv"
                shards[shard].add(_row(key, metadata, path.name))

    for subdirectory in _SUBDIRECTORIES:
        shutil.rmtree(output_dir / subdirectory, ignore_errors=True)

    for relative_path, rows in shards.items():
        target = output_dir / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as file:
            file.write("\t".join(COLUMNS) + "\n")
            for row in sorted(rows):
                file.write("\t".join(row) + "\n")

    _logger.info("Indexed %d decisions in %d files", count, len(shards))
    return count
