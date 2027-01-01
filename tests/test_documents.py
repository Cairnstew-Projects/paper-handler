"""Document structure, section editing, citation extraction and linting."""

from __future__ import annotations

from pathlib import Path

import pytest

from paper_handler import documents

TEXT = """\
---
title: "A Paper"
status: draft
abstract: |
  This is a deliberately short abstract so the linter flags it.
---

## Introduction

First paragraph. It cites [@doe2024] and @roe2021.

```markdown
## Not a heading
```

## Method

We do the thing.

### Details

Nested detail.

## Results

| A | B |
|---|---|
| 1 | 2 |
"""

def test_sections_ignore_frontmatter_and_fences() -> None:
    sections = documents.parse_sections(TEXT)
    assert [s.heading for s in sections] == ["Introduction", "Method", "Details", "Results"]
    assert [s.level for s in sections] == [2, 2, 3, 2]


def test_section_body_offsets() -> None:
    sections = documents.parse_sections(TEXT)
    intro = sections[0]
    body = documents.body_of(TEXT, intro)
    assert body.startswith("\nFirst paragraph")
    assert "## Method" not in body
    # A parent section owns its nested subsections.
    method = documents.body_of(TEXT, sections[1])
    assert method.startswith("\nWe do the thing.")
    assert "### Details" in method
    assert "## Results" not in method
    assert documents.body_of(TEXT, sections[2]).strip() == "Nested detail."


def test_outline_reports_words_and_missing_sections() -> None:
    pack = documents.outline(TEXT)
    assert pack["title"] == "A Paper"
    assert pack["status"] == "draft"
    assert pack["sections"][0]["heading"] == "Introduction"
    assert pack["sections"][0]["words"] > 0
    assert "conclusion" in pack["missing"]


def test_find_section_is_case_insensitive_and_rejects_ambiguity() -> None:
    sections = documents.parse_sections(TEXT)
    assert documents.find_section(sections, "method").level == 2

    duplicated = "## Notes\na\n\n### Notes\nb\n"
    with pytest.raises(documents.DocumentError, match="ambiguous"):
        documents.find_section(documents.parse_sections(duplicated), "Notes")
    assert (
        documents.find_section(documents.parse_sections(duplicated), "Notes", 3).level == 3
    )


def test_replace_section_preserves_everything_else() -> None:
    updated = documents.replace_section(TEXT, "Method", "New method text.")
    assert "New method text." in updated
    assert "We do the thing." not in updated
    assert "title: \"A Paper\"" in updated
    assert "First paragraph." in updated
    assert "## Results" in updated


def test_append_section_keeps_existing_body() -> None:
    updated = documents.append_section(TEXT, "Method", "One more detail.")
    assert "We do the thing." in updated
    assert "One more detail." in updated
    # `Details` is nested inside Method, so appending goes after it and before
    # the next same-level heading.
    assert (
        updated.index("### Details")
        < updated.index("One more detail.")
        < updated.index("## Results")
    )


def test_insert_section_after_anchor_and_at_end() -> None:
    middle = documents.insert_section(
        TEXT, "Related Work", "Prior work.", after="Introduction"
    )
    assert (
        middle.index("## Introduction")
        < middle.index("## Related Work")
        < middle.index("## Method")
    )

    after = documents.insert_section(TEXT, "Discussion", "Discuss.", after="Results")
    assert after.index("## Results") < after.index("## Discussion")

    at_end = documents.insert_section(TEXT, "Conclusion", "Done.")
    assert at_end.rstrip().endswith("Done.")


def test_insert_section_rejects_invalid_level() -> None:
    for level in (0, 7):
        with pytest.raises(documents.DocumentError, match="level"):
            documents.insert_section(TEXT, "Bad", "body", level=level)


def test_edit_file_insert_rejects_invalid_level(tmp_path: Path) -> None:
    path = tmp_path / "index.qmd"
    path.write_text(TEXT, encoding="utf-8")
    for level in (0, 7):
        with pytest.raises(documents.DocumentError, match="level"):
            documents.edit_file(path, "Bad", "body", mode="insert", level=level)


def test_insert_duplicate_heading_errors() -> None:
    with pytest.raises(documents.DocumentError, match="already exists"):
        documents.insert_section(TEXT, "Method", "duplicate")


def test_edit_file_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "paper.qmd"
    path.write_text(TEXT, encoding="utf-8")

    receipt = documents.edit_file(path, "Method", "Replacement body.", mode="replace")
    assert receipt["mode"] == "replace"
    assert receipt["heading"] == "Method"
    assert receipt["words_added"] == 2
    assert path.read_text(encoding="utf-8").count("Replacement body.") == 1

    with pytest.raises(documents.DocumentError, match="mode"):
        documents.edit_file(path, "Method", "x", mode="rename")


