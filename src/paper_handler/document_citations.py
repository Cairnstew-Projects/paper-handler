"""Citation extraction and bibliography resolution for QMD documents."""

from __future__ import annotations

import re
from pathlib import Path

from paper_handler import frontmatter
from paper_handler.document_core import strip_code

#: Pandoc-style citation: ``[@key]``, ``@key``, ``[-@key]``.  The lookbehind
#: keeps e-mail addresses (``a@b``) from being read as citations.
CITATION_RE = re.compile(r"(?<![\w@])@([A-Za-z][\w:./+-]*)")


def citations(text: str) -> list[str]:
    """Citation keys referenced by *text*, in first-appearance order."""
    seen: dict[str, None] = {}
    for match in CITATION_RE.finditer(strip_code(text)):
        seen.setdefault(match.group(1).rstrip(".,;:"), None)
    return list(seen)


def bibliography_paths(entry: Path) -> list[Path]:
    """Bibliography files for *entry*, as Quarto will resolve them.

    An explicit front-matter ``bibliography`` (string or list) wins and each
    relative path is resolved against the paper directory, matching how
    ``quarto render`` runs.  Without that metadata, keep the historical
    fallback to the conventional files when they exist.
    """
    entry = Path(entry)
    try:
        meta = frontmatter.read(entry)
    except (frontmatter.FrontMatterError, OSError):
        meta = {}
    raw = meta.get("bibliography")
    declared: list[str] = []
    if isinstance(raw, str):
        declared = [raw]
    elif isinstance(raw, list):
        declared = [item for item in raw if isinstance(item, str)]
    if declared:
        paths: list[Path] = []
        for item in declared:
            candidate = Path(item).expanduser()
            if not candidate.is_absolute():
                candidate = entry.parent / candidate
            if candidate not in paths:
                paths.append(candidate)
        return paths

    fallback = (
        entry.parent / "references.bib",
        entry.parent / "research" / "references.bib",
    )
    return [path for path in fallback if path.is_file()]
