"""The `whats_new` tool inside Hermes, in a temporary HERMES_HOME.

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

try:
    from approval import gate
    from hermes_cli.plugins import discover_plugins
    from tools.registry import registry
    from tools.toolsets import _get_platform_tools
except ImportError as error:
    raise unittest.SkipTest(f"Hermes is not importable: {error}")

REPOSITORY = Path(__file__).resolve().parents[1]
CONFIG = {
    "plugins": {"enabled": ["jarvis-whatsnew"]},
    "approvals": {"mode": "manual"},
    "platform_toolsets": {"cli": ["clarify", "memory", "todo", "web", "file", "cronjob"]},
    "known_plugin_toolsets": {"cli": ["a2a", "mobile_device"]},
    "hud": {"file_workspace_root": str(Path(HOME.name) / "workspace"), "reminder_only": True},
}


def setUpModule():
    home = Path(HOME.name)
    (home / "plugins").mkdir()
    (home / "workspace").mkdir()
    (home / "config.yaml").write_text(json.dumps(CONFIG))
    (home / "plugins" / "jarvis-whatsnew").symlink_to(REPOSITORY / "plugins" / "jarvis-whatsnew")
    discover_plugins(force=True)


class WhatsNewPluginTest(unittest.TestCase):
    def test_loads_is_offered_and_answers_without_approval(self):
        self.assertIn("whats_new", _get_platform_tools(CONFIG, "cli"))
        with mock.patch.object(gate, "request_one_time_tool_approval", side_effect=AssertionError("asked")):
            result = json.loads(registry.dispatch("whats_new", {}))
        self.assertTrue(result["success"], result)
        self.assertEqual(result["next_project_task"], "no project yet")
        self.assertIn("not there", result["note"])
        self.assertTrue((Path(HOME.name) / "whatsnew" / "state.json").is_file())


if __name__ == "__main__":
    unittest.main()
