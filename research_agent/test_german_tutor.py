"""Offline tests for german_tutor.py. The cloud model, the speaker, the microphone and Whisper are fakes."""

import builtins
import io
import json
import os
import shutil
import socket
import sqlite3
import stat
import subprocess
import tempfile
import unittest
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import german_tutor as tutor
from german_words import WORDS
from test_cv_match import CV

NOW = datetime(2026, 12, 21, 18, 0, tzinfo=timezone.utc)
CV_TEXTS = [line["text"] for line in CV["lines"]] + ["2027-01-15", "MSc in Robotics"]
TEXT = ("Liebe Lena, vielen Dank für deine Einladung. Leider ich kann nicht kommen, weil ich muss arbeiten. "
        "Schreib mir an lena.private@example.org oder ruf an: +49 170 5550123. Wir können uns nächste Woche "
        "treffen. Ich freue mich für dich. Viele Grüße")


class FakeModel:
    def __init__(self, reply=None):
        self.calls = []
        self.reply = reply or json.dumps({
            "lines": [{"original": "Leider ich kann nicht kommen.", "corrected": "Leider kann ich nicht kommen.",
                       "explanation": "After 'leider' the verb comes second.", "category": "word_order"},
                      {"original": "weil ich muss arbeiten", "corrected": "weil ich arbeiten muss",
                       "explanation": "In a weil clause the verb goes to the end.", "category": "nebensaetze"},
                      {"original": "Ich freue mich für dich.", "corrected": "Ich freue mich auf dich.",
                       "explanation": "sich freuen auf = look forward to.", "category": "prepositions"}],
            "scores": {"task": 4, "coherence": 3, "vocabulary": 3, "grammar": 2},
            "comment": "Good start."})

    def __call__(self, system, text):
        self.calls.append((system, text))
        return "Here you go:\n" + self.reply


