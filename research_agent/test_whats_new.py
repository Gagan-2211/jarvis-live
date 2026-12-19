"""Offline tests for whats_new.py: on-request summary, read-only sources, one private state file."""

import builtins
import hashlib
import json
import os
import socket
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import application_tracker as tracker
import german_tutor
import project_mentor
import whats_new
from test_cv_match import CV, ad

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
ADS = [  # id, company, ad, active, days ago first seen
    (1, "Middle AG", ad("Requirements:\n- Python\n- Git", title="Vision Intern"), 1, 2),       # 75: new
    (2, "Old AG", ad("Requirements:\n- Python\n- Git", title="Old Intern"), 1, 10),            # 75: too old
    (3, "Strong GmbH", ad("Requirements:\n- Python", title="Robotics Intern"), 1, 1),          # 100: alert, not here
    (4, "Weak KG", ad("Requirements:\n- Rust\n- Haskell", title="Low Intern"), 1, 1),          # 0
    (5, "Shortlisted SE", ad("Requirements:\n- Python\n- Git", title="Acted Intern"), 1, 1),   # acted on
    (6, "Gone GmbH", ad("Requirements:\n- Python\n- Git", title="Gone Intern"), 0, 1),         # off the board
]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Case(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        self.home, self.workspace = base / "hermes_data", base / "workspace"
        (self.home / "career" / "step4").mkdir(parents=True)
        self.workspace.mkdir()
        (self.home / "career" / "step4" / "cv_facts.json").write_text(json.dumps(CV))
        self.db = self.home / "career" / "career.db"
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE career_jobs (id INTEGER PRIMARY KEY, url TEXT, company TEXT, payload TEXT, "
                       "active INTEGER, first_seen TEXT)")
            db.executemany("INSERT INTO career_jobs VALUES (?, ?, ?, ?, ?, ?)",
                           [(i, f"https://example.com/{i}", c, json.dumps(a), active,
                             (NOW - timedelta(days=days)).isoformat()) for i, c, a, active, days in ADS])
        tracker.migrate(self.db, base / "backups", live=True)
        self.set(5, status="shortlisted")
        patcher = mock.patch.object(socket, "socket", side_effect=AssertionError("network used"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def set(self, job_id, now=NOW, **fields):
        with closing(tracker.connect(self.db)) as db:
            tracker.change(db, job_id, approve=lambda line: (True, None), cancel=lambda r: None, cv=CV, now=now,
                           **fields)

    def ask(self, now=NOW):
        return whats_new.whats_new(self.home, self.workspace, now=now)


class WhatsNewTest(Case):
    def test_first_ask_lists_new_unacted_60_84_matches_from_the_last_week(self):
        result = self.ask()
        self.assertEqual([m["ad"] for m in result["new_matches_60_84"]], [1])
        self.assertEqual(result["new_matches_60_84"][0]["score"], 75)
        self.assertEqual(result["past_follow_up"], "none")
        self.assertEqual(result["german_words_due"], "German not started yet")
        self.assertEqual(result["next_project_task"], "no project yet")

    def test_second_ask_shows_only_what_arrived_since(self):
        self.ask()
        self.assertEqual(self.ask(NOW + timedelta(hours=1))["new_matches_60_84"], "none")
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("INSERT INTO career_jobs VALUES (7, 'https://example.com/7', 'Fresh AG', ?, 1, ?)",
                       (json.dumps(ad("Requirements:\n- Python\n- Git", title="Fresh Intern")),
                        (NOW + timedelta(hours=2)).isoformat()))
        result = self.ask(NOW + timedelta(hours=3))
        self.assertEqual([m["ad"] for m in result["new_matches_60_84"]], [7])

    def test_overdue_follow_ups_german_words_and_project_task(self):
        self.set(1, status="applied", now=NOW - timedelta(days=8))    # follow-up date was a day ago
        with closing(german_tutor.connect(self.home)) as db:
            pass
        project_mentor.start(self.workspace, "nav", "warehouse-nav")
        project_mentor.log(self.workspace, "nav", "Launched the world", milestone=1)
        result = self.ask()
        self.assertEqual([(r["ad"], r["status"]) for r in result["past_follow_up"]], [(1, "applied")])
        self.assertEqual(result["german_words_due"], german_tutor.NEW_PER_DAY)
        self.assertEqual(result["next_project_task"]["project"], "nav")
        self.assertTrue(result["next_project_task"]["next"].startswith("M2: Map the warehouse"))

    def test_writes_only_its_state_file_and_sources_stay_unchanged(self):
        with closing(german_tutor.connect(self.home)) as db:
            pass
        project_mentor.start(self.workspace, "nav", "warehouse-nav")
        sources = [self.db, german_tutor.db_path(self.home), self.workspace / "projects" / "nav" / "PROJECT.md",
                   self.workspace / "projects" / "nav" / "LOG.md"]
        before = [digest(path) for path in sources]
        writes, real_open, real_os_open, real_connect = [], builtins.open, os.open, sqlite3.connect

        def fake_open(file, mode="r", *a, **k):
            if any(flag in mode for flag in "wax+"):
                writes.append(Path(file).resolve())
            return real_open(file, mode, *a, **k)

        def fake_os_open(path, flags, *a, **k):
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC):
                writes.append(Path(path).resolve())
            return real_os_open(path, flags, *a, **k)

        def fake_connect(database, *a, **k):
            if "mode=ro" not in str(database):
                writes.append(Path(str(database)).resolve())
            return real_connect(database, *a, **k)

        with mock.patch("builtins.open", fake_open), mock.patch("os.open", fake_os_open), \
                mock.patch("sqlite3.connect", fake_connect):
            self.ask()
            self.ask(NOW + timedelta(minutes=5))
        state = whats_new.state_path(self.home).resolve()
        self.assertEqual(set(writes), {state})
        self.assertEqual([digest(path) for path in sources], before)
        self.assertEqual(oct(state.stat().st_mode & 0o777), "0o600")
        self.assertEqual(json.loads(state.read_text()), {"last_asked": (NOW + timedelta(minutes=5)).isoformat()})

    def test_a_link_at_the_state_file_is_refused(self):
        folder = self.home / "whatsnew"
        folder.mkdir()
        target = self.home / "elsewhere.json"
        (folder / "state.json").symlink_to(target)
        with self.assertRaises(OSError):
            self.ask()
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
