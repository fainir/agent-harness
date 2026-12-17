"""Exercise each background entry point without signing in or calling a model."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PROMPT = "--help"
CLIENT = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path

capture = Path(os.environ["HARNESS_TEST_CAPTURE"])
with (capture / (str(os.getpid()) + ".json")).open("w") as output:
    json.dump({"client": Path(sys.argv[0]).name, "arguments": sys.argv[1:]}, output)
print('{"result":"Offline fixture complete"}')
"""


class BackgroundRunnerTests(unittest.TestCase):
    def invoke(self, launcher, runner, in_git):
        with tempfile.TemporaryDirectory(prefix="harness-runner-test-") as temporary:
            root = Path(temporary)
            project = root / "project"
            company = project / "company"
            company.mkdir(parents=True)
            (project / "COMPANY.md").write_text("# Test company\n", encoding="utf-8")
            (project / "PORTFOLIO.md").write_text(
                "| P1 | Test company | company | growing |\n", encoding="utf-8"
            )
            candidate = root / "candidate.md"
            candidate.write_text("Keep a record of the check.\n", encoding="utf-8")
            capture = root / "capture"
            capture.mkdir()
            for client in ("claude", "codex"):
                binary = capture / client
                binary.write_text(CLIENT, encoding="utf-8")
                binary.chmod(0o700)
            environment = {
                **os.environ,
                "PATH": f"{capture}{os.pathsep}{os.environ['PATH']}",
                "HARNESS_TEST_CAPTURE": str(capture),
                "RUNNER": runner,
                "PROMPT": PROMPT,
                "FORCE": "1",
                "MAX_ACTIVE": "1",
                "STAGES": "growing",
                "BUSY_MIN": "0",
                "TIMEOUT": "15",
                "PROBE_TIMEOUT": "15",
                "LEARNINGS_DIR": str(root / "learnings"),
            }
            for key in (
                "CODEX_FLAGS", "CLAUDE_FLAGS", "PROBE_MODEL", "PROBE_KEEP",
                "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR",
            ):
                environment.pop(key, None)
            if in_git:
                subprocess.run(["git", "init", "-q", str(project)], env=environment, check=True)
            scripts = {
                "company": ("run-company/scripts/run.sh", (project,)),
                "portfolio": ("portfolio/scripts/tick.sh", (project,)),
                "probe": ("learn/scripts/probe.sh", (project, PROMPT, candidate)),
            }
            script, arguments = scripts[launcher]
            completed = subprocess.run(
                ["bash", str(ROOT / "skills" / script), *map(str, arguments)],
                env=environment,
                text=True,
                capture_output=True,
                timeout=25,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            calls = [json.loads(path.read_text(encoding="utf-8")) for path in capture.glob("*.json")]
            self.assertEqual(len(calls), 2 if launcher == "probe" else 1)
            return calls

    def test_all_default_launchers(self):
        for launcher in ("company", "portfolio", "probe"):
            for runner in ("claude", "codex"):
                for in_git in (True, False):
                    with self.subTest(launcher=launcher, runner=runner, in_git=in_git):
                        for call in self.invoke(launcher, runner, in_git):
                            self.assertEqual(call["client"], runner)
                            self.assert_arguments(launcher, runner, call["arguments"], in_git)

    def assert_arguments(self, launcher, runner, arguments, in_git):
        options = arguments[1:-2]
        if runner == "codex":
            self.assertEqual(arguments[0], "exec")
            expected = ["--sandbox", "workspace-write"]
            profile_root = Path(os.environ.get("CODEX_HOME") or (Path.home() / ".codex"))
            if (profile_root / "build.config.toml").is_file():
                expected += ["--profile", "build"]
            if not in_git:
                expected += ["--skip-git-repo-check"]
            if launcher == "probe":
                self.assertEqual(options[-2], "-C")
                options = options[:-2]
            self.assertEqual(options, expected)
        else:
            self.assertEqual(arguments[0], "-p")
            expected = ["--permission-mode", "default"]
            if launcher in ("company", "probe"):
                expected += ["--no-session-persistence"]
            if launcher == "probe":
                expected += ["--output-format", "json"]
                if len(options) > len(expected):
                    expected += ["--append-system-prompt", "Keep a record of the check."]
            self.assertEqual(options, expected)
        # Even a prompt starting with dashes must remain prompt data.
        self.assertEqual(arguments[-2], "--", arguments)
        self.assertTrue(arguments[-1].endswith(PROMPT), arguments)


if __name__ == "__main__":
    unittest.main()