def test_set_abstract(tmp_path: Path) -> None:
    path = tmp_path / "paper.qmd"
    path.write_text(TEXT, encoding="utf-8")
    receipt = documents.set_abstract(path, "A new abstract with several words.")
    assert receipt["abstract_words"] == 6
    assert "A new abstract" in path.read_text(encoding="utf-8")


def test_citations_ignore_code_and_email() -> None:
    text = "Cite [@a2024; @b2025], @c2024. Mail a@example.com. `@code` and [@d2024]."
    assert documents.citations(text) == ["a2024", "b2025", "c2024", "d2024"]


def test_citations_ignore_quarto_cross_references() -> None:
    text = (
        "See @sec-method, @fig-plot, @tbl-results, @eq-loss, "
        "@tip-example, @Fig-plot and @FIG-plot; cite [@a2024] and @b2025."
    )
    assert documents.citations(text) == ["a2024", "b2025"]


def test_lint_does_not_flag_cross_references_as_undefined_citations(
    tmp_path: Path,
) -> None:
    bib = tmp_path / "references.bib"
    bib.write_text(
        "@article{doe2024,\n  author = {Doe, Jane},\n  title = {T},\n  year = {2024},\n}\n",
        encoding="utf-8",
    )
    text = """\
---
title: T
---

# Introduction

See @sec-method, @fig-plot, @tip-example, @Fig-plot and @FIG-plot, and cite @doe2024.

# Method

Method body.

# Conclusion

Done.
"""
    report = documents.lint(text, bib)
    assert not [
        issue for issue in report["issues"] if issue["code"] == "undefined-citation"
    ]
    assert report["ok"] is True


def test_readability_is_stable_on_prose() -> None:
    report = documents.readability(
        "# H\n\nThis is a short sentence. This is another short sentence."
    )
    assert report["words"] == 10
    assert report["sentences"] == 2
    assert report["flesch"] > 0


def test_lint_flags_placeholders_missing_sections_and_undefined_citations(
    tmp_path: Path,
) -> None:
    bib = tmp_path / "references.bib"
    bib.write_text(
        "@article{doe2024,\n  author = {Doe, Jane},\n  title = {T},\n  year = {2024},\n}\n",
        encoding="utf-8",
    )
    text = """\
---
title: Untitled
abstract: "Too short."
---

# Introduction

TODO: write this. Cite @missing2020.

#### Results

![](plot.png)
"""
    report = documents.lint(text, bib)
    codes = {issue["code"] for issue in report["issues"]}
    assert "placeholder" in codes
    assert "undefined-citation" in codes
    assert "missing-section" in codes
    assert "heading-jump" in codes
    assert "image-alt" in codes
    assert "abstract-short" in codes
    assert report["errors"] >= 1
    assert report["ok"] is False


def test_lint_distinguishes_placeholders_from_quarto_shortcodes() -> None:
    text = (
        "---\ntitle: T\n---\n\n# Introduction\n\n"
        "{{< include research/prisma.md >}}\n\n# Conclusion\n\nDone.\n"
    )
    codes = {issue["code"] for issue in documents.lint(text)["issues"]}
    assert "placeholder" not in codes

    leftover = text.replace("Done.", "{{title}}")
    codes = {issue["code"] for issue in documents.lint(leftover)["issues"]}
    assert "placeholder" in codes


def test_lint_clean_document(tmp_path: Path) -> None:
    bib = tmp_path / "references.bib"
    bib.write_text(
        "@article{doe2024,\n  author = {Doe, Jane},\n  title = {T},\n  year = {2024},\n}\n",
        encoding="utf-8",
    )
    abstract = " ".join(["This paper studies a narrow question and reports one result."] * 12)
    text = f"""\
---
title: Clean
abstract: "{abstract}"
---

# Introduction

This is a claim with evidence [@doe2024].

# Method

We describe the method.

# Results

The result is reported.

# Conclusion

The claim holds within the stated limits.
"""
    report = documents.lint(text, bib)
    assert report["ok"] is True
    assert not [issue for issue in report["issues"] if issue["severity"] == "error"]


def test_unused_bibliography_is_only_info(tmp_path: Path) -> None:
    bib = tmp_path / "references.bib"
    bib.write_text(
        "@article{unused,\n  author = {A},\n  title = {T},\n  year = {2024},\n}\n",
        encoding="utf-8",
    )
    report = documents.lint("# Introduction\n\nNo citations.\n\n# Conclusion\n\nDone.\n", bib)
    assert any(issue["code"] == "unused-citation" for issue in report["issues"])
    assert report["ok"] is True


def test_insert_section_can_go_before_the_first_section() -> None:
    text = "---\ntitle: T\n---\n\n## Introduction\n\nBody.\n"
    updated = documents.insert_section(
        text, "Declaration", "Original work.", level=2, before="Introduction"
    )
    assert updated.index("## Declaration") < updated.index("## Introduction")
    assert updated.index("title: T") < updated.index("## Declaration")


