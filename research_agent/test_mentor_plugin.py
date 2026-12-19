"""The `project` tool inside Hermes, in a temporary HERMES_HOME. The model is a fake.

Needs Hermes on PYTHONPATH and its test interpreter; skips otherwise. Run it in its own process.
"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HOME = tempfile.TemporaryDirectory()
os.environ["HERMES_HOME"] = HOME.name  # before any Hermes import
for name in ("HERMES_INTERACTIVE", "HERMES_GATEWAY_SESSION", "HERMES_EXEC_ASK", "HERMES_YOLO_MODE"):
    os.environ.pop(name, None)

try:
    from approval import gate
    from hermes_cli.plugins import discover_plugins
    from tools.registry import registry
    from tools.toolsets import _get_platform_tools
except ImportError as error:
    raise unittest.SkipTest(f"Hermes is not importable: {error}")

from test_project_mentor import FakeModel

REPOSITORY = Path(__file__).resolve().parents[1]
WORKSPACE = Path(HOME.name) / "workspace"
CONFIG = {
    "plugins": {"enabled": ["jarvis-mentor"]},
    "approvals": {"mode": "manual"},
    "platform_toolsets": {"cli": ["clarify", "memory", "todo", "web", "file", "cronjob"]},
    "known_plugin_toolsets": {"cli": ["a2a", "mobile_device"]},
    "hud": {"file_workspace_root": str(WORKSPACE), "reminder_only": True},
}


def setUpModule():
    home = Path(HOME.name)
    (home / "plugins").mkdir()
    WORKSPACE.mkdir()
    (home / "config.yaml").write_text(json.dumps(CONFIG))
    (home / "plugins" / "jarvis-mentor").symlink_to(REPOSITORY / "plugins" / "jarvis-mentor")
    discover_plugins(force=True)


class MentorPluginTest(unittest.TestCase):
    def call(self, **args):
        return json.loads(registry.dispatch("project", args))

    def test_loads_and_is_offered_to_hud_sessions(self):
        self.assertIsNotNone(registry.get_entry("project"))
        self.assertIn("project_mentor", _get_platform_tools(CONFIG, "cli"))  # "project" is a core Desktop toolset

    def test_writes_its_notes_without_an_approval_prompt(self):
        plugin = registry.get_entry("project").handler.__globals__
        with mock.patch.object(gate, "request_one_time_tool_approval",
                               side_effect=AssertionError("asked for approval")), \
                mock.patch.dict(plugin, {"_ask_model": FakeModel("Next: add the camera.")}):
            self.assertTrue(self.call(action="start", name="nav", template="warehouse-nav")["success"])
            self.assertTrue(self.call(action="log", name="nav", entry="Launched the world", milestone=1)["success"])
            result = self.call(action="next", name="nav")
            self.assertEqual(result["next"], "Next: add the camera.")
        folder = WORKSPACE / "projects" / "nav"
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["LOG.md", "PROJECT.md"])
        self.assertIn("- [x] M1:", (folder / "PROJECT.md").read_text())

    def test_bad_input_is_a_tool_error(self):
        result = self.call(action="next", name="../x")
        self.assertFalse(result["success"])
        self.assertIn("Project mentor:", result["error"])


if __name__ == "__main__":
    unittest.main()
