import contextlib, io, tempfile, unittest
from pathlib import Path

import internship_scan as s


def job(title, location="Munich, Germany"):
    return {"company": "Acme", "title": title, "location": location, "description": "robotics ROS",
            "url": f"https://example.com/{title.replace(' ', '-')}/{location[:3]}", "apply_url": "",
            "employment_type": "", "remote": False}


class ScanTest(unittest.TestCase):
    def test_filters_remembers_and_stays_silent(self):
        jobs = [job("Robotics Intern"), job("Senior Robotics Engineer"), job("Robotics Engineer"),
                job("Robotics Intern", "Boston, USA")]
        sent = []
        s.notify = lambda *a: sent.append(a)
        with tempfile.TemporaryDirectory() as tmp:
            s.DATA = Path(tmp)
            career = s.CareerWorkflow(s.Store(s.DATA / "c.db"), companies=[{"name": "Acme"}],
                                      fetch=lambda _: [dict(j) for j in jobs])
            first, second = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(first):
                s.scan(career)
            with contextlib.redirect_stdout(second):
                s.scan(career)
            self.assertEqual([j["title"] for _, j in s.current(career)], ["Robotics Intern"])
        self.assertIn("1 new", first.getvalue())
        self.assertEqual(second.getvalue(), "")
        self.assertEqual(len(sent), 1)


if __name__ == "__main__":
    unittest.main()
