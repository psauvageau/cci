"""
Utilities for handling document files and generating Pinecone file ids.
"""
import re
from pathlib import Path
from typing import Generator, NamedTuple, Iterable
from ._metadata import MetadataSchema
import logging


_INVALID_ID_CHARS: re.Pattern[str] = re.compile(r"[^A-Za-z0-9_-]+")

_MAX_ID_LEN: int = 128

_logger = logging.getLogger(__name__)


def get_document_files(path:Path) -> Generator[Path, None, None]:
    """
    Yield all markdown files in the given path.
    """
    for p in path.glob("*.md"):
        if p.is_file():
            yield p

def get_sorted_document_files(paths: Iterable[Path]) -> Generator[Path, None, None]:
    """
    Yield the documents files sorted by decision date in descending order.
    """
    class DocumentFile(NamedTuple):
        path: Path
        decision_date: str 

    document_files: list[DocumentFile] = []

    _logger.info("Sorting: Gathering document files" )
    for path in paths:
        metadata = MetadataSchema.load_and_fix(path)
        if not metadata:
            _logger.warning("No metadata found for %s", path)
            continue        
        document_files.append(  DocumentFile(path=path, 
                                             decision_date=metadata.decision_date))

    _logger.info("Sorting document files from path: %s", path)

    
    for doc in sorted(document_files, key=lambda x: x.decision_date, reverse=True):
        yield doc.path


def get_file_id(file_path: Path) -> str:
    """
    Build a Pinecone file id from a file name, e.g. 521584.en.md -> 521584-en.

    File ids must be 1-128 characters: letters, digits, hyphens and underscores.
    """
    file_id = _INVALID_ID_CHARS.sub("-", file_path.stem).strip("-")[:_MAX_ID_LEN]
    if not file_id:
        raise ValueError(f"Cannot derive a Pinecone file id from {file_path.name!r}")
    return file_id

    