class Case(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name) / "hermes_data"
        self.home.mkdir()
        self.model = FakeModel()
        self.spoken = []
        patcher = mock.patch.object(socket, "socket", side_effect=AssertionError("network used"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_tool(self, now=NOW, **args):
        return tutor.run(self.home, args, ask_model=self.model, say=self.spoken.append,
                         listen=lambda seconds: b"\x00\x00" * 16000,
                         transcribe=lambda audio: "Letztes Wochenende ich habe meine Freunde getroffen.",
                         now=now)

    def db(self):
        return closing(tutor.connect(self.home))


class StorageTest(Case):
    def test_database_is_private_and_progress_is_saved(self):
        self.run_tool(action="placement")
        path = self.home / "german" / "german.db"
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
        result = self.run_tool(action="placement_answer",
                               answers=["bin", "weil", "hätte", "das", "dem", "wurde", "auf", "zu", "ob", "guten"])
        self.assertEqual((result["score"], result["level"]), ("9/10", "B1"))
        self.assertEqual(result["wrong"][0]["n"], 5)
        lesson = self.run_tool(action="lesson")
        self.run_tool(action="lesson_answer", answers=[ex[1][0] for ex in tutor.POINTS[lesson["point"]]["exercises"]])
        # A fresh connection sees everything: it is stored, not kept in memory.
        with self.db() as db:
            self.assertEqual(db.execute("SELECT level FROM placement").fetchone()[0], "B1")
            self.assertEqual(tuple(db.execute("SELECT correct, total FROM lessons").fetchone()), (5, 5))
        progress = self.run_tool(action="progress")
        self.assertEqual((progress["days_practised"], progress["streak"]), (1, 1))
        self.assertTrue(progress["level"].startswith("B1"))

    def test_answers_are_checked_leniently(self):
        self.assertTrue(tutor._check(" Hätte! ", ["hätte"]))
        self.assertTrue(tutor._check("Grüsse", ["Grüße"]))
        self.assertFalse(tutor._check("habe", ["hätte"]))
        with self.assertRaises(tutor.TutorError):
            self.run_tool(action="placement_answer", answers=["bin"])

    def test_word_list_is_complete(self):
        self.assertGreaterEqual(len(WORDS), 300)
        for article, noun, plural, english, example in WORDS:
            self.assertIn(article, ("der", "die", "das"))
            self.assertTrue(noun and english and example.endswith((".", "!", "?")), noun)
            self.assertTrue(noun.casefold() in example.casefold()
                            or (plural and plural.casefold() in example.casefold()), noun)


class SpacedRepetitionTest(Case):
    def test_leitner_schedule(self):
        today = date(2026, 12, 21)
        self.assertEqual(tutor.schedule(0, True, today), (1, "2026-12-22"))
        self.assertEqual(tutor.schedule(1, True, today), (2, "2026-12-23"))
        self.assertEqual(tutor.schedule(3, True, today), (4, "2026-12-29"))
        self.assertEqual(tutor.schedule(5, True, today), (5, "2027-01-06"))
        self.assertEqual(tutor.schedule(4, False, today), (1, "2026-12-22"))

    def test_review_flow_and_due_dates(self):
        first = self.run_tool(action="review")
        ids = [card["id"] for card in first["cards"]]
        self.assertEqual(len(ids), tutor.NEW_PER_DAY)           # ten new words a day
        self.assertNotIn(WORDS[ids[0]][1], first["cards"][0]["example"])  # the answer is hidden
        answers = {str(i): f"{WORDS[i][0]} {WORDS[i][1]}" for i in ids[:6]}
        answers.update({str(i): "die Banane" for i in ids[6:]})
        result = self.run_tool(action="review_answer", card_answers=answers)
        self.assertEqual(sum(r["correct"] for r in result["results"]), 6)
        self.assertEqual(self.run_tool(action="review").get("message"), "Nothing is due today. Well done!")
        tomorrow = self.run_tool(NOW + timedelta(days=1), action="review")
        due = [card["id"] for card in tomorrow["cards"]]
        self.assertEqual(due[:10], ids)                         # all ten come back after one day (box 1)
        self.assertEqual(len(due), 20)                          # plus ten new ones
        good = {str(i): f"{WORDS[i][0]} {WORDS[i][1]}" for i in ids[:6]}
        self.run_tool(NOW + timedelta(days=1), action="review_answer", card_answers=good)
        with self.db() as db:
            self.assertEqual(db.execute("SELECT box, due FROM cards WHERE word=?", (ids[0],)).fetchone()[:],
                             (2, "2026-12-24"))
            self.assertEqual(db.execute("SELECT box FROM cards WHERE word=?", (ids[7],)).fetchone()[0], 1)

    def test_cards_not_shown_cannot_be_answered(self):
        self.run_tool(action="review")
        with self.assertRaises(tutor.TutorError):
            self.run_tool(action="review_answer", card_answers={"299": "der Zug"})


class WritingAndSpeakingTest(Case):
    def test_writing_is_corrected_scored_and_feeds_the_next_lesson(self):
        self.run_tool(action="writing_task")
        result = self.run_tool(action="writing_submit", text=TEXT)
        self.assertIn("Leider kann ich nicht kommen.", result["corrections"])
        self.assertIn("total 12/20", result["corrections"])
        lesson = self.run_tool(action="lesson")
        self.assertEqual(lesson["point"], "nebensaetze")         # word order + weil: most recent mistakes
        self.assertTrue(lesson["your_recent_mistakes"])
        progress = self.run_tool(action="progress")
        self.assertIn("nebensaetze (1)", progress["common_mistakes"])

    def test_unreadable_model_reply_saves_nothing(self):
        self.model.reply = "Sorry, I cannot do that."
        with self.assertRaises(tutor.TutorError):
            self.run_tool(action="writing_submit", text=TEXT)
        with self.db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM mistakes").fetchone()[0], 0)

    def test_speaking_says_question_listens_and_corrects(self):
        result = self.run_tool(action="speak")
        self.assertEqual(self.spoken, [tutor.SPEAKING_QUESTIONS[0]])
        self.assertIn("Freunde", result["heard"])
        self.assertEqual(self.model.calls[0][1], "Letztes Wochenende ich habe meine Freunde getroffen.")


class PrivacyTest(Case):
    def test_only_redacted_practice_text_is_sent(self):
        cv_dir = self.home / "career" / "step4"
        cv_dir.mkdir(parents=True)
        (cv_dir / "cv_facts.json").write_text(json.dumps(CV))
        self.run_tool(action="writing_task")
        self.run_tool(action="writing_submit", text=TEXT)
        self.run_tool(action="speak")
        sent = json.dumps(self.model.calls, ensure_ascii=False)
        for private in ("lena.private@example.org", "5550123", "+49 170", *CV_TEXTS):
            self.assertNotIn(private, sent)
        self.assertIn("[E-Mail]", self.model.calls[0][1])
        self.assertIn("[Nummer]", self.model.calls[0][1])
        # The user part is the practice text and nothing else.
        self.assertEqual(self.model.calls[0][1], tutor.redact(TEXT))
        source = Path(tutor.__file__).read_text()
        for never in ("cv_facts", "career.db", "Lebenslauf"):
            self.assertNotIn(never, source)


class WriteLimitTest(Case):
    def test_every_action_writes_only_german_db(self):
        allowed = self.home / "german"
        writes = []
        real_open, real_os_open, real_connect = builtins.open, os.open, sqlite3.connect
        real_mkdir, real_run, real_popen = Path.mkdir, subprocess.run, subprocess.Popen

        def record(path):
            writes.append(Path(path).resolve())

        def fake_open(file, mode="r", *a, **k):
            if any(flag in mode for flag in "wax+"):
                record(file)
            return real_open(file, mode, *a, **k)

        def fake_os_open(path, flags, *a, **k):
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC):
                record(path)
            return real_os_open(path, flags, *a, **k)

        def fake_connect(database, *a, **k):
            text = str(database)
            if "mode=ro" not in text:
                record(text.removeprefix("file:").split("?")[0])
            return real_connect(database, *a, **k)

        def fake_mkdir(path, *a, **k):
            record(path)
            return real_mkdir(path, *a, **k)

        def no_process(*a, **k):
            raise AssertionError(f"the tutor started a process: {a}")

        with mock.patch("builtins.open", fake_open), mock.patch("os.open", fake_os_open), \
                mock.patch("sqlite3.connect", fake_connect), mock.patch.object(Path, "mkdir", fake_mkdir), \
                mock.patch("subprocess.run", no_process), mock.patch("subprocess.Popen", no_process), \
                mock.patch.object(shutil, "copyfile", no_process), mock.patch.object(shutil, "move", no_process), \
                mock.patch.object(tempfile, "mkstemp", no_process), mock.patch.object(tempfile, "mkdtemp", no_process):
            self.run_tool(action="placement")
            self.run_tool(action="placement_answer", answers=["x"] * 10)
            lesson = self.run_tool(action="lesson")
            self.run_tool(action="lesson_answer", answers=["x"] * 5)
            cards = self.run_tool(action="review")["cards"]
            self.run_tool(action="review_answer", card_answers={str(cards[0]["id"]): "der Zug"})
            self.run_tool(action="writing_task")
            self.run_tool(action="writing_submit", text=TEXT)
            self.run_tool(action="speak")
            self.run_tool(action="progress")
            tutor.remind(self.home, now=NOW + timedelta(days=3), phone=lambda text: None, log=lambda line: None)
        self.assertTrue(writes)
        for path in writes:
            self.assertTrue(path == allowed or (path.parent == allowed and path.name.startswith("german.db")),
                            path)
        self.assertEqual(sorted(p.name for p in allowed.iterdir()), ["german.db"])
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), ["german"])

    def test_database_link_is_refused(self):
        folder = self.home / "german"
        folder.mkdir(mode=0o700)
        target = self.home / "elsewhere.db"
        (folder / "german.db").symlink_to(target)
        with self.assertRaises(OSError):
            tutor.connect(self.home)
        self.assertFalse(target.exists())


