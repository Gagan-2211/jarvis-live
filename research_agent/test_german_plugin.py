"""The `german` tool inside Hermes, in a temporary HERMES_HOME. Model, speaker and microphone are fakes.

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

from test_german_tutor import TEXT, FakeModel

REPOSITORY = Path(__file__).resolve().parents[1]
CONFIG = {
    "plugins": {"enabled": ["jarvis-german"]},
    "approvals": {"mode": "manual"},
    "platform_toolsets": {"cli": ["clarify", "memory", "todo", "web", "file", "cronjob"]},
    "known_plugin_toolsets": {"cli": ["a2a", "mobile_device"]},
}


def setUpModule():
    home = Path(HOME.name)
    (home / "plugins").mkdir()
    (home / "config.yaml").write_text(json.dumps(CONFIG))
    (home / "plugins" / "jarvis-german").symlink_to(REPOSITORY / "plugins" / "jarvis-german")
    discover_plugins(force=True)


class GermanPluginTest(unittest.TestCase):
    def call(self, **args):
        return json.loads(registry.dispatch("german", args))

    def test_loads_and_is_offered_to_hud_sessions(self):
        self.assertIsNotNone(registry.get_entry("german"))
        self.assertIn("german", _get_platform_tools(CONFIG, "cli"))

    def test_writes_its_database_without_an_approval_prompt(self):
        plugin = registry.get_entry("german").handler.__globals__
        model = FakeModel()
        with mock.patch.object(gate, "request_one_time_tool_approval",
                               side_effect=AssertionError("asked for approval")), \
                mock.patch.dict(plugin, {"_ask_model": model, "_say": lambda text: None,
                                         "_listen": lambda seconds: b"",
                                         "_transcribe": lambda raw: "Ich habe gestern gearbeitet."}):
            self.assertTrue(self.call(action="placement")["success"])
            self.assertTrue(self.call(action="writing_task")["success"])
            result = self.call(action="writing_submit", text=TEXT)
            self.assertTrue(result["success"], result)
            self.assertTrue(self.call(action="speak", seconds=5)["success"])
            progress = self.call(action="progress")
        self.assertEqual(progress["days_practised"], 1)
        database = Path(HOME.name) / "german" / "german.db"
        self.assertEqual(oct(database.stat().st_mode & 0o777), "0o600")
        self.assertEqual(sorted(p.name for p in database.parent.iterdir()), ["german.db"])

    def test_bad_input_is_a_tool_error_not_a_crash(self):
        result = self.call(action="lesson_answer", answers=["x"])
        self.assertFalse(result["success"])
        self.assertIn("German tutor:", result["error"])


if __name__ == "__main__":
    unittest.main()
