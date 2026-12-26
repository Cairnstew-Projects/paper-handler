"""Markdown/QMD document structure: outlines, section edits, and style checks.

The MCP server exposes these functions directly, so every result is a plain
``dict`` with short field names and no printing.  That keeps an agent's context
small: it can ask for an outline, fetch one section, replace that section, and
get a receipt — without ever round-tripping the whole paper.

Headings inside fenced code blocks are ignored, and character offsets in
:class:`Section` are absolute offsets into the original text, so edits never
need to re-parse the document.
"""

from __future__ import annotations

from paper_handler.document_citations import (
    CITATION_RE,
    bibliography_paths,
    citations,
)
from paper_handler.document_core import (
    CODE_BLOCK_RE,
    FENCE_RE,
    HEADING_RE,
    REQUIRED_SECTIONS,
    DocumentError,
    Section,
    SectionNotFoundError,
    append_section,
    body_of,
    edit_file,
    find_section,
    insert_section,
    outline,
    parse_sections,
    replace_section,
    set_abstract,
    strip_code,
    word_components,
    word_count,
)
from paper_handler.document_lint import PLACEHOLDERS, lint, readability

__all__ = [
    "CITATION_RE",
    "CODE_BLOCK_RE",
    "FENCE_RE",
    "HEADING_RE",
    "PLACEHOLDERS",
    "REQUIRED_SECTIONS",
    "DocumentError",
    "Section",
    "SectionNotFoundError",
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
