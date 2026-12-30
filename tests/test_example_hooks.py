import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parent.parent
HOOKS = ROOT / "examples" / "claude-code-hooks"
PAGE = ROOT / "docs" / "claude-code-hooks-examples.md"


@unittest.skipUnless(shutil.which("jq"), "the example hooks need jq")
class ExampleHooksTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.project = self.home / "shop"
        (self.home / ".claude").mkdir()
        (self.home / "bin").mkdir()
        (self.project / "migrations").mkdir(parents=True)
        (self.project / "migrations" / "001.sql").write_text("create table a;\n")
        (self.project / "plan.md").write_text("- [x] old\n- [ ] first\n- [ ] second\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                 "commit", "-q", "--no-verify", "-m", "first commit")

    def git(self, *arguments):
        subprocess.run(["git", *arguments], cwd=self.project, check=True, capture_output=True, timeout=20)

    def run_hook(self, name, payload):
        text = payload if isinstance(payload, str) else json.dumps(payload)
        environment = {**os.environ, "HOME": str(self.home), "CLAUDE_PROJECT_DIR": str(self.project),
                       "PATH": f"{self.home / 'bin'}:{os.environ['PATH']}"}
        return subprocess.run([str(HOOKS / name)], input=text, encoding="utf-8", capture_output=True,
                              cwd=self.project, env=environment, timeout=20)

    def stub(self, name):
        program = self.home / "bin" / name
        program.write_text(f'#!/bin/bash\nprintf "%s\\n" "$@" > "{self.home}/{name}.txt"\n')
        program.chmod(0o755)
        return self.home / f"{name}.txt"

    def edit(self, path):
        return {"tool_name": "Edit", "tool_input": {"file_path": str(self.project / path)}}

    def test_protects_secrets_lockfiles_and_migrations_in_git(self):
        for path in (".env", ".env.local", "package-lock.json", "yarn.lock", "sub/uv.lock", "go.sum", "migrations/001.sql"):
            with self.subTest(path=path):
                result = self.run_hook("protect-files.sh", self.edit(path))
                self.assertEqual(result.returncode, 2)
                self.assertIn(path, result.stderr)

    def test_lets_other_files_and_new_migrations_pass(self):
        (self.project / "migrations" / "002.sql").write_text("create table b;\n")
        for path in ("src/app.py", "src/lock.py", ".env.example", "migrations/002.sql", "environment.md"):
            with self.subTest(path=path):
                self.assertEqual(self.run_hook("protect-files.sh", self.edit(path)).returncode, 0)

    def test_asks_before_something_leaves_the_computer(self):
        for command in ("git push", "npm test && git push origin main", "npm test\ngit push", "npm publish --access public"):
            with self.subTest(command=command):
                result = self.run_hook("ask-first.sh", {"tool_name": "Bash", "tool_input": {"command": command}})
                self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_does_not_ask_for_other_commands(self):
        for command in ("ls", "git status", "git pushx", "npm publisher"):
            with self.subTest(command=command):
                result = self.run_hook("ask-first.sh", {"tool_name": "Bash", "tool_input": {"command": command}})
                self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_guards_stop_when_the_input_cannot_be_read(self):
        for name in ("protect-files.sh", "ask-first.sh"):
            with self.subTest(name=name):
                self.assertEqual(self.run_hook(name, "not json").returncode, 2)

    def test_session_context_names_branch_commit_and_open_tasks(self):
        text = self.run_hook("session-context.sh", {}).stdout
        for part in ("Branch: main", "first commit", "- [ ] first", "- [ ] second"):
            self.assertIn(part, text)
        self.assertNotIn("old", text)

    def test_command_log_has_one_private_line_per_command(self):
        for command in ("npm test\ngit push", 'echo "a"'):
            self.assertEqual(self.run_hook("log-commands.sh", {"tool_input": {"command": command}}).returncode, 0)
        log = self.home / ".claude" / "command-log.txt"
        lines = log.read_text().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].endswith("shop  npm test ; git push"), lines[0])
        self.assertEqual(stat.S_IMODE(log.stat().st_mode), 0o600)

    def test_formats_the_changed_file_and_ignores_a_missing_one(self):
        called = self.stub("gofmt")
        (self.project / "a.go").write_text("package a\n")
        self.assertEqual(self.run_hook("format.sh", self.edit("a.go")).returncode, 0)
        self.assertEqual(called.read_text().splitlines(), ["-w", str(self.project / "a.go")])
        self.assertEqual(self.run_hook("format.sh", self.edit("gone.go")).returncode, 0)

    def test_notification_carries_message_and_project(self):
        mac, linux = self.stub("osascript"), self.stub("notify-send")
        self.assertEqual(self.run_hook("notify.sh", {"message": 'May I run "ls"?'}).returncode, 0)
        sent = (mac if mac.exists() else linux).read_text()
        self.assertIn('May I run "ls"?', sent)
        self.assertIn("Claude Code: shop", sent)

    def test_settings_name_every_script_and_nothing_else(self):
        settings = json.loads((HOOKS / "settings.json").read_text())
        commands = [hook["command"] for groups in settings["hooks"].values() for group in groups for hook in group["hooks"]]
        self.assertEqual({Path(command.strip('"')).name for command in commands},
                         {path.name for path in HOOKS.glob("*.sh")})

    def test_command_log_gets_commands_that_worked_and_that_failed(self):
        settings = json.loads((HOOKS / "settings.json").read_text())["hooks"]
        for event in ("PostToolUse", "PostToolUseFailure"):
            with self.subTest(event=event):
                bash = [group for group in settings[event] if group["matcher"] == "Bash"]
                self.assertIn("log-commands.sh", json.dumps(bash))

    def test_page_shows_the_files_as_they_are(self):
        page = PAGE.read_text()
        for path in HOOKS.iterdir():
            with self.subTest(path=path.name):
                self.assertIn(f"\n{path.read_text().rstrip()}\n```", page)


if __name__ == "__main__":
    unittest.main()
