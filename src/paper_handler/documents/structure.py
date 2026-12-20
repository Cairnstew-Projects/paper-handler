"""Parsing, outlines and prose word accounting for QMD documents.

Headings inside fenced code blocks are ignored, and character offsets in
:class:`Section` are absolute offsets into the original text, so edits never
need to re-parse the document.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from paper_handler import frontmatter

HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")

#: Fenced code open/close marker.
FENCE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")

#: A fenced code block, including its fences.
CODE_BLOCK_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,}).*?^[ \t]{0,3}\1[ \t]*$", re.M | re.S)

PLACEHOLDERS = (
    "{{",
    "replace this stub",
    "lorem ipsum",
)

REQUIRED_SECTIONS = ("introduction", "conclusion")


class DocumentError(ValueError):
    """A document could not be parsed or edited."""


@dataclass(frozen=True)
class Section:
    """One heading plus the body that belongs to it."""

    heading: str
    level: int
    #: Offset of the ``#`` that starts the heading.
    start: int
    #: Offset just past the heading line (i.e. the start of the body).
    heading_end: int
    #: Offset of the next heading at the same or a higher level, or EOF.
    end: int


# ── parsing ────────────────────────────────────────────────────────────────


def _body_offset(text: str) -> int:
    """Length of the front matter block, or 0 when there is none."""
    try:
        block, _ = frontmatter.split(text)
    except frontmatter.FrontMatterError as exc:
        raise DocumentError(str(exc)) from exc
    return len(block)


def parse_sections(text: str) -> list[Section]:
    """Every ATX heading outside front matter and fenced code, in document order."""
    offset = _body_offset(text)
    lines = text[offset:].splitlines(keepends=True)

    headings: list[tuple[int, int, str, int]] = []  # start, heading_end, title, level
    fence: str | None = None
    cursor = offset
    for line in lines:
        fence_match = FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if fence is None:
                fence = marker[0] * len(marker)
            elif marker[0] == fence[0] and len(marker) >= len(fence):
                fence = None
            cursor += len(line)
            continue
        if fence is None:
            match = HEADING_RE.match(line.rstrip("\r\n"))
            if match:
                hashes, title = match.group(1), match.group(2).strip()
                headings.append((cursor, cursor + len(line), title, len(hashes)))
        cursor += len(line)

    sections: list[Section] = []
    for index, (start, heading_end, title, level) in enumerate(headings):
        end = len(text)
        for later_start, _, _, later_level in headings[index + 1 :]:
            if later_level <= level:
                end = later_start
                break
        sections.append(Section(title, level, start, heading_end, end))
    return sections


def _norm(value: str) -> str:
    return " ".join(value.split()).casefold()


def find_section(
    sections: list[Section], heading: str, level: int | None = None
) -> Section:
    """Find *heading* case-insensitively, rejecting ambiguity."""
    matches = [s for s in sections if _norm(s.heading) == _norm(heading)]
    if level is not None:
        matches = [s for s in matches if s.level == level]
    if not matches:
        raise DocumentError(f"no section headed {heading!r}")
    if len(matches) > 1:
        levels = ", ".join(str(s.level) for s in matches)
        raise DocumentError(
            f"section {heading!r} is ambiguous (levels {levels}); pass `level`"
        )
    return matches[0]


def word_count(text: str) -> int:
    """Rough prose word count: Unicode word runs, code included."""
    return len(re.findall(r"\b[\w'-]+\b", strip_code(text)))


#: Headings whose body is not part of the assessable word count.
_REFERENCES_HEADING = re.compile(r"^(references|bibliography|works cited)$", re.I)
_APPENDIX_HEADING = re.compile(r"^(appendix|appendices)\b", re.I)


def _prose_words(text: str) -> int:
    """Words excluding heading lines, for assessable-word totals."""
    return word_count(re.sub(r"^#{1,6}.*$", " ", text, flags=re.M))


def word_components(text: str) -> dict[str, int | None]:
    """Body, references and appendix word counts, kept separate.

    A word limit applies to the assessable body, not to the reference list or
    an appendix.  The legacy single ``words`` number counted everything after
    the front matter, which read as over-limit on a paper that was not.
    """
    body_start = _body_offset(text)
    sections = parse_sections(text)
    references_at = next(
        (s.start for s in sections if _REFERENCES_HEADING.match(s.heading)), None
    )
    appendix_at = next(
        (s.start for s in sections if _APPENDIX_HEADING.match(s.heading)), None
    )
    body_end = min(
        pos for pos in (references_at, appendix_at, len(text)) if pos is not None
    )
    references = 0
    if references_at is not None:
        end = appendix_at if appendix_at is not None and appendix_at > references_at else len(text)
        references = _prose_words(text[references_at:end])
    appendix = _prose_words(text[appendix_at:]) if appendix_at is not None else 0
    meta = frontmatter.parse(text) if body_start else {}
    abstract = meta.get("abstract")
    return {
        "body": _prose_words(text[body_start:body_end]),
        "references": references,
        "appendix": appendix,
        "abstract": word_count(abstract) if isinstance(abstract, str) else None,
    }


def strip_code(text: str) -> str:
    """Remove fenced code blocks, inline code and image/link tags."""
    text = CODE_BLOCK_RE.sub(" ", text)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return text


def body_of(text: str, section: Section) -> str:
    """The section body without its heading line."""
    return text[section.heading_end : section.end]


def outline(text: str) -> dict[str, Any]:
    """A compact, machine-readable outline of *text*."""
    sections = parse_sections(text)
    meta = frontmatter.parse(text) if _body_offset(text) else {}
    items = [
        {
            "heading": section.heading,
            "level": section.level,
            "words": word_count(body_of(text, section)),
        }
        for section in sections
    ]
    headings = {_norm(item["heading"]) for item in items}
    words = word_components(text)
    return {
        "title": meta.get("title"),
        "status": meta.get("status", "draft"),
        "abstract_words": words["abstract"],
        "words": words["body"],
        "words_body": words["body"],
        "words_references": words["references"],
        "words_appendix": words["appendix"],
        "sections": items,
        "missing": [name for name in REQUIRED_SECTIONS if name not in headings],
    }
