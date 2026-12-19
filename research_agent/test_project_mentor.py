"""Offline tests for project_mentor.py. The cloud model is a fake; sockets are blocked."""

import builtins
import hashlib
import os
import shutil
import socket
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import project_mentor as mentor
from test_cv_match import CV

TODAY = date(2026, 12, 20)  # a Sunday
SECRET = "SECRETVALUE-do-not-send-1234567890abcdefghijklmnop"
SKILLS = "skill,roles_missing,hidden\nDocker,12,11\nimitation learning,9,6\nMuJoCo,3,3\nPLC,6,6\nPyTorch,6,5\n"


class FakeModel:
    def __init__(self, reply="- Built a ROS 2 pick-and-place node in C++."):
        self.calls, self.reply = [], reply

    def __call__(self, system, text):
        self.calls.append((system, text))
        return self.reply


class Case(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        self.root = base / "workspace"
        self.root.mkdir()
        self.skills = base / "missing_skills.csv"
        self.skills.write_text(SKILLS)
        self.code = base / "code"
        self.make_code_folder()
        self.model = FakeModel()
        patcher = mock.patch.object(socket, "socket", side_effect=AssertionError("network used"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def make_code_folder(self):
        code = self.code
        (code / "src").mkdir(parents=True)
        (code / "README.md").write_text("# Pick and place\nRun `ros2 launch demo demo.launch.py`.\n")
        (code / "src" / "node.cpp").write_text("int main() { return 0; }\n")
        (code / ".env").write_text(f"API_KEY={SECRET}\n")
        (code / "id_rsa").write_text(SECRET)
        (code / "config").mkdir()
        (code / "config" / "credentials.json").write_text(SECRET)
        (code / "token.txt").write_text(SECRET)
        (code / "big.bin").write_bytes(b"x" * (mentor.MAX_BYTES + 1))
        git = code / ".git"
        (git / "logs").mkdir(parents=True)
        (git / "config").write_text(f"[remote]\nurl = https://user:{SECRET}@example.com/repo\n")
        (git / "logs" / "HEAD").write_text(
            "0 1 Owner <o@example.org> 1797000000 +0100\tcommit (initial): Add MoveIt launch\n"
            "1 2 Owner <o@example.org> 1797100000 +0100\tcommit: Add cube detector\n")
        hooks = git / "hooks"
        hooks.mkdir()
        (hooks / "post-checkout").write_text("#!/bin/sh\ntouch /tmp/should-never-run\n")

    def run_tool(self, **args):
        return mentor.run(self.root, args, ask_model=self.model, skills_csv=self.skills, today=TODAY)

    def started(self, name="ur5e"):
        self.run_tool(action="start", name=name, template="ur5e-pick-place")
        self.run_tool(action="link", name=name, folder=str(self.code))
        return self.root / "projects" / name

    def tree_hash(self, folder):
        digest = hashlib.sha256()
        for path in sorted(folder.rglob("*")):
            digest.update(str(path.relative_to(folder)).encode())
            if path.is_file():
                digest.update(path.read_bytes())
            digest.update(oct(path.stat().st_mode).encode())
        return digest.hexdigest()


class NotesTest(Case):
    def test_start_from_template_and_log_progress(self):
        folder = self.started()
        text = (folder / "PROJECT.md").read_text()
        for heading in ("## Goal", "## Why it matters for jobs", "## Milestones", "## Status", "## Decisions",
                        "## Blockers", "## Links"):
            self.assertIn(heading, text)
        self.assertIn(f"Code folder: {self.code.resolve()}", text)
        self.assertTrue(all(re.search(r"\((1|2|3)h\)$", m[2]) for m in mentor.milestones(text)))
        self.run_tool(action="log", name="ur5e", entry="Launched the UR5e sim with MoveIt 2", milestone=1)
        self.assertIn("- [x] M1:", (folder / "PROJECT.md").read_text())
        self.assertIn("- 2026-12-20: Launched the UR5e sim with MoveIt 2 (milestone M1:",
                      (folder / "LOG.md").read_text())

    def test_every_template_has_short_milestones(self):
        for key, data in mentor.TEMPLATES.items():
            self.assertGreaterEqual(len(data["milestones"]), 6, key)
            for milestone in data["milestones"]:
                self.assertRegex(milestone, r"\((1|2|3)h\)$", milestone)

    def test_bad_names_and_unknown_milestones_are_refused(self):
        for name in ("../etc", "a/b", "", "X" * 60):
            with self.assertRaises(mentor.MentorError):
                self.run_tool(action="start", name=name)
        self.started()
        with self.assertRaises(mentor.MentorError):
            self.run_tool(action="log", name="ur5e", entry="x", milestone=42)


class WriteLimitTest(Case):
    def test_only_project_md_and_log_md_are_written(self):
        writes, processes = [], []
        real_open, real_os_open, real_mkdir = builtins.open, os.open, Path.mkdir

        def record(path):
            writes.append(Path(path).absolute())

        def fake_open(file, mode="r", *a, **k):
            if any(flag in mode for flag in "wax+"):
                record(file)
            return real_open(file, mode, *a, **k)

        def fake_os_open(path, flags, *a, **k):
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC):
                record(path)
            return real_os_open(path, flags, *a, **k)

        def fake_mkdir(path, *a, **k):
            record(path)
            return real_mkdir(path, *a, **k)

        def no_process(*a, **k):
            processes.append(a)
            raise AssertionError("a process was started")

        before = self.tree_hash(self.code)
        with mock.patch("builtins.open", fake_open), mock.patch("os.open", fake_os_open), \
                mock.patch.object(Path, "mkdir", fake_mkdir), mock.patch("subprocess.run", no_process), \
                mock.patch("subprocess.Popen", no_process), mock.patch("os.system", no_process), \
                mock.patch.object(shutil, "copyfile", no_process), mock.patch.object(tempfile, "mkstemp", no_process):
            self.started()
            self.run_tool(action="log", name="ur5e", entry="Detected the cube in 9 of 10 frames", milestone=4)
            for action in ("next", "review", "quiz", "resume", "gaps", "templates"):
                self.run_tool(action=action, name="ur5e")
            self.run_tool(action="quiz_answer", name="ur5e", questions="1. Why MoveIt?", answers="Planning.")
            mentor.remind(self.root, today=TODAY, phone=None, log_line=lambda line: None)
        folder = (self.root / "projects" / "ur5e").absolute()
        allowed = {folder.parent, folder, folder / "PROJECT.md", folder / "LOG.md"}
        self.assertTrue(writes)
        self.assertEqual(set(writes) - allowed, set())
        self.assertEqual(processes, [])
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["LOG.md", "PROJECT.md"])
        self.assertEqual(self.tree_hash(self.code), before)        # the code folder is untouched

    def test_links_at_the_note_files_are_refused(self):
        folder = self.started()
        target = self.root.parent / "elsewhere.txt"
        (folder / "LOG.md").unlink()
        (folder / "LOG.md").symlink_to(target)
        with self.assertRaises(OSError):
            self.run_tool(action="log", name="ur5e", entry="x")
        self.assertFalse(target.exists())


class CodeFolderTest(Case):
    def test_secret_files_git_internals_and_big_files_are_skipped(self):
        self.started()
        for action in ("next", "review", "quiz"):
            self.run_tool(action=action, name="ur5e")
        sent = "\n".join(text for _, text in self.model.calls)
        self.assertNotIn(SECRET, sent)
        for skipped in (".env", "id_rsa", "credentials.json", "token.txt", "big.bin", "post-checkout", "hooks"):
            self.assertNotIn(skipped, sent)
        self.assertIn("src/node.cpp", sent)
        self.assertIn("ros2 launch", sent)
        self.assertIn("Add cube detector", sent)                   # the commit log, read as text
        self.assertFalse(Path("/tmp/should-never-run").exists())

    def test_workspace_folder_cannot_be_linked(self):
        self.run_tool(action="start", name="a")
        with self.assertRaises(mentor.MentorError):
            self.run_tool(action="link", name="a", folder=str(self.root))


class PrivacyTest(Case):
    def test_no_cv_text_contact_details_or_tokens_are_sent(self):
        folder = self.started()
        with open(folder / "LOG.md", "a") as log:
            log.write("- 2026-12-19: Emailed max@example.com, phone +49 170 5550123, "
                      "token ghp_abcdefghijklmnop1234567890\n")
        self.run_tool(action="next", name="ur5e")
        self.run_tool(action="resume", name="ur5e")
        sent = "\n".join(system + text for system, text in self.model.calls)
        for private in ("max@example.com", "5550123", "ghp_abcdefghijklmnop", *[l["text"] for l in CV["lines"]]):
            self.assertNotIn(private, sent)
        source = Path(mentor.__file__).read_text()
        self.assertNotIn("cv_facts", source)
        self.assertNotIn("career.db", source)


class ResumeTest(Case):
    def test_bullets_use_only_logged_completed_work(self):
        folder = self.started()
        self.run_tool(action="log", name="ur5e", entry="Cube detector finds the cube in 9 of 10 frames", milestone=4)
        self.model.reply = ("- Built a cube detector that finds the cube in 9 of 10 frames.\n"
                            "- Cut planning time by 40% with a custom planner.\n"
                            "- Wrote 12 unit tests. [needs evidence]")
        result = self.run_tool(action="resume", name="ur5e")
        bullets = result["bullets"]
        self.assertEqual(bullets[0], "- Built a cube detector that finds the cube in 9 of 10 frames.")
        self.assertIn("[needs evidence: 40 not in the log]", bullets[1])     # invented number flagged
        self.assertTrue(bullets[2].endswith("[needs evidence]"))
        evidence = self.model.calls[-1][1]
        self.assertIn("M4: Detect a coloured cube", evidence)
        self.assertNotIn("M5:", evidence)                                    # unfinished milestones not offered
        self.assertNotIn("Docker image", evidence)

    def test_nothing_logged_means_no_resume_lines(self):
        self.started()
        with self.assertRaises(mentor.MentorError):
            self.run_tool(action="resume", name="ur5e")
        self.assertEqual(self.model.calls, [])


class GapsTest(Case):
    def test_projects_are_ranked_by_missing_skills_they_cover(self):
        self.started()
        result = self.run_tool(action="gaps")
        ranking = {row["project"]: row for row in result["ranking"]}
        self.assertEqual(result["ranking"][0]["project"], "mujoco-imitation (template)")
        self.assertIn("imitation learning (9 ads)", ranking["mujoco-imitation (template)"]["skills"])
        self.assertIn("Docker (12 ads)", ranking["ur5e"]["skills"])
        self.assertNotIn("PLC (6 ads)", ranking["ur5e"]["skills"])
        self.assertEqual(self.model.calls, [])                               # names only, no model


class ReminderTest(Case):
    def test_reminder_only_when_nothing_logged_this_week(self):
        self.started()
        lines, phone = [], []
        self.assertEqual(mentor.remind(self.root, today=TODAY, phone=phone.append, log_line=lines.append),
                         mentor.REMINDER_TEXT)
        self.assertEqual((lines, phone), ([mentor.REMINDER_TEXT], [mentor.REMINDER_TEXT]))
        with open(self.root / "projects" / "ur5e" / "LOG.md", "a") as log:
            log.write("- 2026-12-13: Last Sunday, so last week\n")
        self.assertIsNotNone(mentor.remind(self.root, today=TODAY, log_line=lambda line: None))
        self.run_tool(action="log", name="ur5e", entry="Monday work")  # dated 2026-12-20, this week
        self.assertIsNone(mentor.remind(self.root, today=TODAY, phone=phone.append, log_line=lines.append))
        self.assertEqual(len(phone), 1)

    def test_failed_phone_message_is_one_line(self):
        lines = []

        def broken(text):
            raise RuntimeError("Telegram sendMessage failed: 403\nForbidden")
        mentor.remind(self.root, today=TODAY, phone=broken, log_line=lines.append)
        self.assertEqual(lines, ["Project reminder: phone message failed: Telegram sendMessage failed: 403 Forbidden",
                                 mentor.REMINDER_TEXT])


import re  # noqa: E402  (used in NotesTest)

if __name__ == "__main__":
    unittest.main()
