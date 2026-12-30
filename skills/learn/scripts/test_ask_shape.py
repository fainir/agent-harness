#!/usr/bin/env python3
"""Tests for ask_shape.py. Run: python3 -B test_ask_shape.py"""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ask_shape

try:
    import mine
except ImportError:  # the transcript miner is not installed everywhere
    mine = None

ASK = "**NEEDS YOU: Stripe - create the account. It turns on checkout.**"


class Shape(unittest.TestCase):
    def test_highlighted_only_when_bold_single_and_last(self):
        for text in ("Built and live.\n\n" + ASK, "Done.\n**NEEDS YOU (1 of 3): GitHub - press Merge.**\n", "Done.\n\n**NEEDS YOU: Publish the 12 listings now for $6?**"):
            self.assertEqual(ask_shape.shape(text), "highlighted", text)
        for text in ("Built.\nNEEDS YOU: Stripe - create the account.", ASK + "\n\nNext: the pricing page.", ASK + "\n" + ASK, "Built.\nShould I publish it?", "Built.\n**Publish it now?**"):
            self.assertEqual(ask_shape.shape(text), "loose", text)

    def test_nothing_asked(self):
        for text in ("Fixed. All 12 tests pass.", "Fixed.\n\n**NEEDS YOU: nothing.**", "NEEDS YOU: no new action.", "", "You asked: is it live? Yes, since 10:02."):
            self.assertEqual(ask_shape.shape(text), "none", text)

    @unittest.skipUnless(mine, "no transcript miner here")
    def test_the_miner_still_counts_the_new_line(self):
        self.assertTrue(mine.owner_ask("Built.\n\n" + ASK).startswith("NEEDS YOU: Stripe"))
        self.assertEqual(mine.owner_ask("Built.\n\n**NEEDS YOU: nothing.**"), "")

    def test_reads_the_last_answer_of_each_turn_in_both_formats(self):
        ts = "2026-12-30T10:00:00Z"
        claude = [{"type": "user", "timestamp": ts, "message": {"content": "go"}}, {"type": "assistant", "timestamp": ts, "message": {"content": [{"type": "text", "text": "Looking."}]}},
                  {"type": "user", "timestamp": ts, "message": {"content": [{"type": "tool_result", "content": "x"}]}}, {"type": "assistant", "timestamp": ts, "message": {"content": [{"type": "text", "text": ASK}]}},
                  {"type": "user", "timestamp": ts, "message": {"content": "ok"}}, {"type": "assistant", "timestamp": ts, "message": {"content": [{"type": "text", "text": "Done."}]}}]
        codex = [{"type": "response_item", "timestamp": ts, "payload": {"type": "message", "role": r, "content": [{"type": "output_text", "text": t}]}} for r, t in (("user", "go"), ("assistant", "Working."), ("assistant", ASK))]
        with tempfile.TemporaryDirectory() as d:
            judge = [{"type": "response_item", "timestamp": ts, "payload": {"type": "message", "role": r, "content": t}} for r, t in (("user", "You are a done-check judge for a coding agent."), ("assistant", "CONTINUE: add one NEEDS YOU line"))]
            for tool, rows, want in (("claude", claude, [ASK, "Done."]), ("codex", codex, [ASK]), ("codex", judge, [])):
                p = os.path.join(d, tool)
                with open(p, "w") as fh:
                    fh.write("\n".join(json.dumps(r) for r in rows))
                self.assertEqual(list(ask_shape.finals(p, tool, "2026-12-30")), want)
                self.assertEqual(list(ask_shape.finals(p, tool, "2026-12-31")), [])


if __name__ == "__main__":
    unittest.main()
