"""Export a paper to Markdown or check whether an export is current."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from paper_handler import export as export_mod
from paper_handler.mcp.context import (
    ToolError,
    bool_arg,
    paper_or_single,
    rel,
    session,
    str_arg,
)
from paper_handler.mcp.registry import schema, tool


@tool(
    "paper_export",
    "Export a paper to a plain Markdown copy (banner + content hash) or check "
    "whether an existing export is current.",
    schema(
        {
            "name": {"type": "string"},
            "format": {"type": "string", "enum": ["md"], "default": "md"},
            "out": {"type": "string", "description": "output path (or config export_md)"},
            "check": {"type": "boolean", "default": False},
        }
    ),
)
def paper_export(args: dict[str, Any]) -> dict[str, Any]:
    current = session()
    fmt = str_arg(args, "format", default="md") or "md"
    if fmt != "md":
        raise ToolError("only format=md is supported")
    item = paper_or_single(str_arg(args, "name") or None, current)
    raw_out = str_arg(args, "out")
    if raw_out:
        target = Path(raw_out).expanduser()
        if not target.is_absolute():
            target = (current.root / target).resolve()
    else:
        target = export_mod.export_target(current.config, item)
    if target is None:
        raise ToolError("out is required (or set export_md in paper-handler.toml)")
    root = (
        current.config.source.parent
        if current.config.source is not None
        else current.root
    )
    source = export_mod.source_label(item, root)
    if bool_arg(args, "check"):
        state = export_mod.export_state(item, target, source=source)
        return {
            "ok": state == "current",
            "paper": item.name,
            "path": rel(target, current),
            "state": state,
        }
    written = export_mod.write_export(item, target, source=source)
    return {
        "ok": True,
        "paper": item.name,
        "format": "md",
        "path": rel(target, current),
        "sha256": written["sha256"],
        "bytes": written["bytes"],
    }


__all__ = ["paper_export"]
