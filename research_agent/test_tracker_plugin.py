"""The chat tool inside a real Hermes: plugin loading, the approval gate and the cron store.

Needs Hermes on PYTHONPATH and its test interpreter; skips otherwise. It works in a temporary
HERMES_HOME and never reads the live profile. See docs/development/TEST_RESULTS.md for the command.
"""

import csv
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from unittest import mock

HOME = tempfile.TemporaryDirectory()
os.environ["HERMES_HOME"] = HOME.name  # before any Hermes import
for name in ("HERMES_INTERACTIVE", "HERMES_GATEWAY_SESSION", "HERMES_EXEC_ASK", "HERMES_YOLO_MODE"):
    os.environ.pop(name, None)

try:
    from approval import gate
    from approval.context import reset_current_session_key, set_current_session_key
    from cron import jobs
    from hermes_cli.plugins import discover_plugins
    from tools.registry import registry
    from tools.toolsets import _get_platform_tools
except ImportError as error:
    raise unittest.SkipTest(f"Hermes is not importable: {error}")

import application_tracker as tracker
from test_application_tracker import make_db
from test_cv_match import CV

REPOSITORY = Path(__file__).resolve().parents[1]
# The keys that decide which toolsets the HUD's sessions get, shaped like the live profile's.
CONFIG = {
    "plugins": {"enabled": ["jarvis-tracker"]},
    "approvals": {"mode": "manual"},
    "platform_toolsets": {"cli": ["clarify", "memory", "todo", "web", "file", "cronjob"]},
    "known_plugin_toolsets": {"cli": ["a2a", "mobile_device"]},
}


def setUpModule():
    home = Path(HOME.name)
    for folder in ("workspace", "plugins", "career/step4"):
        (home / folder).mkdir(parents=True)
    config = {**CONFIG, "hud": {"file_workspace_root": str(home / "workspace"), "reminder_only": True}}
    (home / "config.yaml").write_text(json.dumps(config))
    (home / "plugins" / "jarvis-tracker").symlink_to(REPOSITORY / "plugins" / "jarvis-tracker")
    (home / "career" / "step4" / "cv_facts.json").write_text(json.dumps(CV))
    discover_plugins(force=True)