class ReminderTest(Case):
    def test_one_reminder_a_day_and_none_after_practice(self):
        phone, log = [], []
        evening = NOW
        self.assertEqual(tutor.remind(self.home, now=evening, phone=phone.append, log=log.append),
                         tutor.REMINDER_TEXT)
        self.assertEqual(tutor.remind(self.home, now=evening + timedelta(minutes=5), phone=phone.append,
                                      log=log.append), None)              # already reminded today
        self.assertEqual((phone, log), ([tutor.REMINDER_TEXT], [tutor.REMINDER_TEXT]))
        next_day = evening + timedelta(days=1)
        self.run_tool(next_day.replace(hour=8), action="placement_answer", answers=["x"] * 10)
        self.assertIsNone(tutor.remind(self.home, now=next_day, phone=phone.append, log=log.append))
        self.assertEqual(len(phone), 1)                                    # practised: skipped

    def test_no_phone_when_alerts_off_and_failure_is_one_line(self):
        log = []
        tutor.remind(self.home, now=NOW, phone=None, log=log.append)
        self.assertEqual(log, [tutor.REMINDER_TEXT])

        def broken(text):
            raise RuntimeError("Telegram sendMessage failed: 403\nForbidden")
        log.clear()
        tutor.remind(self.home, now=NOW + timedelta(days=1), phone=broken, log=log.append)
        self.assertEqual(log, ["German reminder: phone message failed: Telegram sendMessage failed: 403 Forbidden",
                               tutor.REMINDER_TEXT])

    def test_phone_sender_follows_step6_switches(self):
        folder = self.home / "career" / "step6"
        folder.mkdir(parents=True)
        self.assertIsNone(tutor._phone_sender(self.home))                  # no settings: off
        (folder / "settings.json").write_text(json.dumps({"enabled": False}))
        self.assertIsNone(tutor._phone_sender(self.home))
        (folder / "settings.json").write_text(json.dumps({"enabled": True}))
        with closing(sqlite3.connect(folder / "alerts.db")) as db, db:
            db.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("INSERT INTO settings VALUES ('paused', '1')")
        self.assertIsNone(tutor._phone_sender(self.home))                  # paused from the phone


if __name__ == "__main__":
    unittest.main()
