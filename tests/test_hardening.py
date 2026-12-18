"""Regression tests for boundary validation and malformed external inputs."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from paper_handler import documents, frontmatter
from paper_handler import research as research_mod
from paper_handler.mcp import server
from paper_handler.project import discover
from paper_handler.render import RenderError, render_paper

FIXTURE = Path(__file__).parent / "fixtures" / "research-handoff"


def test_malformed_front_matter_is_a_domain_error() -> None:
    with pytest.raises(frontmatter.FrontMatterError, match="invalid front matter YAML"):
        frontmatter.parse("---\ntitle: [unclosed\n---\n")


def test_handoff_rejects_manifest_paths_outside_bundle(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    shutil.copytree(FIXTURE, bundle)
    outside = tmp_path / "outside.json"
    outside.write_text('{"papers": []}\n', encoding="utf-8")
    manifest = json.loads((bundle / "handoff.json").read_text(encoding="utf-8"))
    manifest["files"]["papers"] = "../outside.json"
    (bundle / "handoff.json").write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(research_mod.ResearchError, match="outside the bundle"):
        research_mod.load_handoff(bundle)


def test_handoff_rejects_malformed_citation_map(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    shutil.copytree(FIXTURE, bundle)
    citation_map = json.loads((bundle / "citation-map.json").read_text(encoding="utf-8"))
    citation_map["by_id"] = ["not", "an", "object"]
    (bundle / "citation-map.json").write_text(json.dumps(citation_map), encoding="utf-8")

    with pytest.raises(research_mod.ResearchError, match="by_id"):
        research_mod.load_handoff(bundle)


def test_insert_section_validates_level() -> None:
    for level in (0, 7):
        with pytest.raises(documents.DocumentError, match="level"):
            documents.insert_section("# Introduction\n\nBody.\n", "Method", "Body.", level=level)


def test_render_rejects_unknown_engine(make_paper, corpus: Path, no_tools: Path) -> None:
    make_paper("alpha")
    paper = discover(corpus / "papers")[0]
    with pytest.raises(RenderError, match="unknown engine"):
        render_paper(paper, engine="bogus")


def test_prompt_arguments_must_be_an_object() -> None:
    response = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "prompts/get",
            "params": {"name": "write_paper", "arguments": ["alpha"]},
        }
    )
    assert response["error"]["code"] == -32602


def test_mcp_meta_get_maps_malformed_front_matter_to_tool_error(make_paper, corpus: Path) -> None:
    directory = make_paper("alpha")
    (directory / "index.qmd").write_text("---\ntitle: [unclosed\n---\n", encoding="utf-8")
    response = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "paper_meta_get",
                "arguments": {"name": "alpha"},
            },
        }
    )
    result = response["result"]
    assert result["isError"] is True
    assert "invalid front matter YAML" in result["content"][0]["text"]


def test_mcp_rejects_non_positive_limits(make_paper, corpus: Path) -> None:
    make_paper("alpha")
    response = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "paper_lint",
                "arguments": {"name": "alpha", "max_issues": -1},
            },
        }
    )
    result = response["result"]
    assert result["isError"] is True
    assert "positive integer" in result["content"][0]["text"]
