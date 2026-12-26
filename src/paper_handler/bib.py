"""BibTeX helpers: starting a ``references.bib`` and sanity-checking one.

Deliberately not a BibTeX parser — validate only what breaks renders silently
or confusingly (unbalanced braces, duplicate keys, empty keys) rather than
trying to model the format.
"""

from __future__ import annotations

import re
from pathlib import Path

#: `@type{key,` — the only shape we need to recognise to find keys.
_ENTRY = re.compile(r"^\s*@\w+\s*\{\s*([^,\s{}]*)\s*,", re.MULTILINE)
_FIELD = re.compile(
    r"(\w+)\s*=\s*(?:\{([^{}]*)\}|\"([^\"]*)\"|([^,\n]+))", re.S
)

STARTER = """\
% references.bib — started by `paper-handler bib init`.
% Add entries in BibTeX form; cite them in a .qmd with [@key].

@article{doe2024,
  author  = {Doe, Jane and Roe, Richard},
  title   = {An Example of Reproducible Academic Writing},
  journal = {Journal of Placeholder Results},
  year    = {2024},
  volume  = {12},
  pages   = {1--18},
  doi     = {10.0000/example},
}
"""


class BibError(RuntimeError):
    """The bibliography could not be read or created."""


def init(path: Path, *, overwrite: bool = False) -> Path:
    """Create a starter ``references.bib`` at *path*."""
    path = Path(path)
    if path.exists() and not overwrite:
        raise BibError(f"{path} already exists (pass --force to overwrite)")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(STARTER, encoding="utf-8")
    return path


def _read(path: Path) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise BibError(f"{path}: not readable as text ({exc})") from exc


def keys(path: Path) -> list[str]:
    """Every citation key in *path*, in order of appearance."""
    return _ENTRY.findall(_read(path))


def entries(text: str) -> dict[str, dict[str, str]]:
    """Parse entry fields from BibTeX *text* for display purposes."""
    found: dict[str, dict[str, str]] = {}
    for match in _ENTRY.finditer(text):
        key = match.group(1)
        if not key:
            continue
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
        for field in _FIELD.finditer(body):
            name = field.group(1).lower()
            value = next((group for group in field.groups()[1:] if group is not None), "")
            fields[name] = " ".join(value.split())
        found[key] = fields
    return found


def format_entry(fields: dict[str, str]) -> str:
    """Render parsed BibTeX fields as one plain-Markdown reference line."""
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


def check(path: Path) -> list[str]:
    """Return a list of problems; an empty list means the file looks usable."""
    path = Path(path)
    if not path.is_file():
        return [f"{path}: no such file"]

    try:
        text = _read(path)
    except BibError as exc:
        return [str(exc)]

    problems: list[str] = []
    if not text.strip():
        return [f"{path}: file is empty"]

    # Brace balance is checked outside comments and strings; a naive count is
    # enough here because BibTeX itself is brace-counting too.
    stripped = "\n".join(
        line.split("%", 1)[0] for line in text.splitlines()
    )
    opens, closes = stripped.count("{"), stripped.count("}")
    if opens != closes:
        problems.append(f"{path}: unbalanced braces ({opens} '{{' vs {closes} '}}')")

    found = _ENTRY.findall(text)
    if not found:
        problems.append(f"{path}: no @type{{key, ...}} entries found")

    seen: dict[str, int] = {}
    for key in found:
        if not key:
            problems.append(f"{path}: an entry has an empty citation key")
            continue
        seen[key] = seen.get(key, 0) + 1
    for key, count in sorted(seen.items()):
        if count > 1:
            problems.append(f"{path}: duplicate citation key {key!r} ({count} times)")

    return problems
