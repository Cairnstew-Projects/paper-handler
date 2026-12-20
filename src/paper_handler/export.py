"""Export a paper to a plain Markdown copy and detect staleness.

The exported file starts with a generated banner naming the source and
recording a SHA-256 of the payload.  :func:`export_state` recomputes the
expected file from the canonical ``.qmd`` so an edited paper reports
``stale`` until re-exported.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from paper_handler import documents, frontmatter
from paper_handler.config import Config
from paper_handler.project import Paper

BANNER = "<!-- GENERATED from {source} by paper-handler export. Do not edit by hand. -->"
HASH_LINE = "<!-- content-sha256: {digest} -->"
_RAW_BLOCK = re.compile(
    r"^[ \t]{0,3}```\{=\w+\}[^\n]*\n.*?^[ \t]{0,3}```[ \t]*$", re.M | re.S
)
_SLUG = re.compile(r"[^a-z0-9]+")
_BIB_ENTRY = re.compile(r"@\w+\s*\{\s*([^,\s{}]+)\s*,", re.M)
_BIB_FIELD = re.compile(
    r"(\w+)\s*=\s*(?:\{([^{}]*)\}|\"([^\"]*)\"|([^,\n]+))", re.S
)


def source_label(paper: Paper, corpus_root: Path | None = None) -> str:
    """Stable display path for the canonical source in the banner."""
    if corpus_root is not None:
        try:
            return str(paper.entry.resolve().relative_to(Path(corpus_root).resolve()))
        except ValueError:
            pass
    return f"{paper.name}/{paper.entry.name}"


def export_target(config: Config, paper: Paper) -> Path | None:
    """Configured export target for *paper*, with ``{name}`` substitution."""
    if config.export_md is None:
        return None
    raw = str(config.export_md).replace("{name}", paper.name).replace("{paper}", paper.name)
    return Path(raw).expanduser()


def _author_text(meta: dict[str, Any]) -> str:
    author = meta.get("author")
    if isinstance(author, str):
        return author
    if isinstance(author, dict):
        name = author.get("name")
        return str(name) if name else ""
    if isinstance(author, list):
        names = []
        for item in author:
            if isinstance(item, str):
                names.append(item)
            elif isinstance(item, dict) and item.get("name"):
                names.append(str(item["name"]))
        return ", ".join(names)
    return ""


def _slug(heading: str) -> str:
    return _SLUG.sub("-", heading.strip().lower()).strip("-")


def _toc(body: str) -> str:
    lines: list[str] = []
    for section in documents.parse_sections(body):
        indent = "  " * max(0, section.level - 1)
        lines.append(f"{indent}- [{section.heading}](#{_slug(section.heading)})")
    return "\n".join(lines)


def _bib_entries(text: str) -> dict[str, dict[str, str]]:
    entries: dict[str, dict[str, str]] = {}
    for match in _BIB_ENTRY.finditer(text):
        key = match.group(1)
        start = match.end()
        depth = 1
        pos = start
        while pos < len(text) and depth:
            if text[pos] == "{":
                depth += 1
            elif text[pos] == "}":
                depth -= 1
            pos += 1
        body = text[start : pos - 1]
        fields: dict[str, str] = {}
        for field in _BIB_FIELD.finditer(body):
            name = field.group(1).lower()
            value = next((g for g in field.groups()[1:] if g is not None), "")
            fields[name] = " ".join(value.split())
        entries[key] = fields
    return entries


def _format_entry(fields: dict[str, str]) -> str:
    authors = fields.get("author", "")
    people = []
    for person in authors.split(" and "):
        person = person.strip()
        if "," in person:
            last, first = [part.strip() for part in person.split(",", 1)]
            person = f"{first} {last}".strip()
        if person:
            people.append(person)
    author = ", ".join(people)
    year = fields.get("year", "")
    title = fields.get("title", "")
    venue = fields.get("journal") or fields.get("booktitle") or fields.get("publisher", "")
    volume = fields.get("volume", "")
    pages = fields.get("pages", "")
    detail = ", ".join(part for part in (venue, volume, pages) if part)
    lead = f"{author} ({year})" if author and year else author or year
    text = f"{lead}. *{title}*" if lead else f"*{title}*"
    if detail:
        text += f". {detail}"
    doi = fields.get("doi", "")
    url = fields.get("url", "")
    if doi:
        text += f". https://doi.org/{doi}"
    elif url:
        text += f". {url}"
    return text


def _references(paper: Paper, text: str, meta: dict[str, Any]) -> str:
    declared = meta.get("bibliography")
    if isinstance(declared, str):
        names = [declared]
    elif isinstance(declared, list):
        names = [item for item in declared if isinstance(item, str)]
    else:
        names = []
    if names:
        paths = [
            (Path(name).expanduser() if Path(name).is_absolute() else paper.dir / name)
            for name in names
        ]
    else:
        paths = [
            paper.dir / "references.bib",
            paper.dir / "research" / "references.bib",
        ]
    entries: dict[str, dict[str, str]] = {}
    for path in paths:
        if path.is_file():
            entries.update(_bib_entries(path.read_text(encoding="utf-8")))
    if not entries:
        return ""
    cited = documents.citations(text)
    keys = [key for key in cited if key in entries] or list(entries)
    return "\n".join(f"- {_format_entry(entries[key])}" for key in keys)


def build_payload(paper: Paper) -> str:
    """Plain Markdown body for *paper* (without the generated banner)."""
    text = paper.entry.read_text(encoding="utf-8")
    meta = frontmatter.parse(text)
    _, body = frontmatter.split(text)
    body = _RAW_BLOCK.sub("", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()

    parts: list[str] = []
    title = meta.get("title")
    if isinstance(title, str) and title.strip():
        parts.append(f"# {title.strip()}")
    author = _author_text(meta)
    if author:
        parts.append(f"**Author:** {author}")

    declaration = meta.get("declaration")
    if isinstance(declaration, str) and declaration.strip():
        parts.append(f"## Declaration\n\n{declaration.strip()}")
    abstract = meta.get("abstract")
    if isinstance(abstract, str) and abstract.strip():
        parts.append(f"## Abstract\n\n{abstract.strip()}")
    toc = _toc(body)
    if toc:
        parts.append(f"## Table of Contents\n\n{toc}")
    if body:
        parts.append(body)
    references = _references(paper, text, meta)
    if references:
        parts.append(f"## References\n\n{references}")
    return "\n\n".join(part.strip() for part in parts if part.strip()).rstrip() + "\n"


def render_markdown(paper: Paper, *, source: str | None = None) -> tuple[str, str]:
    """Return ``(file_contents, sha256)`` for *paper*."""
    payload = build_payload(paper)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    label = source or f"{paper.name}/{paper.entry.name}"
    banner = BANNER.format(source=label) + "\n" + HASH_LINE.format(digest=digest) + "\n\n"
    return banner + payload, digest


def export_state(
    paper: Paper, target: Path, *, source: str | None = None
) -> str:
    """``current``, ``stale`` or ``missing`` for the exported Markdown file."""
    target = Path(target)
    if not target.is_file():
        return "missing"
    try:
        expected, _ = render_markdown(paper, source=source)
        actual = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, frontmatter.FrontMatterError):
        return "stale"
    return "current" if actual == expected else "stale"


def write_export(
    paper: Paper, target: Path, *, source: str | None = None
) -> dict[str, Any]:
    content, digest = render_markdown(paper, source=source)
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return {"path": str(target), "sha256": digest, "bytes": len(content.encode("utf-8"))}
