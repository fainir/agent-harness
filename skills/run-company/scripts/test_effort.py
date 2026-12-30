"""Tests for effort.py: python3 test_effort.py"""
import datetime as dt, os, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import effort  # noqa: E402

TODAY = dt.date(2026, 12, 29)
TABLE = "# C\n\n## Numbers\n\n| KPI | Source | Now | Target | By | Updated |\n|---|---|---|---|---|---|\n| Paid orders | shop | %s | 50 | %s | x |\n| Listings | shop | %s | 90 | 2027-02-01 | x |\n\n## Products\n\n| KPI | Now |\n| Paid orders | 999 |\n"


class EffortTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(os.path.realpath(self.tmp.name), "shop"); os.makedirs(self.root)
        effort.RUNS = os.path.join(self.tmp.name, "runs.log")

    def company(self, old, new, by="2027-02-01", listings=("10", "40")):
        git = lambda *a, **k: subprocess.run(["git", "-C", self.root, *a], check=True, capture_output=True, env=dict(os.environ, **k))  # noqa: E731
        git("init", "-q"); git("config", "user.email", "t@t"); git("config", "user.name", "t")
        when = (dt.datetime.now() - dt.timedelta(days=20)).isoformat()
        self.put(TABLE % (old, by, listings[0])); git("add", "."); git("commit", "-qm", "old", GIT_COMMITTER_DATE=when, GIT_AUTHOR_DATE=when)
        self.put(TABLE % (new, by, listings[1]))

    def put(self, text):
        with open(os.path.join(self.root, "COMPANY.md"), "w") as fh:
            fh.write(text)

    def runs(self, n, project="shop", day="2026-12-28"):
        with open(effort.RUNS, "a") as fh:
            fh.write("".join("%s | %s | codex | 1/1 | 0 | 0 | 1 | 30 | note\n" % (day, project) for _ in range(n)))

    def out(self):
        return effort.report(self.root, 14, TODAY)

    def test_many_runs_and_no_new_order_is_stalled_even_when_an_activity_number_grew(self):
        self.company("22 orders", "22 orders, evening mail found none"); self.runs(30); self.runs(9, "other"); self.runs(9, day="2026-12-01")
        out = self.out()
        self.assertEqual(out[0], "Effort, last 14 days: 30 runs, 15 agent hours.")
        self.assertTrue(out[-1].startswith("STALLED"), out)
        self.assertNotIn("Listings", "\n".join(out))

    def test_a_result_that_moved_is_moving(self):
        self.company("US$90.10 in the month", "US$142.05 in the month"); self.runs(30)
        self.assertTrue(self.out()[-1].startswith("MOVING:"), self.out())

    def test_few_runs_are_not_called_stalled(self):
        self.company("0", "0"); self.runs(3)
        self.assertIn("only 3 runs", self.out()[-1])

    def test_overdue_target_and_unreadable_cell_are_named(self):
        self.company("0", "0 " + "story " * 60, by="2026-11-30"); self.runs(1)
        text = "\n".join(self.out())
        self.assertIn("Paid orders (target 50 by 2026-11-30)", text); self.assertIn("cannot read", text)

    def test_no_history_or_no_file_is_unknown_not_a_crash(self):
        self.assertTrue(self.out()[0].startswith("UNKNOWN"))
        self.put(TABLE % ("1", "", "2"))
        self.assertTrue(self.out()[-1].startswith("UNKNOWN"))

    def test_a_falling_count_is_not_moving_when_the_cell_also_names_money(self):
        self.company("22 orders, $100 revenue", "20 orders, $200 revenue"); self.runs(25)
        out = self.out()
        self.assertIn("FELL, say so first in the report and find out why: Paid orders 22 -> 20.", out); self.assertTrue(out[-1].startswith("STALLED"), out)

    def test_a_number_that_restarts_each_month_is_not_compared_across_the_restart(self):
        self.company("22 this month", "1 this month"); self.runs(30, day="2027-01-04")
        out = effort.report(self.root, 14, dt.date(2027, 1, 5))
        self.assertIn("restart each month", "\n".join(out)); self.assertTrue(out[-1].startswith("UNKNOWN"), out)

    def test_figures(self):
        self.assertEqual(effort.figure("November 24 items, US$142.05", "Revenue in the month"), 142.05)
        self.assertEqual(effort.figure("$27 from 3 orders", "Gross receipts"), 27)
        self.assertIsNone(effort.figure("Partial November reconciliation. Shop net is $462.80. The estimate is $46.22", "Monthly operating profit"))
        self.assertEqual([effort.figure(c, "Revenue") for c in ("$2k", "$900", "$1.5M a year", "$3 monthly")], [2000, 900, 1.5e6, 3])
        for cell, want in (("$0 verified in covered sources. At 10:41", 0), ("As of 2026-12-02: 1,400 stars", 1400), ("[22 orders](qa/2026/x.md)", 22), ("none yet", 0), ("Sixteen independent shop orders, eleven in November and 5 in December", 16), ("The evening mail found no sale and the watcher completed at 18 hours", None), ("-$5.50", -5.5), ("22 orders, $100 revenue", 22), ("November 24 items, US$142.05", 24)):
            self.assertEqual(effort.figure(cell), want, cell)


if __name__ == "__main__":
    unittest.main()
