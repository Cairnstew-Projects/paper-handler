"""BibTeX helpers: starting a ``references.bib`` and sanity-checking one.

Deliberately not a BibTeX parser — validate only what breaks renders silently
or confusingly (unbalanced braces, duplicate keys, empty keys) rather than
trying to model the format.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

#: `@type{key,` — the only shape we need to recognise to find keys.
_ENTRY = re.compile(r"(?:^|\})\s*@\w+\s*\{\s*([^,\s{}]*)\s*,", re.MULTILINE)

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


def entries(text: str) -> list[tuple[str, str]]:
    """Return ``(key, body)`` pairs for each entry in *text*."""
    text = text.removeprefix("\ufeff")
    found: list[tuple[str, str]] = []
    for match in _ENTRY.finditer(text):
        start = match.end()
        depth = 1
        pos = start
        while pos < len(text) and depth:
            char = text[pos]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            pos += 1
        found.append((match.group(1), text[start : pos - 1]))
    return found


def keys(path: Path) -> list[str]:
    """Every citation key in *path*, in order of appearance."""
    text = Path(path).read_text(encoding="utf-8")
    return [key for key, _ in entries(text)]


def check(
    path: Path,
    *,
    known: dict[str, Path] | None = None,
    display: Callable[[Path], str] = str,
) -> list[str]:
    """Return a list of problems; an empty list means the file looks usable.

    Pass a shared ``known`` mapping to also flag citation keys that another
    bibliography in the same paper already defines.  *display* renders paths
    in diagnostics (defaults to ``str``).
    """
    path = Path(path)
    label = display(path)
    if not path.is_file():
        return [f"{label}: no such file"]

    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"{label}: not readable as text ({exc})"]

    problems: list[str] = []
    if not text.strip():
        return [f"{label}: file is empty"]

    # Brace balance is checked outside comments and strings; a naive count is
    # enough here because BibTeX itself is brace-counting too.
    stripped = "\n".join(
        line.split("%", 1)[0] for line in text.splitlines()
    )
    opens, closes = stripped.count("{"), stripped.count("}")
    if opens != closes:
        problems.append(f"{label}: unbalanced braces ({opens} '{{' vs {closes} '}}')")

    found = [key for key, _ in entries(text)]
    if not found:
        problems.append(f"{label}: no @type{{key, ...}} entries found")

    seen: dict[str, int] = {}
    for key in found:
        if not key:
            problems.append(f"{label}: an entry has an empty citation key")
            continue
        seen[key] = seen.get(key, 0) + 1
    for key, count in sorted(seen.items()):
        if count > 1:
            problems.append(f"{label}: duplicate citation key {key!r} ({count} times)")

    if known is not None:
        for key in sorted(seen):
            previous = known.get(key)
            if previous is None:
                known[key] = path
            elif previous != path:
                problems.append(
                    f"{label}: duplicate citation key {key!r} (also in {display(previous)})"
                )

    return problems
