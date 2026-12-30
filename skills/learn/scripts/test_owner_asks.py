"""Tests for owner_asks.py and owner-log.sh: python3 test_owner_asks.py"""
import contextlib, datetime as dt, io, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import owner_asks  # noqa: E402


def ask_at_once(text):
    with contextlib.redirect_stderr(io.StringIO()):
        return owner_asks.main(["", "log", "a", "decision", text, "x", ""])


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.log = os.path.join(self.tmp.name, "owner-actions.log")
        owner_asks.DIR, owner_asks.ASKS, owner_asks.ANSWERS = self.tmp.name, self.log, os.path.join(self.tmp.name, "owner-answers.log")

    def lines(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as fh:
            return [l for l in fh if l.startswith("20")]


class AsksTest(Base):
    def sh(self, *args):
        """What owner-log.sh does with these arguments, without starting a process (ShellTest runs the script itself)."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = owner_asks.main(["", *args] if args[0] in ("open", "answered") else ["", "log", *(list(args) + ["", ""])[:6]])
        return code, out.getvalue()

    PACKS = "Approve fixed Acme credit packs of $5, $10 and $25 at the existing credit value"

    def test_the_same_question_from_another_project_in_other_words_is_refused(self):
        self.assertEqual(self.sh("growth", "decision", self.PACKS, "x")[0], 0)
        code, out = self.sh("acme", "decision", "Approve the $5, $10, and $25 fixed credit packs the payment provider suggested for Acme", "x")
        self.assertEqual(code, 4, out); self.assertIn("already asked 1 time ", out); self.assertIn("growth", out); self.assertEqual(len(self.lines()), 1)

    def test_a_deadline_or_a_change_allows_one_more(self):
        self.sh("a", "decision", self.PACKS, "x")
        self.assertEqual(self.sh("a", "decision", self.PACKS, "x", "", "again:")[0], 4, "an empty reason is no reason")
        self.assertEqual(self.sh("a", "decision", self.PACKS, "x", "", "again: the payment provider closes the case tomorrow 21:41")[0], 0)

    def test_a_no_and_a_yes_are_remembered_for_every_chat(self):
        for answer in ("no: too early", "yes: go"):
            self.setUp()
            self.sh("a", "decision", self.PACKS, "x")
            self.assertIn("closes 1 logged ask", self.sh("answered", "the $5 $10 $25 Acme credit packs", answer)[1])
            code, out = self.sh("b", "decision", self.PACKS, "x")
            self.assertEqual(code, 4); self.assertIn(answer, out); self.assertIn("0 things", self.sh("open")[1])

    def test_a_finished_action_that_comes_back_may_be_asked_with_a_note(self):
        ask = "Sign in to the shop seller account in the open Chrome tab"
        self.sh("a", "sign-in", ask, "x", "tab open: shop.example"); self.sh("answered", ask, "done")
        code, out = self.sh("a", "sign-in", ask, "x", "tab open: shop.example")
        self.assertEqual(code, 0, out); self.assertIn("needed again", out); self.assertIn("1 thing ", self.sh("open")[1])
        code, out = self.sh("b", "sign-in", ask, "x", "tab open: shop.example")
        self.assertEqual(code, 4, "the second ask is still open"); self.assertIn("already asked 2 times", out)

    def test_different_things_are_not_repeats(self):
        self.sh("a", "decision", "Sign Build 137 for the new Mac app and helper", "x")
        self.assertEqual(self.sh("a", "decision", "Sign Build 138 for the new Mac app and helper", "x")[0], 0)
        self.assertEqual(self.sh("a", "decision", "Choose the shop name", "x")[0], 0)
        self.assertEqual(self.sh("a", "decision", "אשר את המחיר של הפוסטר ציפורים", "x")[0], 0)
        self.assertEqual(self.sh("b", "decision", "אשר בבקשה את המחיר של הפוסטר ציפורים", "x")[0], 4)

    def test_other_amounts_products_and_actions_are_other_asks_and_short_repeats_are_caught(self):
        for one, two, code in (("Approve publishing 10 shop listings for $25", "Approve publishing 20 shop listings for $25", 0),
                               ("Approve publishing 10 shop listings for $25", "Approve publishing 25 shop listings for $10", 0),
                               ("Approve deploying production website for Acme", "Approve deploying production website for Globex", 0),
                               ("Publish the 38 shop listings in the open tab", "Delete the 38 shop listings in the open tab", 0),
                               ("Approve Stripe billing", "Approve Stripe billing", 4), ("אשר", "אשר", 4),
                               ("Send the invoice to the printer customer", "Please approve sending the invoice to the printer customer", 4)):
            self.setUp()
            self.assertEqual(self.sh("a", "decision", one, "x")[0], 0)
            self.assertEqual(self.sh("b", "decision", two, "x")[0], code, two)

    def test_a_yes_is_never_permission_for_a_similar_action(self):
        self.sh("a", "decision", self.PACKS, "x"); self.sh("answered", self.PACKS, "yes: go")
        out = self.sh("b", "decision", self.PACKS + " in the store", "x")[1]
        self.assertIn(self.PACKS, out); self.assertIn("never permission for a similar one", out)
        self.assertEqual(self.sh("b", "decision", self.PACKS + " in the store", "x", "", "again: different: the store, not the site")[0], 0)

    def test_two_chats_asking_at_once_log_one_ask(self):
        import multiprocessing
        with multiprocessing.get_context("fork").Pool(4) as pool:
            codes = pool.map(ask_at_once, [self.PACKS] * 4)
        self.assertEqual(sorted(codes), [0, 4, 4, 4]); self.assertEqual(len(self.lines()), 1)

    def test_open_lists_each_thing_once(self):
        self.sh("a", "decision", self.PACKS, "x"); self.sh("a", "decision", self.PACKS, "x", "", "again: deadline is tomorrow")
        code, out = self.sh("open"); self.assertEqual(code, 0); self.assertEqual(out.count("credit packs"), 1); self.assertIn("asked 2 times", out)
        self.assertIn("0 things", self.sh("open", "another-project")[1])
        self.assertEqual(self.sh("answered", "x", "maybe")[0], 2)

    def test_an_ask_older_than_the_window_may_come_back(self):
        with open(self.log, "w") as fh:
            fh.write("%s | a | decision | %s | x | x\n" % (dt.date.today() - dt.timedelta(days=owner_asks.DAYS + 1), self.PACKS))
        self.assertEqual(self.sh("a", "decision", self.PACKS, "x")[0], 0)


class ShellTest(Base):
    def test_the_script_logs_refuses_and_records(self):
        ask = "Approve fixed credit packs of $5, $10 and $25"
        env = dict(os.environ, LEARNINGS_DIR=self.tmp.name)
        def run(*args):
            return subprocess.run(["bash", os.path.join(HERE, "owner-log.sh"), *args], capture_output=True, text=True, env=env)
        self.assertEqual(run("a", "sign-in", "Sign in to the shop dashboard", "x").returncode, 3, "not staged")
        self.assertEqual(run("a", "decision", ask, "x").returncode, 0)
        r = run("b", "decision", ask, "x"); self.assertEqual(r.returncode, 4); self.assertIn("already asked", r.stderr)
        self.assertEqual(run("answered", ask, "no: later this year").returncode, 0)
        self.assertIn("0 things", run("open").stdout); self.assertEqual(len(self.lines()), 1)


if __name__ == "__main__":
    unittest.main()
