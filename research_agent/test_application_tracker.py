import csv
import json
import re
import sqlite3
import stat
import tempfile
import unittest
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import application_tracker as tracker
from test_cv_match import CV, ad

NOW = datetime(2026, 12, 16, 15, 0, tzinfo=timezone.utc)
TODAY = NOW.date()
# Scores 75 for the synthetic CV: one requirement met, one partly.
GAPS = "Requirements:\n- Python\n- Git"
ADS = [
    (1, "Alpha", ad(GAPS, title="Robotics Intern"), 1),
    (2, "Beta", ad(GAPS, title="Senior Robotics Engineer"), 1),
    (3, "=cmd|x", ad(GAPS, title="Intern | Vision\nLine two"), 1),
    (4, "Delta", ad(GAPS, title="Vision Intern"), 0),
]


def make_db(folder):
    path = Path(folder) / "career.copy.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE career_jobs (id INTEGER PRIMARY KEY, url TEXT, company TEXT,
                      payload TEXT, active INTEGER)""")
        db.executemany("INSERT INTO career_jobs VALUES (?, ?, ?, ?, ?)",
                       [(i, f"https://example.com/{i}", company, json.dumps(job), active)
                        for i, company, job, active in ADS])
    return path


class Owner:
    """Stands in for the approval prompt and the reminder store."""

    def __init__(self, answer=True):
        self.answer, self.asked, self.reminders, self.count = answer, [], {}, 0

    def approve(self, line):
        self.asked.append(line)
        return self.answer, None

    def remind(self, text, when, name):
        self.count += 1
        self.reminders[f"r{self.count}"] = (text, when, name)
        return f"r{self.count}"


class Case(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.path = make_db(self.folder)
        tracker.migrate(self.path, self.folder / "backups")
        self.db = tracker.connect(self.path)
        self.addCleanup(self.db.close)
        self.owner = Owner()

    def change(self, job_id=1, *, owner=None, now=NOW, **fields):
        owner = owner or self.owner
        return tracker.change(self.db, job_id, approve=owner.approve, remind=owner.remind,
                              cancel=owner.reminders.pop, cv=CV, now=now, **fields)

    def row(self, job_id=1):
        return self.db.execute("SELECT * FROM tracker_applications WHERE job_id=?", (job_id,)).fetchone()

    def moves(self, job_id=1):
        return [tuple(r) for r in self.db.execute(
            "SELECT old_status, new_status, note FROM tracker_history WHERE job_id=? ORDER BY id", (job_id,))]


class ApprovalTest(Case):
    def test_nothing_is_written_without_an_explicit_yes(self):
        for answer in (False, None, "yes", 1):
            owner = Owner(answer)
            with self.assertRaises(tracker.TrackerError):
                self.change(owner=owner, status="applied")
            self.assertEqual((self.row(), self.moves(), owner.reminders), (None, [], {}), answer)
            self.assertEqual(len(owner.asked), 1)

    def test_a_denied_change_keeps_the_old_status(self):
        self.change(status="drafted")
        with self.assertRaises(tracker.TrackerError):
            self.change(owner=Owner(False), status="applied")
        self.assertEqual(self.row()["status"], "drafted")
        self.assertEqual(len(self.moves()), 1)

    def test_one_line_confirmation_is_shown_first(self):
        self.change(3, status="applied", note="sent by me\nyesterday", cv_version="v2")
        line, = self.owner.asked
        self.assertNotIn("\n", line)
        for part in ("#3", "not tracked -> applied", "reminder 2026-12-23 09:00", 'CV "v2"',
                     'note "sent by me yesterday"'):
            self.assertIn(part, line)

    def test_change_between_question_and_answer_is_refused(self):
        self.change(status="shortlisted")

        def approve(line):
            self.db.execute("UPDATE tracker_applications SET status='drafted' WHERE job_id=1")
            return True, None

        with self.assertRaisesRegex(tracker.TrackerError, "changed while"):
            tracker.change(self.db, 1, approve=approve, remind=self.owner.remind,
                           cancel=self.owner.reminders.pop, cv=CV, now=NOW, status="applied")
        self.assertEqual(self.row()["status"], "drafted")

    def test_reading_and_exporting_never_writes(self):
        self.change(status="shortlisted")
        before = self.path.read_bytes()
        tracker.list_applications(self.db)
        tracker.history(self.db, 1)
        tracker.follow_ups(self.db, TODAY)
        tracker.summary(self.db, CV, TODAY)
        tracker.export_csv(self.db, self.folder, approve=self.owner.approve)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(len(self.owner.asked), 2)  # the status change and the export

    def test_only_this_module_writes_the_tracker_and_it_never_contacts_anyone(self):
        here = Path(__file__).parent
        writers = [path.name for path in here.glob("*.py") if not path.name.startswith("test_")
                   and re.search(r"(INSERT INTO|UPDATE|DELETE FROM) tracker_", path.read_text(encoding="utf-8"))]
        self.assertEqual(writers, ["application_tracker.py"])
        source = (here / "application_tracker.py").read_text(encoding="utf-8")
        for name in ("urllib", "requests", "smtplib", "socket", "subprocess", "httpx", "webbrowser"):
            self.assertNotRegex(source, rf"(?m)^\s*(import|from) {name}\b")


class RulesTest(Case):
    def test_history_logs_every_status_change_with_a_time(self):
        for status in ("found", "shortlisted", "drafted", "ready_for_approval", "applied", "interview", "offer"):
            self.change(status=status)
        self.change(note="salary call")
        moves = self.moves()
        self.assertEqual(len(moves), 8)
        self.assertEqual(moves[0], (None, "found", None))
        self.assertEqual(moves[-2], ("interview", "offer", None))
        self.assertEqual(moves[-1], ("offer", "offer", "salary call"))  # a note alone is history too
        stamps = [r[0] for r in self.db.execute("SELECT changed_at FROM tracker_history")]
        self.assertTrue(all(datetime.fromisoformat(stamp) == NOW for stamp in stamps))

    def test_direct_sql_status_change_is_logged_too(self):
        self.change(status="found")
        self.db.execute("UPDATE tracker_applications SET status='drafted' WHERE job_id=1")
        self.assertEqual(self.moves()[-1][:2], ("found", "drafted"))

    def test_going_back_needs_a_note(self):
        cases = [("applied", "drafted"), ("interview", "applied"), ("offer", "interview"),
                 ("rejected", "interview"), ("rejected", "withdrawn"), ("withdrawn", "rejected")]
        for number, (first, second) in enumerate(cases):
            with self.subTest(first=first, second=second):
                self.db.execute("DELETE FROM tracker_applications")
                self.change(status=first)
                asked = len(self.owner.asked)
                for note in (None, "  "):
                    with self.assertRaisesRegex(tracker.TrackerError, "needs a note"):
                        self.change(status=second, note=note)
                self.assertEqual((self.row()["status"], len(self.owner.asked)), (first, asked))
                self.change(status=second, note="I mistyped")
                self.assertEqual(self.row()["status"], second)

    def test_forward_moves_need_no_note(self):
        for status in ("shortlisted", "applied", "offer", "rejected"):
            self.change(status=status)
        self.assertEqual(self.row()["status"], "rejected")

    def test_bad_requests_are_refused_before_asking(self):
        for job_id, fields in ((99, {"status": "found"}), (True, {"status": "found"}), (1, {}),
                               (1, {"status": "submitted"}), (1, {"note": "x"}),
                               (1, {"status": "found", "note": "x" * 201}),
                               (1, {"status": "applied", "follow_up": "2026-12-16"}),
                               (1, {"status": "applied", "follow_up": "next week"}),
                               (1, {"status": "rejected", "follow_up": "2027-01-02"})):
            with self.subTest(job_id=job_id, fields=fields), self.assertRaises(tracker.TrackerError):
                self.change(job_id, **fields)
        self.assertEqual(self.owner.asked, [])

    def test_row_stores_match_score_dates_and_one_row_per_ad(self):
        self.change(status="drafted", cv_version="v1", note="draft ready")
        self.change(status="applied")
        row = self.row()
        self.assertEqual((row["match_score"], row["match_band"], row["match_blocked"]), (75, "list_with_gaps", 0))
        self.assertEqual((row["cv_version"], row["notes"]), ("v1", "2026-12-16: draft ready"))
        self.assertEqual((row["applied_at"], row["created_at"]), (NOW.isoformat(), NOW.isoformat()))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM tracker_applications").fetchone()[0], 1)


class ReminderTest(Case):
    def test_applied_makes_one_reminder_seven_days_later(self):
        self.change(status="applied")
        (key, (text, when, name)), = self.owner.reminders.items()
        self.assertEqual(datetime.fromisoformat(when).replace(tzinfo=None), datetime(2026, 12, 23, 9, 0))
        self.assertIn("If it is still applied, check on it.", text)
        self.assertEqual((name, self.row()["reminder_id"], self.row()["next_follow_up"]),
                         ("Follow up #1", key, "2026-12-23"))

    def test_leaving_applied_removes_the_reminder(self):
        for status in ("interview", "rejected", "withdrawn", "offer"):
            with self.subTest(status=status):
                self.db.execute("DELETE FROM tracker_applications")
                self.change(status="applied")
                self.change(status=status)
                self.assertEqual(self.owner.reminders, {})
                self.assertEqual((self.row()["reminder_id"], self.row()["next_follow_up"]), (None, None))

    def test_no_reminder_for_other_statuses_and_a_note_keeps_it(self):
        self.change(status="drafted")
        self.assertEqual(self.owner.reminders, {})
        self.change(status="applied")
        before = dict(self.owner.reminders)
        self.change(note="they confirmed receipt")
        self.assertEqual(self.owner.reminders, before)

    def test_moving_the_date_replaces_the_reminder_and_keeps_the_applied_date(self):
        self.change(status="applied")
        self.change(follow_up="2027-01-04", now=NOW + timedelta(days=3))
        (text, when, _), = self.owner.reminders.values()
        self.assertIn("applied on 2026-12-16", text)
        self.assertTrue(when.startswith("2027-01-04T09:00"))

    def test_a_failed_reminder_keeps_the_status_and_says_so(self):
        def fail(*_):
            raise OSError("cron store is locked")

        result = tracker.change(self.db, 1, approve=self.owner.approve, remind=fail,
                                cancel=self.owner.reminders.pop, cv=CV, now=NOW, status="applied")
        self.assertIn("reminder was not created", result["warning"])
        self.assertEqual((self.row()["status"], self.row()["next_follow_up"]), ("applied", "2026-12-23"))

    def test_waiting_list_says_what_is_due(self):
        self.change(status="applied")
        self.assertIn("later", tracker.follow_ups(self.db, TODAY))
        self.assertIn("due now", tracker.follow_ups(self.db, TODAY + timedelta(days=7)))


class ReportTest(Case):
    def test_list_and_history_are_short_tables(self):
        self.assertIn("No applications", tracker.list_applications(self.db))
        self.change(3, status="shortlisted")
        table = tracker.list_applications(self.db)
        self.assertEqual(len(table.splitlines()), 3)
        self.assertIn("Intern / Vision Line two", table)
        self.assertIn("shortlisted", tracker.history(self.db, 3))
        self.assertIn("not tracked", tracker.history(self.db, 1))

    def test_summary_counts_and_lists_unacted_60_to_84_ads(self):
        summary = tracker.summary(self.db, CV, TODAY)
        listed = summary.split("have not acted on:")[1]
        self.assertIn("| 1 | Alpha", listed)
        self.assertNotIn("Beta", listed)          # blocked: full-time role
        self.assertNotIn("Delta", listed)         # no longer on the board
        self.assertIn("1 more in this band are blocked", summary)
        self.change(1, status="found")
        self.assertIn("| 1 | Alpha", tracker.summary(self.db, CV, TODAY))
        self.change(1, status="shortlisted")
        summary = tracker.summary(self.db, CV, TODAY)
        self.assertNotIn("Alpha", summary.split("have not acted on:")[1])
        self.assertIn("| shortlisted | 1 |", summary)
        self.assertIn("| offer | 0 |", summary)
        self.assertIn("No CV facts", tracker.summary(self.db, None, TODAY))

    def test_export_is_private_new_and_formula_safe(self):
        self.change(3, status="shortlisted")
        first = tracker.export_csv(self.db, self.folder, approve=self.owner.approve, now=NOW)
        self.assertIn(f"Write 1 tracked applications to {first}", self.owner.asked[-1])
        self.assertEqual(stat.S_IMODE(first.stat().st_mode), 0o600)
        with first.open(newline="", encoding="utf-8") as file:
            row, = csv.DictReader(file)
        self.assertEqual((row["company"], row["status"]), ("'=cmd|x", "shortlisted"))
        with self.assertRaises(FileExistsError):
            tracker.export_csv(self.db, self.folder, approve=self.owner.approve, now=NOW)
        with self.assertRaises(tracker.TrackerError):
            tracker.export_csv(self.db, self.folder / "missing", approve=self.owner.approve)

    def test_a_denied_export_writes_nothing(self):
        self.change(status="shortlisted")
        before = sorted(self.folder.iterdir())
        for answer in (False, None, "yes"):
            with self.subTest(answer=answer), self.assertRaisesRegex(tracker.TrackerError, "Allow Once"):
                tracker.export_csv(self.db, self.folder, approve=Owner(answer).approve, now=NOW)
            self.assertEqual(sorted(self.folder.iterdir()), before)


class MigrationTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.path = make_db(self.folder)

    def snapshot(self):
        with closing(sqlite3.connect(self.path)) as db:
            return (set(db.execute("SELECT type, name, sql FROM sqlite_master")),
                    db.execute("SELECT * FROM career_jobs ORDER BY id").fetchall())

    def test_adds_only_and_backs_up_with_sha256(self):
        objects, jobs = self.snapshot()
        original = self.path.read_bytes()
        folder = tracker.migrate(self.path, self.folder / "backups", now=NOW)
        after_objects, after_jobs = self.snapshot()
        self.assertTrue(objects < after_objects)
        self.assertEqual(jobs, after_jobs)
        self.assertEqual(sorted(name for kind, name, _ in after_objects - objects if kind == "table"),
                         ["tracker_applications", "tracker_history"])
        record = (folder / "sha256.txt").read_text()
        self.assertIn(__import__("hashlib").sha256(original).hexdigest(), record)
        self.assertEqual(len(record.splitlines()), 3)
        with closing(sqlite3.connect(folder / self.path.name)) as db:
            self.assertEqual(set(db.execute("SELECT type, name, sql FROM sqlite_master")), objects)
        tracker.migrate(self.path, self.folder / "backups", now=NOW + timedelta(seconds=1))
        self.assertEqual(self.snapshot(), (after_objects, jobs))

    def test_refuses_live_name_without_the_flag_and_connect_never_migrates(self):
        live = self.path.rename(self.folder / "career.db")
        before = live.read_bytes()
        with self.assertRaises(tracker.TrackerError):
            tracker.migrate(live, self.folder / "backups")
        with self.assertRaisesRegex(tracker.TrackerError, "not set up"):
            tracker.connect(live)
        with self.assertRaises(tracker.TrackerError):
            tracker.connect(self.folder / "absent.db")
        self.assertEqual(live.read_bytes(), before)
        self.assertFalse((self.folder / "absent.db").exists())
        tracker.migrate(live, self.folder / "backups", live=True)
        tracker.connect(live).close()


if __name__ == "__main__":
    unittest.main()
