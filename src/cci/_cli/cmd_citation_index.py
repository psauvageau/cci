"""
CLI command to build the citation index shipped in the Claude plugin.
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from ..citation_index import build_citation_index
from .cli_cmd import CliCmd

_logger = logging.getLogger(__name__)


class CommandCitationIndex(CliCmd):
    """
    Build the plugin's citation index from the local decision documents.
    """
    title: str = "citation-index"

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """
        Add command specific arguments to the parser.
        """
        parser.add_argument(
            "--input",
            type=Path,
            default=Path(".md"),
            help="Directory of the decision Markdown files (default: .md)",
        )
        parser.add_argument(
            "--output",
            type=Path,
            default=Path("claude-plugin/skills/citation-index/index"),
            help="Directory of the generated index (default: the plugin's citation-index skill)",
        )

    def run(self, args: argparse.Namespace) -> None:
        count = build_citation_index(args.input, args.output)
        print(f"Indexed {count} decisions in {args.output}")
