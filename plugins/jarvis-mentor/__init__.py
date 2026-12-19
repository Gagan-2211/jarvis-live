"""The `project` chat tool. Logic is in research_agent/project_mentor.py.

It writes only workspace/projects/<name>/PROJECT.md and LOG.md. Linked code folders are read-only.
"""

import json
import sys
from pathlib import Path

from hermes_constants import get_hermes_home

# Install this folder as a symlink: resolve() then finds the repository that holds the mentor.
sys.path.append(str(Path(__file__).resolve().parents[2] / "research_agent"))
import project_mentor as mentor  # noqa: E402

SCHEMA = {
    "name": "project",
    "description": (
        "The owner's robotics project mentor. Map plain requests to actions: 'start project <name>' -> start "
        "(template: ur5e-pick-place, mujoco-imitation or warehouse-nav, or a goal); 'link <name> to <folder>' -> "
        "link (read-only); 'what should I do next on <name>' -> next; 'log progress on <name>: ...' -> log (entry, "
        "optional milestone number to mark done); 'review my project <name>' -> review; 'quiz me on <name>' -> "
        "quiz, then quiz_answer with the questions and the owner's answers; 'resume lines for <name>' -> resume; "
        "'which project closes my gaps' -> gaps; 'project templates' -> templates. Log only what the owner says "
        "they did. Show results as returned."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": list(mentor.ACTIONS)},
            "name": {"type": "string", "description": "Project name, for example ur5e-pick-place."},
            "template": {"type": "string", "enum": list(mentor.TEMPLATES)},
            "goal": {"type": "string", "description": "Goal for a project without a template."},
            "folder": {"type": "string", "description": "Code folder to link (read-only)."},
            "entry": {"type": "string", "description": "What the owner did, in their words."},
            "milestone": {"type": "integer", "description": "Milestone number the owner finished."},
            "questions": {"type": "string", "description": "The quiz questions, for quiz_answer."},
            "answers": {"type": "string", "description": "The owner's answers, for quiz_answer."},
        },
        "required": ["action"],
        "additionalProperties": False,
    },
}


def _ask_model(system, text):
    from agent.auxiliary_client import call_llm, extract_content_or_reasoning

    response = call_llm(task="project_mentor", temperature=0.3, max_tokens=1800,
                        messages=[{"role": "system", "content": system}, {"role": "user", "content": text}])
    return extract_content_or_reasoning(response)


def _workspace():
    from hermes_cli.hud_policy import load_hud_policy

    root = load_hud_policy().file_workspace_root
    if not root:
        raise mentor.MentorError("No workspace folder is set.")
    return root


def handle(args, **_context):
    try:
        result = mentor.run(_workspace(), args, ask_model=_ask_model,
                            skills_csv=get_hermes_home() / "career" / "step4" / "out" / "missing_skills.csv")
        return json.dumps({"success": True, **result}, ensure_ascii=False)
    except (OSError, ValueError, KeyError) as error:
        return json.dumps({"success": False, "error": f"Project mentor: {error}"}, ensure_ascii=False)


def register(ctx) -> None:
    ctx.register_tool(name="project", toolset="project_mentor", schema=SCHEMA, handler=handle,
                      description="Owner's robotics project mentor")
