# Claude Code hooks: examples to copy

A hook is a command of yours that Claude Code runs at a fixed moment: before it uses a tool, after it changed a file, when it needs you, when it wants to stop. An instruction in `CLAUDE.md` is a request. A hook always runs.

| Example | Event | What you get |
|---|---|---|
| [Notification](#1-notification-when-claude-needs-you) | `Notification` | A message on your desktop when Claude waits for you |
| [Protected files](#2-protect-files-from-changes) | `PreToolUse` | No changes to `.env`, lockfiles and old migrations |
| [Ask first](#3-ask-before-git-push-and-npm-publish) | `PreToolUse` | A question before `git push`, `npm publish` and the like |
| [Format](#4-format-code-after-every-edit) | `PostToolUse` | Every changed file is formatted at once |
| [Session start](#5-session-start-tell-claude-where-the-work-stands) | `SessionStart` | Claude knows the branch, the last commits and the open tasks |
| [Command log](#6-keep-a-list-of-the-commands) | `PostToolUse`, `PostToolUseFailure` | A list of every command that Claude ran, also those that failed |

Two bigger ones are at the end: [do not stop before the tests pass](#7-do-not-stop-before-the-tests-pass) and [stop shell mistakes before they happen](#8-stop-shell-mistakes-before-they-happen). One has its own page: [approve Claude Code from your phone](approve-claude-code-from-your-phone.md).

## Install

In the root of your project, with [jq](https://jqlang.org/download/) installed:

```bash
mkdir -p .claude/hooks && cd .claude/hooks
for f in notify protect-files ask-first format session-context log-commands; do
  curl -fsSLO "https://raw.githubusercontent.com/fainir/agent-harness/main/examples/claude-code-hooks/$f.sh"
done
chmod +x *.sh && cd ../..
```

Then put this into `.claude/settings.json`. Leave out what you do not want. If the file has a `hooks` part already, add the entries to it.

```json
{
  "hooks": {
    "Notification": [
      { "hooks": [{ "type": "command", "command": "\"${CLAUDE_PROJECT_DIR}/.claude/hooks/notify.sh\"" }] }
    ],
    "PreToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [{ "type": "command", "command": "\"${CLAUDE_PROJECT_DIR}/.claude/hooks/protect-files.sh\"" }]
      },
      {
        "matcher": "Bash",
        "hooks": [{ "type": "command", "command": "\"${CLAUDE_PROJECT_DIR}/.claude/hooks/ask-first.sh\"" }]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [{ "type": "command", "command": "\"${CLAUDE_PROJECT_DIR}/.claude/hooks/format.sh\"" }]
      },
      {
        "matcher": "Bash",
        "hooks": [{ "type": "command", "command": "\"${CLAUDE_PROJECT_DIR}/.claude/hooks/log-commands.sh\"" }]
      }
    ],
    "PostToolUseFailure": [
      {
        "matcher": "Bash",
        "hooks": [{ "type": "command", "command": "\"${CLAUDE_PROJECT_DIR}/.claude/hooks/log-commands.sh\"" }]
      }
    ],
    "SessionStart": [
      { "hooks": [{ "type": "command", "command": "\"${CLAUDE_PROJECT_DIR}/.claude/hooks/session-context.sh\"" }] }
    ]
  }
}
```

Type `/hooks` in Claude Code to see that they are there. For all your projects: put the scripts into `~/.claude/hooks`, the settings into `~/.claude/settings.json`, and write each path like this: `"\"$HOME/.claude/hooks/notify.sh\""`. A `~` does not work there, because it stands inside quotes.

## 1. Notification when Claude needs you

```bash
#!/bin/bash
# Notification hook: a message on the desktop when Claude needs you.
message=$(jq -r '.message // "Claude Code needs you"')
title="Claude Code: $(basename "$CLAUDE_PROJECT_DIR")"
if [ "$(uname -s)" = "Darwin" ]; then
  osascript -e 'on run argv' \
    -e 'display notification (item 1 of argv) with title (item 2 of argv) sound name "Glass"' \
    -e 'end run' "$message" "$title"
else
  notify-send "$title" "$message"
fi
```

It fires when Claude asks for a permission, and about a minute after it has finished. In a terminal it only fires if you have not typed for a few seconds, so do not test it by looking at the window.

**Nothing appears on a Mac?** The message comes from Script Editor. Run `osascript -e 'display notification "test"'` once, then allow notifications for Script Editor in System Settings.

**On Windows** use this command in place of the script. It opens a small window:

```json
"command": "powershell.exe -Command \"[System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms'); [System.Windows.Forms.MessageBox]::Show('Claude Code needs you', 'Claude Code')\""
```

## 2. Protect files from changes

```bash
#!/bin/bash
# PreToolUse hook for Edit|Write: some files are not for Claude to change.
file=$(jq -r '.tool_input.file_path // empty') || exit 2
why=""
case "$file" in
  */.env.example) ;;
  */.env|*/.env.*) why="it holds secrets. Say which line has to change and why." ;;
  */package-lock.json|*/pnpm-lock.yaml|*/go.sum|*.lock) why="a package manager writes it. Run its command instead." ;;
  */migrations/*)
    # A migration that is already in git may have run somewhere. A new one is fine.
    git -C "$(dirname "$file")" ls-files --error-unmatch "$file" >/dev/null 2>&1 &&
      why="this migration is already in git. Add a new one instead." ;;
esac
[ -z "$why" ] && exit 0
echo "Do not edit $file: $why" >&2
exit 2
```

Exit code 2 stops the edit, and what the script writes to stderr is what Claude reads. So say what to do instead, or it tries the same thing in another way.

## 3. Ask before git push and npm publish

```bash
#!/bin/bash
# PreToolUse hook for Bash: ask the person before something leaves this computer.
command=$(jq -r '.tool_input.command // empty') || exit 2
pattern='(^|[;&|[:space:]])(git push|npm publish|docker push|terraform apply|kubectl apply|gh release create)([[:space:]]|$)'
if [[ "$command" =~ $pattern ]]; then
  jq -n --arg what "${BASH_REMATCH[2]}" '{hookSpecificOutput: {
    hookEventName: "PreToolUse",
    permissionDecision: "ask",
    permissionDecisionReason: ("\($what) can be seen by others")
  }}'
fi
```

This one does not forbid anything. With `"ask"`, Claude Code shows you the command and waits for your yes, also when you have allowed all Bash commands. In a run without a person (`claude -p`) the command is refused.

It reads text, so it is a help and not a lock: `git -C other-folder push` goes past it. What must never happen belongs into a branch protection or into the [permission rules](https://code.claude.com/docs/en/permissions).

## 4. Format code after every edit

```bash
#!/bin/bash
# PostToolUse hook for Edit|Write: format the file that Claude has just changed.
file=$(jq -r '.tool_input.file_path // empty')
[ -f "$file" ] || exit 0
cd "$CLAUDE_PROJECT_DIR" || exit 0
case "$file" in
  *.js|*.jsx|*.ts|*.tsx|*.css|*.html) npx --no-install prettier --write "$file" ;;
  *.py) uv run --no-sync ruff format "$file" ;;
  *.go) gofmt -w "$file" ;;
esac >/dev/null
```

The formatter has to be in the project already, the script installs nothing. When the new code has a syntax error, `prettier`, `ruff` and `gofmt` end with exit code 2. Claude reads their message then and can repair it. The edit itself stays, a `PostToolUse` hook cannot undo it.

## 5. Session start: tell Claude where the work stands

```bash
#!/bin/bash
# SessionStart hook: tell Claude in a few lines where the work stands.
cd "$CLAUDE_PROJECT_DIR" || exit 0
git rev-parse --git-dir >/dev/null 2>&1 || exit 0
echo "Branch: $(git branch --show-current)"
echo "Files changed and not committed: $(git status --porcelain | wc -l | tr -d ' ')"
echo "Last commits:"
git log --oneline -3 2>/dev/null
if [ -f plan.md ] && grep -q '^- \[ \]' plan.md; then
  echo "Next open tasks in plan.md:"
  grep -m 3 '^- \[ \]' plan.md
fi
exit 0
```

At the start of a session, what the script prints goes into Claude's context. Keep it short, because you pay for it in every session. It also runs after the context was compacted, which is when Claude needs it most. For rules that never change, use `CLAUDE.md`.

## 6. Keep a list of the commands

```bash
#!/bin/bash
# PostToolUse and PostToolUseFailure hook for Bash: keep a list of the commands Claude ran.
# Only you can read the file.
umask 077
jq -r --arg when "$(date '+%Y-%m-%d %H:%M')" --arg project "$(basename "$CLAUDE_PROJECT_DIR")" \
  '"\($when)  \($project)  \(.tool_input.command | gsub("\n"; " ; "))"' >> "$HOME/.claude/command-log.txt"
```

Commands can contain passwords. That is why the file can only be read by you. Do not put it into the repository.

The settings name this script twice, because `PostToolUse` runs only after a command that worked. One that failed comes in through `PostToolUseFailure`.

## 7. Do not stop before the tests pass

A `Stop` hook runs when Claude wants to end its turn, and can send it back to work. It needs a way out, or it runs in circles. A tested example with that way out: [Claude Code stop hook](https://github.com/fainir/flipback/blob/main/docs/claude-code-stop-hook.md).

## 8. Stop shell mistakes before they happen

[`zsh-guard.sh`](../hooks/zsh-guard.sh) from this repository looks at a Bash command before it runs. When the shell is zsh, as on every Mac, it catches what agents keep getting wrong there: a variable named `path`, a web address with `?` and no quotes, a list in `$VAR` that is not split. Claude gets the reason and the fix, not a strange error.

## Which events are there?

These are the ones you need most. The [full list](https://code.claude.com/docs/en/hooks#hook-lifecycle) has more than thirty.

| Event | When | Can it stop something? |
|---|---|---|
| `SessionStart` | A session begins, goes on, or was compacted | No |
| `UserPromptSubmit` | You sent a message | Yes, the message |
| `PreToolUse` | Before a tool runs | Yes, the tool |
| `PermissionRequest` | Claude Code is about to ask you for a permission | It can answer for you |
| `PostToolUse` | After a tool ran without an error | No, but Claude reads the message |
| `PostToolUseFailure` | After a tool failed | No, but Claude reads the message |
| `Notification` | Claude Code wants your attention | No |
| `Stop` | Claude wants to end its turn | Yes, it goes on working |
| `SubagentStop` | A subagent wants to end | Yes |
| `PreCompact` | Before the conversation is compacted | Yes |
| `SessionEnd` | The session ends | No |

`matcher` narrows an event down: a tool name for `PreToolUse` and `PostToolUse`, such as `Bash` or `Edit|Write`. Capital letters count.

## Hook, skill or CLAUDE.md?

| You want | Use |
|---|---|
| Something happens every time, whatever the model thinks | A hook |
| Claude knows a fact or a rule in every session | `CLAUDE.md` |
| Claude can do a longer task your way when it comes up | A skill |

## My hook does not run

1. Type `/hooks`. If it is not in the list, the settings file is not valid JSON (no comments, no comma after the last entry) or in the wrong place.
2. Is the script executable? `chmod +x .claude/hooks/*.sh`
3. `matcher` must be the exact tool name. `bash` does not match, `Bash` does.
4. In a session you type in, no hook from a settings file runs until you have said that you trust the folder. `claude -p` never asks and runs them right away, so look at the hooks of a strange repository before you use it there.
5. Run it by hand, with the input that Claude Code would send:

```bash
echo '{"tool_name":"Bash","tool_input":{"command":"git push"}}' | .claude/hooks/ask-first.sh; echo "exit code: $?"
```

**It prints JSON, and nothing happens?** Something else was printed before it, often by your shell profile. Or a field is in the wrong place: `permissionDecision` belongs inside `hookSpecificOutput`.

**Exit code 1 stops nothing.** To stop something, exit with 2, or print a decision as JSON and exit with 0. Any other number counts as a fault in the hook, and Claude goes on. (Only when the hook has printed a valid decision as JSON, the decision counts and the number does not.)

## Do they work in Codex?

Codex has hooks with the same names and nearly the same format, in `~/.codex/hooks.json` or `.codex/hooks.json`. Type `/hooks` there once, because Codex runs a hook only after you trust it. Four things are different:

- An edit arrives as `apply_patch` with the patch as text, not with a `file_path`. Examples 2 and 4 have to read the patch.
- `"ask"` is not supported. Use `"deny"` or exit code 2.
- `CLAUDE_PROJECT_DIR` is not set. A hook starts in the folder of the session, so use `$PWD`.
- There is no `Notification` event. Codex has [a setting for it](https://learn.chatgpt.com/docs/config-file/config-reference), `notify` in `config.toml`.

---

Examples 2 to 6 ran in Claude Code 2.1.358 on December 30, 2026, on a Mac, and are part of [this repository's tests](../tests/test_example_hooks.py). The rest was checked against the documentation of [Claude Code](https://code.claude.com/docs/en/hooks) and [Codex](https://learn.chatgpt.com/docs/hooks). Something is outdated? [Open an issue](https://github.com/fainir/agent-harness/issues/new).

The hooks are examples to build on. If you want the set that sends an agent back until a task is really done, with skills for building and testing a product, that is [the rest of this repository](../README.md).
