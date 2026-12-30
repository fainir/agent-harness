<h1 align="center">agent-harness</h1>

<p align="center">
  <em>Say what you want in plain words. Your coding agent finishes it, checks it like a user would,<br>and asks you for one thing at a time.</em>
</p>

<p align="center">
  <a href="https://github.com/fainir/agent-harness/stargazers"><img src="https://img.shields.io/github/stars/fainir/agent-harness?style=flat&color=10b981" alt="GitHub stars"></a>
  <a href="https://github.com/fainir/agent-harness/actions/workflows/test.yml"><img src="https://github.com/fainir/agent-harness/actions/workflows/test.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex-0f172a" alt="Works with Claude Code and Codex">
</p>

Free skills, rules and hooks for Claude Code and Codex. A small fix stays a small fix. "Build X" or "finish it" also gets a spec, a browser test of every user flow, and repairs.

## Start

Say this to Claude Code or Codex:

```text
Install agent-harness from https://github.com/fainir/agent-harness.
Show me the dry run and wait for my OK.
```

Or install it yourself, on macOS or Linux with Git and Python 3:

```bash
git clone https://github.com/fainir/agent-harness ~/agent-harness
cd ~/agent-harness
./install.sh --dry-run   # lists everything it would change
./install.sh
```

Then open a new session in a project and type `finish it`, or name one bug. In Codex, run `/hooks` once to trust the hooks. `./install.sh --uninstall` removes its links, rules and hooks ([details](#install-in-detail)).

Only want a hook or two? [Claude Code hooks: examples to copy](docs/claude-code-hooks-examples.md). Away from the computer? [Approve Claude Code from your phone](docs/approve-claude-code-from-your-phone.md).

## A real run

<a href="https://fainir.github.io/invoicer-demo/"><img src="assets/invoicer-run.png" alt="Two screenshots from the agent's own tests of Invoicer: an invoice with its live preview on a computer, and the list of invoices on a phone"></a>

[Invoicer](https://fainir.github.io/invoicer-demo/) makes invoices in the browser. Claude Code built it in about two hours with an early version of these skills, on October 29, 2026. What it did besides writing the code:

| | |
|---|---|
| **7 user flows** | tested in a real browser, from the first invoice to a browser whose storage is full, each with notes and screenshots |
| **19 faults** | found by its own testers, fixed and tested again. One of them: a double click on Save stored the same invoice twice |
| **1 thing for the person** | make the repository public and turn on GitHub Pages, so that the site goes live |

You can read all of it: [the ledger with every flow and fault](https://github.com/fainir/invoicer-demo/blob/main/READINESS.md), [the test notes](https://github.com/fainir/invoicer-demo/tree/main/qa) and [each commit](https://github.com/fainir/invoicer-demo/commits/main).

## What it does

| You type | The agent acts as | It keeps |
|---|---|---|
| a question or a tiny edit | an engineer | nothing extra |
| "fix the login bug" | engineer + QA | the matching row, if a ledger exists |
| "build X", "make it production ready", "finish it" | the whole product team: spec, build, UX review, QA of every flow, release gates, deploy | `READINESS.md` |
| "start a company", "get customers", "make money with it" | the CEO: product, growth, sales, support, money, people | `COMPANY.md` |
| "build 50 products", "finish all my projects" | the portfolio head: a funnel with cheap validation and bounded parallel workers | `PORTFOLIO.md` |
| a step that needs a person | the hiring manager: brief, post, screen, milestones, review | `hires/` |

- **Done means verified.** Every row in a ledger needs evidence: a test, a screenshot at phone and desktop width, a URL check. A Stop hook (`done-check.py`) checks whether your last request looks finished and, if not, sends the agent back once.
- **One owner action at a time.** `OWNER.md` holds standing approvals (money caps, accounts, channels, decisions the agent makes alone). Inside them the agent acts; outside them it asks for one step, highlighted as the last line of the answer: **NEEDS YOU: Stripe - create the account. It turns on checkout.** Moving money, signing, identity and new third-party accounts are always yours.
- **It keeps running.** A session that runs a company or product registers it (`focus.sh`), and a Stop hook (`continue-ledger.sh`) sends it back to the next open row after any side request, until only owner or waiting rows remain; a guard lets it stop when it makes no progress. Between chats, `run-company/scripts/schedule.sh` installs a background job (launchd on macOS, cron on Linux) that runs `continue` every hour or few hours with no chat or app open.
- **It improves itself, at two levels.** Each project keeps its own lessons in its `AGENTS.md` (`project-note.sh`), so the next run there starts smarter; lessons that recur across projects are promoted into the shared skills.
- **Self-review loop.** Every friction and every owner ask is logged. A weekly review (`learn` skill) follows the propose, probe, compose loop of [Harness²](https://arxiv.org/abs/2610.14224): it picks one recurring cause, proposes up to two fixes, runs the current harness and the candidate side by side on the same real task in offline copies (`probe.sh`, judged blind), and adopts, merges or keeps the base. Kept changes form an experience library (`applied.md`) that later reviews reuse; a change stays only if verified rows hold and owner asks per run go down.
- **Short answers.** The closing message answers your last message and nothing else; a hook sizes it to what you wrote.

## Install in detail

`--dry-run` lists directories, skill links, rule files, hook settings and backups before making changes. Use `./install.sh --dry-run --tool codex` or `./install.sh --dry-run --tool claude` to see one tool's plan. Drop `--dry-run` to apply that plan. Run `./install.sh --help` for the full options.

At skill and hook link paths, the installer preserves existing files, directories and conflicting symlinks. Use `--replace-links` to explicitly replace conflicting symlinks. Run uninstall from the same checkout to restore their original targets, including relative and broken links. If you changed a path after installation, uninstall keeps your change and prints the saved target's location.

The installer links shared skills into `~/.agents/skills` and the selected tools' skill folders. It adds a marked block to their rules files and registers the hooks in their settings. If a rules or settings file is a symlink, the preview shows the target file to be edited. In Codex, run `/hooks` once to trust the hooks. Run `./install.sh --uninstall` to remove this installation's links, rules block and hook entries. A background schedule you set up is removed with `schedule.sh --remove <dir>`. If an older version already overwrote a link, recover its original target from your own backup.

Other agents: point them at `~/.agents/skills` and paste `rules/harness.md` into their `AGENTS.md` or system prompt.

### Test it before you install

With Bash, Git and Python 3, clone the project and run its [test suite](tests/test.sh) locally.
The tests feed sample replies to the Stop hook using a stand-in for the model.
Install and uninstall run in a temporary home directory.

```bash
trial_dir=$(mktemp -d) &&
  git clone --depth 1 https://github.com/fainir/agent-harness "$trial_dir/agent-harness" &&
  bash "$trial_dir/agent-harness/tests/test.sh"
```

A passing trial exits with status 0 and ends with a failure count of zero.
The trial checkout is available at `$trial_dir/agent-harness`.
After installing, [try a release note that fails its check](examples/release-notes-check.md). The exercise starts with a missing line, shows the failing command, then checks the agent’s edit. Run the same check for a second release in a fresh session.

### Background runs

Run background jobs in folders you trust. The company runner, portfolio workers and rehearsal script default to Claude Code’s standard permission mode or Codex’s workspace-write sandbox. Codex keeps its configured approval policy and its project and hook trust checks. The runners select a configured Codex `build` profile automatically. Git workspaces and standalone ledger folders both work.

Existing `CLAUDE_FLAGS` and `CODEX_FLAGS` settings still override the company and portfolio defaults. Review any flags already saved with a schedule before restarting it.

Run any step requiring a new approval in an interactive session. Run the offline suite to check the arguments passed to both clients before enabling a schedule. [Claude Code permissions](https://code.claude.com/docs/en/permissions) · [Codex automation permissions](https://learn.chatgpt.com/docs/non-interactive-mode#permissions-and-safety).

### Get help setting up one workflow

[Request a free setup review](https://aiyourwork.chat/services?utm_source=github&utm_medium=readme&utm_campaign=agent-harness-setup#implementation-request) for one repository and one workflow. Include the coding agent you use and adapt this example to your team. We agree on scope and price before any paid implementation.

```text
Update release notes
in one repository.
Run our docs check.
Report the command
and the result.
Try one update in a
disposable copy.
```

## Layout

- `skills/` - `ship`, `production-ready`, `product-spec`, `ux-ui-review`, `qa-flows`, `release-gates`, `owner-actions`, `run-company`, `portfolio`, `hire`, `learn`, `workspace`. Each is a `SKILL.md` plus scripts and templates.
- `docs/claude-code-hooks-examples.md` - [Claude Code hooks: examples to copy](docs/claude-code-hooks-examples.md), one by one and without installing anything else: a desktop notification, protected files, a question before `git push`, formatting after every edit, context at the start of a session, a log of the commands.
- `rules/harness.md` - the rules block the installer adds: size the job, finish it, the owner protocol, learning, writing.
- `hooks/` - `done-check.py` (Stop, Claude and Codex), `continue-ledger.sh` (Stop: keep a focused session on its next open row), `reply-budget.sh` (UserPromptSubmit), `owner-action-nudge.sh` (Stop, one owner action and a missing-schedule warning), `rules-reload.sh` (PostToolUse, Claude), `zsh-guard.sh` (PreToolUse on Bash, Claude: when the shell is zsh, blocks a variable named `path`, an unsplit `$VAR` list, an unquoted URL with `?` and an unquoted `--include=*` glob, with the fix).
- `tests/test.sh` - offline tests for every hook, the learn scripts and a full install and uninstall cycle in a throwaway home.

## Limits, honestly

- The agent is only as good as the model and the accounts it can reach. Payments, supplier and platform accounts, domains and anything legal stay owner actions.
- The done check calls a small model at the end of long turns; it fails open, so a broken judge never traps a session.
- Background runs use your CLI logins and spend model usage while they run. Pause one with `schedule.sh --remove <dir>`.

## Extras

### Read a Claude Code print capture

If a Stop hook asks for a follow-up, save the stream to retain earlier responses as well as the final result.

```bash
claude -p "Review this diff without editing it" --output-format stream-json --verbose > run.jsonl
python3 -I examples/claude-print-report.py run.jsonl
```

On Windows, the capture command runs in Command Prompt. Use `py -3 -I examples/claude-print-report.py run.jsonl` to read the file.

The example emits one JSON line per assistant text message marked with `parent_tool_use_id: null` and keeps result events intact, including their error status. It also accepts a saved JSON event array or single result. Earlier turns are available when they were captured.
[Claude Code print-mode output](https://code.claude.com/docs/en/headless#stream-responses) · [Main-conversation messages](https://code.claude.com/docs/en/headless#follow-subagent-messages).

### Save a release handoff

When a release spans sessions, keep the result, its evidence and one next check together.
After running the Verify skill, record what passed, where to see the proof and when to check again.

Try it in [the Launch notes sample](https://plainer.app/try?start=launch-notes) in Plainer, my notes and planning app. Open it as a guest, add one line such as “Checked the live pricing page on a phone. Review checkout in two days,” and reload. The edit stays in this browser.

Notes and planning are free. If you want a personal allowance for Plainer's built-in assistant, [compare Free and Pro](https://plainer.app/pricing/from-agent-harness). The 14-day Pro trial requires a card and renews unless you cancel.

### Check the security before strangers use it

If the thing you release is a website or an app, the [Vibe coding security checklist](https://betterloopai.com/vibe-coding-security-checklist?utm_source=github&utm_medium=readme&utm_campaign=agent-harness-checklist) has 20 checks for it: from outside like a stranger, with two test accounts, around the money and in the code. You get commands to copy and a prompt your agent can work through. It is a page of Betterloop, my website checker, and the commands need no account.

## Contributing

Run `bash tests/test.sh` before a pull request. Keep the harness small: `learn/scripts/size.sh` enforces a size budget, and a change that grows it must pay for itself.

MIT licensed.

---

### More open source by [Nir Feinstein](https://nirfeinste.in)

- [frugal](https://github.com/fainir/frugal) - your agent finds the cheaper honest way before it pays for anything
- [flipback](https://github.com/fainir/flipback) - an automatic `/goal` for every turn: sends Claude Code back when it stops early
- [recall](https://github.com/fainir/recall) - your Claude Code memory in every agent, over MCP
- [most-capable-agent-system-prompt](https://github.com/fainir/most-capable-agent-system-prompt) - the copy-paste prompt for a self-improving agent system
- [All projects](https://nirfeinste.in/#open-source)
