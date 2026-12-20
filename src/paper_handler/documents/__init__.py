"""Markdown/QMD document structure: outlines, section edits, and style checks.

The MCP server exposes these functions directly, so every result is a plain
``dict`` with short field names and no printing.  Public names stay re-exported
here so callers keep the single ``paper_handler.documents`` interface.
"""

from __future__ import annotations

from paper_handler.documents.citations import (
    CITATION_RE,
    bibliography_paths,
    citations,
)
from paper_handler.documents.edit import (
    append_section,
    edit_file,
    insert_section,
    replace_section,
    set_abstract,
)
from paper_handler.documents.lint import lint, readability
from paper_handler.documents.structure import (
    CODE_BLOCK_RE,
    FENCE_RE,
    HEADING_RE,
    PLACEHOLDERS,
    REQUIRED_SECTIONS,
    DocumentError,
    Section,
    body_of,
    find_section,
    outline,
    parse_sections,
    strip_code,
    word_components,
    word_count,
)

__all__ = [
    "CITATION_RE",
    "CODE_BLOCK_RE",
    "FENCE_RE",
    "HEADING_RE",
    "PLACEHOLDERS",
    "REQUIRED_SECTIONS",
    "DocumentError",
    "Section",
    "append_section",
    "bibliography_paths",
    "body_of",
    "citations",
    "edit_file",
    "find_section",
    "insert_section",
    "lint",
    "outline",
    "parse_sections",
    "readability",
    "replace_section",
    "set_abstract",
    "strip_code",
    "word_components",
    "word_count",
]