def test_insert_section_accepts_an_empty_anchor_for_the_start() -> None:
    text = "---\ntitle: T\n---\n\n## Introduction\n\nBody.\n"
    updated = documents.insert_section(
        text, "Declaration", "Original work.", level=2, after=""
    )
    assert updated.index("## Declaration") < updated.index("## Introduction")


def test_replace_section_can_create_a_missing_heading(tmp_path: Path) -> None:
    path = tmp_path / "index.qmd"
    path.write_text("---\ntitle: T\n---\n\n## Introduction\n\nBody.\n", encoding="utf-8")
    receipt = documents.edit_file(
        path, "Method", "We measure.", create=True, before="Introduction"
    )
    assert receipt["mode"] == "insert"
    text = path.read_text(encoding="utf-8")
    assert text.index("## Method") < text.index("## Introduction")


def test_bibliography_paths_follow_front_matter(tmp_path: Path) -> None:
    entry = tmp_path / "index.qmd"
    entry.write_text(
        "---\ntitle: T\nbibliography: [refs/own.bib, references.bib]\n---\n\nBody.\n",
        encoding="utf-8",
    )
    assert documents.bibliography_paths(entry) == [
        tmp_path / "refs" / "own.bib",
        tmp_path / "references.bib",
    ]


def test_bibliography_paths_fall_back_to_conventional_files(tmp_path: Path) -> None:
    entry = tmp_path / "index.qmd"
    entry.write_text("---\ntitle: T\n---\n\nBody.\n", encoding="utf-8")
    assert documents.bibliography_paths(entry) == []

    (tmp_path / "references.bib").write_text("", encoding="utf-8")
    (tmp_path / "research").mkdir()
    (tmp_path / "research" / "references.bib").write_text("", encoding="utf-8")
    assert documents.bibliography_paths(entry) == [
        tmp_path / "references.bib",
        tmp_path / "research" / "references.bib",
    ]


def test_bibliography_paths_fall_back_on_invalid_yaml(tmp_path: Path) -> None:
    entry = tmp_path / "index.qmd"
    entry.write_text("---\ntitle: [unclosed\n---\n\nBody.\n", encoding="utf-8")
    (tmp_path / "references.bib").write_text("", encoding="utf-8")
    assert documents.bibliography_paths(entry) == [tmp_path / "references.bib"]


def test_bibliography_paths_fall_back_on_non_utf8_entry(tmp_path: Path) -> None:
    entry = tmp_path / "index.qmd"
    entry.write_bytes(b"---\ntitle: \xff\n---\n\nBody.\n")
    (tmp_path / "references.bib").write_text("", encoding="utf-8")
    assert documents.bibliography_paths(entry) == [tmp_path / "references.bib"]


def test_word_components_exclude_references_and_appendices() -> None:
    text = (
        "---\ntitle: T\nabstract: Four words in here.\n---\n\n"
        "## Introduction\n\nOne two three four five.\n\n"
        "## References\n\nOne two three four.\n\n"
        "## Appendix\n\nOne two.\n"
    )
    words = documents.word_components(text)
    assert words["body"] == 5
    assert words["references"] == 4
    assert words["appendix"] == 2
    assert words["abstract"] == 4

    pack = documents.outline(text)
    assert pack["words"] == 5
    assert pack["words_references"] == 4
    assert pack["words_appendix"] == 2


def test_lint_warns_on_alphabetic_numbering_and_accepts_1_1_1() -> None:
    from paper_handler import documents

    base = "---\ntitle: T\nnumber-sections: true\n---\n\n## Introduction\n\nText.\n"
    report = documents.lint(base)
    assert any(issue["code"] == "section-numbering" for issue in report["issues"])

    fixed = base.replace(
        "number-sections: true\n", 'number-sections: true\nsection-numbering: "1.1.1"\n'
    )
    assert not any(
        issue["code"] == "section-numbering" for issue in documents.lint(fixed)["issues"]
    )


def test_lint_enforces_word_limit_band() -> None:
    from paper_handler import documents

    def paper(body_words: int) -> str:
        body = " ".join(["word"] * body_words)
        return (
            "---\ntitle: T\nword-limit: 2000\nword-limit-tolerance: 0.1\n---\n\n"
            f"## Introduction\n\n{body}\n\n## Conclusion\n\nDone.\n"
        )

    ok = documents.lint(paper(1900))
    assert ok["word_limit"]["status"] == "ok"
    assert not any(i["code"].startswith("word-limit") for i in ok["issues"])

    over = documents.lint(paper(2300))
    assert over["ok"] is False
    assert over["word_limit"]["status"] == "over"
    assert any(i["code"] == "word-limit-exceeded" for i in over["issues"])

    under = documents.lint(paper(1600))
    assert under["word_limit"]["status"] == "under"
    assert any(i["code"] == "word-limit-under" for i in under["issues"])
