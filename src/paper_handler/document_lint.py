"""Structural and style checks for Markdown/QMD documents."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from paper_handler import bib as bib_mod
from paper_handler import frontmatter
from paper_handler.document_citations import citations
from paper_handler.document_core import (
    REQUIRED_SECTIONS,
    _body_offset,
    _norm,
    body_of,
    parse_sections,
    strip_code,
    word_components,
    word_count,
)

PLACEHOLDERS = (
    "replace this stub",
    "lorem ipsum",
)

#: An unsubstituted template placeholder such as ``{{title}}``.  Quarto
#: shortcodes (``{{< include ... >}}``) also open with ``{{`` but are valid
#: document content, so match the closing braces and exclude ``{{<``.
_TEMPLATE_PLACEHOLDER_RE = re.compile(r"\{\{(?!<)[^{}\n]*\}\}")


# ── lint ───────────────────────────────────────────────────────────────────


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _issue(
    severity: str,
    code: str,
    message: str,
    *,
    section: str | None = None,
    line: int | None = None,
) -> dict[str, Any]:
    return {
        "severity": severity,
        "code": code,
        "message": message,
        **({"section": section} if section else {}),
        **({"line": line} if line else {}),
    }

def _syllables(word: str) -> int:
    word = word.lower()
    groups = re.findall(r"[aeiouy]+", word)
    count = len(groups)
    if word.endswith("e") and count > 1:
        count -= 1
    return max(1, count)


def readability(text: str) -> dict[str, Any]:
    """Flesch reading ease and grade, computed on prose only."""
    prose = strip_code(text[_body_offset(text) :])
    prose = re.sub(r"^#{1,6}.*$", " ", prose, flags=re.M)
    prose = re.sub(r"\$[^$]*\$", " ", prose)
    prose = re.sub(r"\[[^\]]*@[^\]]*\]", " ", prose)
    prose = re.sub(r"[*_>#|]", " ", prose)
    prose = re.sub(r"\s+", " ", prose).strip()

    words = re.findall(r"[A-Za-z][A-Za-z'-]*", prose)
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", prose) if s.strip()]
    if not words or not sentences:
        return {"words": 0, "sentences": 0, "avg_sentence": 0.0, "flesch": None}
    syllables = sum(_syllables(word) for word in words)
    avg_sentence = len(words) / len(sentences)
    flesch = 206.835 - 1.015 * avg_sentence - 84.6 * (syllables / len(words))
    grade = 0.39 * avg_sentence + 11.8 * (syllables / len(words)) - 15.59
    return {
        "words": len(words),
        "sentences": len(sentences),
        "avg_sentence": round(avg_sentence, 1),
        "flesch": round(flesch, 1),
        "grade": round(grade, 1),
    }


def lint(
    text: str,
    bib_paths: Path | list[Path] | tuple[Path, ...] | None = None,
) -> dict[str, Any]:
    """Structural and style diagnostics, cheapest useful checks only.

    *bib_paths* may be one path or several; a paper can keep its own
    ``references.bib`` beside a generated ``research/references.bib``.
    """
    issues: list[dict[str, Any]] = []
    sections = parse_sections(text)
    meta = frontmatter.parse(text) if _body_offset(text) else {}
    body_start = _body_offset(text)

    if bib_paths is None:
        paths: list[Path] = []
    elif isinstance(bib_paths, (str, Path)):
        paths = [Path(bib_paths)]
    else:
        paths = [Path(path) for path in bib_paths]
    paths = [path for path in paths if path.is_file()]

    # Placeholders are almost always a half-written paper.
    for number, line in enumerate(text.splitlines(), start=1):
        lowered = line.casefold()
        if (
            any(token in lowered for token in PLACEHOLDERS)
            or _TEMPLATE_PLACEHOLDER_RE.search(line)
            or re.search(r"\b(TODO|TBD|FIXME)\b", line)
        ):
            issues.append(
                _issue(
                    "warning",
                    "placeholder",
                    "placeholder text left in the document",
                    line=number,
                )
            )

    # Heading hierarchy and duplicates.
    previous_level = 0
    seen: dict[str, int] = {}
    for section in sections:
        if previous_level and section.level > previous_level + 1:
            issues.append(
                _issue(
                    "warning",
                    "heading-jump",
                    f"heading level jumps from {previous_level} to {section.level}",
                    section=section.heading,
                    line=_line_of(text, section.start),
                )
            )
        previous_level = section.level
        key = _norm(section.heading)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            issues.append(
                _issue(
                    "warning",
                    "duplicate-heading",
                    "heading appears more than once",
                    section=section.heading,
                    line=_line_of(text, section.start),
                )
            )

    headings = {_norm(s.heading) for s in sections}
    for required in REQUIRED_SECTIONS:
        if required not in headings:
            issues.append(
                _issue("warning", "missing-section", f"no {required.title()} section")
            )

    # Empty and over-long sections.
    for section in sections:
        body = body_of(text, section)
        words = word_count(body)
        if not body.strip() and section.heading.casefold() not in ("references", "appendix"):
            issues.append(
                _issue("info", "empty-section", "section has no body", section=section.heading)
            )
        for paragraph in re.split(r"\n\s*\n", body):
            if word_count(paragraph) > 180:
                issues.append(
                    _issue(
                        "warning",
                        "long-paragraph",
                        "paragraph is over 180 words; split it",
                        section=section.heading,
                    )
                )
                break

    # Long sentences, capped so a bad draft does not flood the context.
    prose = strip_code(text[body_start:])
    prose = re.sub(r"^#{1,6}.*$", " ", prose, flags=re.M)
    long_sentences = 0
    for sentence in re.split(r"(?<=[.!?])\s+", prose):
        if len(sentence.split()) > 40:
            long_sentences += 1
            if long_sentences <= 5:
                issues.append(
                    _issue(
                        "info",
                        "long-sentence",
                        "sentence is over 40 words; split it",
                        line=None,
                    )
                )

    # Academic numbering: Quarto's Typst default is alphabetic (1.1.a), which
    # looks wrong in a numbered report and disagrees with prose cross-references.
    numbering_enabled = meta.get("number-sections", meta.get("number_sections"))
    if numbering_enabled is True or str(numbering_enabled).casefold() == "true":
        numbering = meta.get("section-numbering", meta.get("section_numbering"))
        if numbering is None or str(numbering).strip() == "1.1.a":
            issues.append(
                _issue(
                    "warning",
                    "section-numbering",
                    'number-sections is true with the alphabetic default; set '
                    'section-numbering: "1.1.1" for academic numbering',
                )
            )

    # Abstract length.
    abstract = meta.get("abstract")
    if isinstance(abstract, str):
        words = word_count(abstract)
        if words < 80:
            issues.append(
                _issue(
                    "warning",
                    "abstract-short",
                    f"abstract is only {words} words (aim for 120-250)",
                )
            )
        elif words > 300:
            issues.append(
                _issue("warning", "abstract-long", f"abstract is {words} words (aim for 120-250)")
            )

    # Images without alt text.
    for number, line in enumerate(text.splitlines(), start=1):
        if re.search(r"!\[\s*\]\(", line):
            issues.append(
                _issue("warning", "image-alt", "image has no alt text", line=number)
            )

    # Citations versus the bibliography (possibly several files).
    referenced = citations(text)
    if paths:
        defined: set[str] = set()
        for path in paths:
            try:
                defined.update(bib_mod.keys(path))
            except bib_mod.BibError as exc:
                issues.append(
                    _issue("error", "bibliography-unreadable", str(exc))
                )
        unresolved = [key for key in referenced if key not in defined]
        for key in unresolved:
            issues.append(
                _issue(
                    "error",
                    "undefined-citation",
                    f"citation {key!r} is not in the bibliography",
                )
            )
        unused = sorted(defined - set(referenced))
        if unused:
            issues.append(
                _issue(
                    "info",
                    "unused-citation",
                    f"{len(unused)} bibliography entries are never cited",
                )
            )
    elif referenced:
        issues.append(
            _issue(
                "info",
                "no-bibliography",
                "citations are used but no bibliography file is present",
            )
        )

    report = readability(text)
    if report["avg_sentence"] and report["avg_sentence"] > 30:
        issues.append(
            _issue(
                "info",
                "readability",
                f"average sentence is {report['avg_sentence']} words; aim under 25",
            )
        )

    words = word_components(text)
    word_limit: dict[str, Any] | None = None
    raw_limit = meta.get("word-limit", meta.get("word_limit"))
    if isinstance(raw_limit, str):
        try:
            raw_limit = float(raw_limit.strip())
        except ValueError:
            raw_limit = None
    if (
        isinstance(raw_limit, (int, float))
        and not isinstance(raw_limit, bool)
        and raw_limit > 0
    ):
        raw_tolerance = meta.get(
            "word-limit-tolerance", meta.get("word_limit_tolerance", 0.0)
        )
        try:
            tolerance = float(raw_tolerance)
        except (TypeError, ValueError):
            tolerance = 0.0
        tolerance = max(0.0, tolerance)
        body_words = words["body"]
        low = round(raw_limit * (1 - tolerance))
        high = round(raw_limit * (1 + tolerance))
        if body_words > high:
            status = "over"
            issues.append(
                _issue(
                    "error",
                    "word-limit-exceeded",
                    f"body is {body_words} words; limit is {raw_limit:g} "
                    f"± {tolerance * 100:g}% (max {high})",
                )
            )
        elif body_words < low:
            status = "under"
            issues.append(
                _issue(
                    "warning",
                    "word-limit-under",
                    f"body is {body_words} words; limit is {raw_limit:g} "
                    f"± {tolerance * 100:g}% (min {low})",
                )
            )
        else:
            status = "ok"
        word_limit = {
            "limit": int(raw_limit) if float(raw_limit).is_integer() else raw_limit,
            "tolerance": tolerance,
            "min": low,
            "max": high,
            "words": body_words,
            "status": status,
        }

    errors = sum(1 for issue in issues if issue["severity"] == "error")
    warnings = sum(1 for issue in issues if issue["severity"] == "warning")
    return {
        "ok": errors == 0,
        "errors": errors,
        "warnings": warnings,
        "issues": issues,
        "readability": report,
        "words": words["body"],
        "words_body": words["body"],
        "words_references": words["references"],
        "words_appendix": words["appendix"],
        "abstract_words": words["abstract"],
        "word_limit": word_limit,
    }
