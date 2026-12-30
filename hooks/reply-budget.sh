#!/usr/bin/env bash
# UserPromptSubmit hook (Claude Code and Codex): one line of context that sizes the closing message to the user's
# message, then the harness changes this session has not heard (harness-notice.py) and its project's plan (plan-status.py).
# Only the person's own words count: reminders, notifications and pasted blocks inside the prompt do not (2026-12-29: a
# task notification was announced as "the user wrote 876 words"). One Python process runs all three, because each start
# costs seconds on a loaded Mac. Reads the payload on stdin; never blocks (exit 0).
set -uo pipefail
python3 -I /dev/fd/3 "$(cd "$(dirname "$0")" && pwd)" 3<<'PY' 2>/dev/null || echo "Reply budget: close with at most 8 lines that answer the user's last message, in the chat as short sentences or bullets."
import io, json, os, re, runpy, sys

raw = sys.stdin.read()
try:
    prompt = str(json.loads(raw).get("prompt") or "")
except Exception:
    prompt = ""
ASK = ("Do everything alone; decide what is free, reversible or part of the request and say it in the result. Only if one step truly needs them, "
       "highlight it as the very last line, in bold, with nothing after it: **NEEDS YOU: <where> - <the one thing to tap, type or answer>** (a question "
       "to them is that same line). Nothing needed: no such line.")
AUTO = r"system-reminder|task-notification|ci-monitor-event|side-sessions-event|environment_context|local-command-[a-z]+"
own = re.sub(r"<(%s)\b[^>]*>.*?</\1>" % AUTO, " ", prompt, flags=re.S)
own = re.sub(r"<pasted_content\b[^>]*>.*?</pasted_content[^>]*>", " ", own, flags=re.S)
event = own.lstrip().startswith("[SYSTEM NOTIFICATION") or (bool(prompt.strip()) and not own.strip() and "<pasted_content" not in prompt)
words = len(own.split())
if event:
    print("Reply budget: this is an automatic event, not a message from the user. Go on with what they asked for. If it changes nothing for them, "
          "say so in one line; if their request is now finished, close with at most 8 lines: the result and its evidence. " + ASK)
else:
    lines = 4 if words <= 15 else 8 if words <= 60 else 10
    print("Reply budget: the user wrote %d words; close with at most %d lines that answer this message and nothing else (a question gets 1 to 3 "
          "sentences; a task gets the result and its evidence). Start with the answer or result, in their language and in words they "
          "use; leave out commit hashes, IDs, file paths and process talk unless they asked. Say it in the chat as short sentences or bullets, "
          "never send the owner to a file for the answer. %s" % (words, lines, ASK))
    if words <= 6 and re.search(r"\b(continue|go on|keep going)\b|תמשיך|תמשיכי", own, re.I):
        print("They want progress, not a status: take the next open item of this work now and finish it. If every item waits on someone else, do the "
              "most useful improvement inside the same request instead of repeating the waiting list.")
sys.stdout.flush()
for script, args in (("harness-notice.py", []), ("plan-status.py", ["prompt"])):
    path = os.path.join(sys.argv[1], script)
    if os.path.isfile(path):
        sys.stdin, keep = io.StringIO(raw), sys.argv
        sys.argv = [path] + args
        try:
            runpy.run_path(path, run_name="__main__")
        except BaseException:  # a broken helper never breaks the prompt
            pass
        sys.argv = keep
        sys.stdout.flush()
PY
exit 0
