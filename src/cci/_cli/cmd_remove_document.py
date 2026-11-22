"""
CLI command to remove a document from the Pinecone assistant.
"""
from __future__ import annotations

import argparse
import logging

from .. import pinecone_accessor
from .cli_cmd import CliCmd

_logger = logging.getLogger(__name__)


class CommandRemoveDocument(CliCmd):
    """
    Remove a document from the Pinecone assistant, given its id.
    """
    title: str = "remove-document"

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """
        Add command specific arguments to the parser.
        """
        parser.add_argument(
            "document_id",
            type=str,
            help="Id of the document to remove, as shown by the list-documents command "
                 "(e.g. 521584-en)",
        )

    def run(self, args: argparse.Namespace) -> None:
        pinecone_accessor.remove_file(args.document_id)
        _logger.info("Removed document %s", args.document_id)
