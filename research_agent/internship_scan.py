"""Daily Germany robotics internship scan, run by Hermes cron (--no-agent).

Reuses the scanner and workflow in ~/JARVIS/career. It reads public job boards,
remembers listings and notifies; it has no way to apply or contact anyone.
Usage: internship_scan.py [scan|jobs|show ID]
"""
import os
import shutil
import subprocess
import sys
from contextlib import closing
from pathlib import Path



def notify(title, body):
    if command := shutil.which("notify-send"):
        env = {**os.environ, "DBUS_SESSION_BUS_ADDRESS": os.environ.get(
            "DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{os.getuid()}/bus")}
        body = body.replace("&", "&amp;").replace("<", "&lt;")
        subprocess.run([command, title, body], env=env, timeout=10, check=False)


# shortcut: depends on the owner's other checkout; vendor career/ here if that one moves.
sys.path.insert(0, str(Path.home() / "JARVIS"))
try:
    from career.job_scanner import matches
    from career.workflow import CareerWorkflow
    from jarvis_v5.integrated.engine import Store
except Exception as error:  # cron delivery is local, so this notice is the only alert
    notify("JARVIS internship scan failed", f"{type(error).__name__}: {error}")
    raise

DATA = Path(__file__).resolve().parents[1] / "hermes_data" / "career"
STUDENT = ("intern", "internship", "praktikum", "praktikant", "praktikantin", "working student",
           "werkstudent", "werkstudentin", "thesis", "masterarbeit", "abschlussarbeit")


def is_student(title):
    return any(matches(title, term) for term in STUDENT)


def line(job_id, job):
    return f"- #{job_id} {job['title']} · {job['company']} · {job['location']}\n  {job['url']}"


def current(career):
    with closing(career.store.db()) as db:
        import json
        rows = db.execute("SELECT id, payload FROM career_jobs WHERE active=1 AND shown=1 ORDER BY first_seen DESC, id")
        return [(i, job) for i, payload in rows if is_student((job := json.loads(payload))["title"])]


def scan(career):
    result = career.scan()
    if result["status"] == "busy":
        return 0
    matching = dict(current(career))
    new = [(j["id"], matching[j["id"]]) for j in result["new"] if j["id"] in matching]
    report = DATA / "internships.md"
    report.write_text("# Germany robotics internships\n\n" + "\n".join(line(*m) for m in matching.items()) + "\n")
    failures = ", ".join(result["failures"])
    if new:
        notify(f"JARVIS: {len(new)} new robotics internship(s)",
               "\n".join(f"#{i} {j['title']} · {j['company']}" for i, j in new[:4]))
        print(f"{len(new)} new robotics internship(s) in Germany. Nothing was applied to.\n"
              + "\n".join(line(*m) for m in new))
        print(f"\nAll current matches: {report}")
    if failures:
        print(f"Boards not reachable: {failures}")
    if result["status"] == "failed":
        notify("JARVIS internship scan failed", failures)
        return 1
    return 0  # silent when nothing is new


def main(argv):
    os.umask(0o077)
    DATA.mkdir(parents=True, exist_ok=True)
    career = CareerWorkflow(Store(DATA / "career.db"))
    if argv[:1] == ["jobs"]:
        print("\n".join(line(*m) for m in current(career)) or "No current matches.")
    elif argv[:1] == ["show"] and len(argv) == 2:
        print(career.detail(int(argv[1])))
    else:
        try:
            return scan(career)
        except Exception as error:
            notify("JARVIS internship scan failed", f"{type(error).__name__}: {error}")
            raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
