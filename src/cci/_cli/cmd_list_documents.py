"""
CLI command to list the documents available on the Pinecone assistant.
"""
from __future__ import annotations

import argparse
import logging

from .. import pinecone_accessor
from .cli_cmd import CliCmd

_logger = logging.getLogger(__name__)


class CommandListDocuments(CliCmd):
    """
    List all the documents available on the Pinecone assistant.
    """
    title: str = "list-documents"

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """
        Add command specific arguments to the parser.
        No arguments.
        """
        pass

    def run(self, args: argparse.Namespace) -> None:
        documents = pinecone_accessor.list_files()
        _logger.info("Found %d document(s) in assistant %s", len(documents), pinecone_accessor._ASSISTANT_NAME)

        for document in documents:
            print(f"{document.id}\t{document.status}\t{document.name}   ")
