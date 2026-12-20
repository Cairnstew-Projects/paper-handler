"""Section editing and abstract updates that preserve the rest of a document."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from paper_handler import frontmatter
from paper_handler.documents.structure import (
    DocumentError,
    Section,
    _body_offset,
    _norm,
    body_of,
    find_section,
    outline,
    parse_sections,
    word_components,
    word_count,
)


def _replace_body(text: str, section: Section, body: str) -> str:
    prefix = text[: section.heading_end]
    suffix = text[section.end :]
    cleaned = body.strip("\n")
    block = f"\n{cleaned}\n" if cleaned else "\n"
    if suffix:
        block += "\n"
    else:
        block = block.rstrip("\n") + "\n"
    return prefix + block + suffix


def replace_section(text: str, heading: str, body: str, level: int | None = None) -> str:
    """Replace the body of an existing section, preserving its heading."""
    section = find_section(parse_sections(text), heading, level)
    return _replace_body(text, section, body)


def append_section(text: str, heading: str, body: str, level: int | None = None) -> str:
    """Append *body* to an existing section."""
    section = find_section(parse_sections(text), heading, level)
    existing = body_of(text, section).strip("\n")
    merged = f"{existing}\n\n{body.strip()}" if existing else body.strip()
    return _replace_body(text, section, merged)


def insert_section(
    text: str,
    heading: str,
    body: str,
    *,
    level: int = 2,
    after: str | None = None,
    before: str | None = None,
) -> str:
    """Insert a new section, after/before an anchor, otherwise at the end.

    ``after=""`` or ``before=""`` inserts at the start of the body (after the
    front matter), which is how front matter such as a declaration is placed
    ahead of the first existing section.  Passing both anchors is an error.
    """
    if isinstance(level, bool) or not isinstance(level, int) or not 1 <= level <= 6:
        raise DocumentError(f"heading level must be an integer from 1 to 6, got {level!r}")
    if not heading.strip():
        raise DocumentError("heading must not be empty")
    if after is not None and before is not None:
        raise DocumentError("pass either after or before, not both")
    if any(_norm(s.heading) == _norm(heading) for s in parse_sections(text)):
        raise DocumentError(f"section {heading!r} already exists")

    block = f"{'#' * level} {heading}\n\n{body.strip()}\n"
    if after is not None:
        position = _body_offset(text) if after == "" else find_section(
            parse_sections(text), after
        ).end
    elif before is not None:
        position = _body_offset(text) if before == "" else find_section(
            parse_sections(text), before
        ).start
    else:
        position = len(text)

    prefix = text[:position]
    suffix = text[position:]
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    if prefix and not prefix.endswith("\n\n"):
        prefix += "\n"
    return prefix + block + ("\n" + suffix if suffix else "")


def edit_file(
    path: Path,
    heading: str,
    content: str,
    *,
    mode: str = "replace",
    level: int | None = None,
    after: str | None = None,
    before: str | None = None,
    create: bool = False,
) -> dict[str, Any]:
    """Apply one section edit to *path* and return a compact receipt.

    ``create=True`` lets ``mode="replace"`` create the section when it does not
    exist, instead of failing with an error indistinguishable from a typo.
    """
    if mode not in ("replace", "append", "insert"):
        raise DocumentError("mode must be replace, append or insert")
    text = Path(path).read_text(encoding="utf-8")
    actual_mode = mode
    if mode == "replace":
        try:
            updated = replace_section(text, heading, content, level)
        except DocumentError:
            if not create:
                raise
            updated = insert_section(
                text,
                heading,
                content,
                level=2 if level is None else level,
                after=after,
                before=before,
            )
            actual_mode = "insert"
    elif mode == "append":
        updated = append_section(text, heading, content, level)
    else:
        updated = insert_section(
            text,
            heading,
            content,
            level=2 if level is None else level,
            after=after,
            before=before,
        )
    Path(path).write_text(updated, encoding="utf-8")
    words = word_components(updated)
    return {
        "mode": actual_mode,
        "heading": heading,
        "words_added": word_count(content),
        "words": words["body"],
        "words_body": words["body"],
        "words_references": words["references"],
        "words_appendix": words["appendix"],
        "abstract_words": words["abstract"],
        "sections": outline(updated)["sections"],
    }


def set_abstract(path: Path, abstract: str) -> dict[str, Any]:
    """Set the front-matter ``abstract`` and return a compact receipt."""
    path = Path(path)
    meta = frontmatter.read(path)
    meta["abstract"] = abstract.strip()
    frontmatter.write(path, meta)
    return {"abstract_words": word_count(abstract)}