class PluginTest(unittest.TestCase):
    def setUp(self):
        home = Path(HOME.name)
        database = home / "career" / "career.db"
        database.unlink(missing_ok=True)
        make_db(home / "career").rename(database)
        with tempfile.TemporaryDirectory() as backups:
            tracker.migrate(database, backups, live=True)
        for job in jobs.list_jobs(include_disabled=True):
            jobs.remove_job(job["id"])
        self.database = database

    def call(self, **args):
        return json.loads(registry.dispatch("applications", args))

    def owner(self, *answers):
        """A connected HUD that answers each approval card with the next choice."""
        key, cards, replies = "tracker-test", [], list(answers)
        token = set_current_session_key(key)
        os.environ["HERMES_GATEWAY_SESSION"] = "1"

        def notify(card):
            cards.append(card)
            gate.resolve_gateway_approval(key, replies.pop(0), request_id=card["request_id"])

        gate.register_gateway_notify(key, notify)

        def disconnect():
            gate.unregister_gateway_notify(key)
            gate.clear_session(key)
            reset_current_session_key(token)
            os.environ.pop("HERMES_GATEWAY_SESSION", None)

        self.addCleanup(disconnect)
        return cards

    def status(self):
        with closing(sqlite3.connect(self.database)) as db:
            return db.execute("SELECT job_id, status FROM tracker_applications").fetchall()

    def test_loads_and_is_offered_to_hud_sessions(self):
        self.assertIsNotNone(registry.get_entry("applications"))
        config = json.loads((Path(HOME.name) / "config.yaml").read_text())
        self.assertIn("applications", _get_platform_tools(config, "cli"))

    def test_allow_once_sets_applied_and_makes_a_catch_up_inbox_reminder(self):
        cards = self.owner("once", "once")
        result = self.call(action="set", job_id=1, status="applied")
        self.assertTrue(result["success"], result)
        self.assertEqual(self.status(), [(1, "applied")])
        self.assertIn("not tracked -> applied", cards[0]["command"])
        self.assertEqual(len(cards[0]["command"].splitlines()), 1)
        self.assertFalse(cards[0]["allow_session"] or cards[0]["allow_permanent"])
        reminder, = jobs.list_jobs(include_disabled=True)
        self.assertEqual((reminder["deliver"], reminder["catch_up"], reminder["prompt"] or None), ("inbox", True, None))
        self.assertIn("If it is still applied, check on it.", reminder["reminder_text"])
        # The laptop was off on the day: the reminder is still due three days later.
        later = jobs._hermes_now() + timedelta(days=10)
        with mock.patch.object(jobs, "_hermes_now", return_value=later):
            self.assertEqual([job["id"] for job in jobs.get_due_jobs()], [reminder["id"]])
        self.assertTrue(self.call(action="set", job_id=1, status="interview")["success"])
        self.assertEqual(jobs.list_jobs(include_disabled=True), [])

    def test_every_other_answer_writes_nothing(self):
        for answer in ("deny", "session", "always"):
            with self.subTest(answer=answer):
                self.owner(answer)
                result = self.call(action="set", job_id=1, status="applied")
                self.assertFalse(result["success"], result)
                self.assertEqual((self.status(), jobs.list_jobs(include_disabled=True)), ([], []))

    def test_nobody_to_ask_writes_nothing(self):
        result = self.call(action="set", job_id=1, status="applied")
        self.assertIn("no interactive approver", result["error"])
        self.assertEqual(self.status(), [])

    def test_approvals_off_and_yolo_still_ask(self):
        config = Path(HOME.name) / "config.yaml"
        original = config.read_text()
        self.addCleanup(config.write_text, original)
        config.write_text(json.dumps({**json.loads(original), "approvals": {"mode": "off"}}))
        with mock.patch.dict(os.environ, {"HERMES_YOLO_MODE": "1"}):
            cards = self.owner("deny")
            self.assertFalse(self.call(action="set", job_id=1, status="applied")["success"])
        self.assertEqual((len(cards), self.status()), (1, []))

    def test_reads_need_no_approval_and_show_no_cv_text(self):
        cards = self.owner("once")
        self.call(action="set", job_id=1, status="shortlisted")
        for args in ({"action": "list"}, {"action": "history", "job_id": 1}, {"action": "follow_ups"},
                     {"action": "summary"}):
            result = self.call(**args)
            self.assertTrue(result["success"] and result["table"], (args, result))
            for line in CV["lines"]:  # the model may be in the cloud: no CV text
                self.assertNotIn(line["text"], result["table"])
        self.assertEqual(len(cards), 1)

    def test_export_asks_and_a_denied_export_writes_nothing(self):
        workspace = Path(HOME.name) / "workspace"
        cards = self.owner("once", "deny", "once")
        self.call(action="set", job_id=1, status="shortlisted")
        result = self.call(action="export")
        self.assertFalse(result["success"], result)
        self.assertEqual(list(workspace.iterdir()), [])
        self.assertIn("Write 1 tracked applications to", cards[1]["command"])
        self.assertFalse(cards[1]["allow_session"] or cards[1]["allow_permanent"])
        exported = Path(self.call(action="export")["file"])
        self.assertEqual(exported.parent, workspace)
        with exported.open(newline="") as file:
            self.assertEqual(next(csv.DictReader(file))["status"], "shortlisted")
        exported.unlink()

    def test_errors_are_reported_not_raised(self):
        for args in ({"action": "submit"}, {"action": "history", "job_id": 99}, {"action": "set"}):
            self.assertFalse(self.call(**args)["success"], args)
        self.database.unlink()
        self.assertIn("not found", self.call(action="list")["error"])


if __name__ == "__main__":
    unittest.main()
