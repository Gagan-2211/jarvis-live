"""The `whats_new` chat tool. Logic is in research_agent/whats_new.py; it writes only whatsnew/state.json."""

import json
import sqlite3
import sys
from pathlib import Path

from hermes_constants import get_hermes_home

# Install this folder as a symlink: resolve() then finds the repository that holds the code.
sys.path.append(str(Path(__file__).resolve().parents[2] / "research_agent"))
import whats_new  # noqa: E402

SCHEMA = {
    "name": "whats_new",
    "description": (
        "Answer 'what's new' (or 'anything new?', 'catch me up'): new job matches scoring 60-84 since the owner "
        "last asked, applications past their follow-up date, German words due for review, and the next task on "
        "the most recently active project. Only when the owner asks. Show the result plainly and briefly."
    ),
    "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
}


def handle(args, **_context):
    from hermes_cli.hud_policy import load_hud_policy

    try:
        workspace = load_hud_policy().file_workspace_root or str(Path.home() / "JARVIS_LIVE" / "workspace")
        return json.dumps({"success": True, **whats_new.whats_new(get_hermes_home(), workspace)}, ensure_ascii=False)
    except (OSError, sqlite3.Error, ValueError, KeyError) as error:
        return json.dumps({"success": False, "error": f"What's new: {error}"}, ensure_ascii=False)


def register(ctx) -> None:
    ctx.register_tool(name="whats_new", toolset="whats_new", schema=SCHEMA, handler=handle,
                      description="What's new, on request")
