# Approve Claude Code from your phone

Claude Code asks for permission, and the work stops until somebody answers. That answer can come from a phone. There are three ways:

| | You see on the phone | It works with | You need |
|---|---|---|---|
| [Remote Control](#1-remote-control-and-the-claude-app) | A push message, the question in the Claude app | A Claude plan: Pro, Max, Ultra, Team or Enterprise. No API key | The Claude app |
| [Telegram, Discord or iMessage](#2-telegram-discord-or-imessage) | A message in a chat | A Claude plan or a Console API key. Not Bedrock, Google or Foundry | [Bun](https://bun.sh). For Telegram and Discord a bot of your own |
| [A hook](#3-a-hook-that-asks-somebody) | The whole command, with Approve and Reject | Any sign-in, also scripts with `claude -p` | jq, curl and a service that asks |

You have a Claude plan and you are the one who decides? Take the first. The hook is for an API key at another provider, for scripts, and for when somebody else should be able to decide too.

## First: what should still ask you?

Unless you chose another mode, Claude Code now starts in auto mode, in the terminal and in VS Code. Most things then run without a question, and a second model checks the riskier ones. What is left for a person are the few things that you want to see every time. Name them in `.claude/settings.json`:

```json
{
  "permissions": {
    "ask": ["Bash(git push *)", "Bash(npm publish *)"]
  }
}
```

These two ask in auto mode too, the rest runs on. A rule matches the command as it is written: `git -C . push` is not caught. In manual mode (`Shift+Tab` changes the mode) Claude Code asks before most changes and commands.

## 1. Remote Control and the Claude app

1. Install the Claude app, allow it to send notifications, and sign in with the account that you use for Claude Code. `/mobile` shows a QR code for the right store.
2. In your session, type `/remote-control` and accept.
3. Type `/config` and turn on **Push when actions required**.
4. On the phone, the session is in the app under **Code**. A permission question comes as a push message.

Good to know:

- Your computer does the work, so it has to stay on and awake. A MacBook sleeps when you close it: [how to keep it awake](https://github.com/fainir/mac-keepawake) (also ours).
- While you type at the computer, no push is sent.
- `/config` says **No mobile registered**? Open the Claude app on the phone once.
- On Team and Enterprise plans, an owner has to switch it on first.
- While you are connected, the conversation is stored on Anthropic's servers, so that both devices show the same.

[Remote Control in the documentation](https://code.claude.com/docs/en/remote-control)

## 2. Telegram, Discord or iMessage

Anthropic has plugins that connect a chat to your session, as a preview. With Telegram:

1. Write `/newbot` to [@BotFather](https://t.me/BotFather) and copy the token.
2. In Claude Code: `/plugin install telegram@claude-plugins-official`, then `/telegram:configure YOUR_TOKEN`.
3. Leave Claude Code and start it again with `claude --channels plugin:telegram@claude-plugins-official`. Then type `/mcp reconnect plugin:telegram:telegram`.
4. Write anything to your bot. It answers with a code. In Claude Code: `/telegram:access pair CODE`, then `/telegram:access policy allowlist`.

A permission question now arrives with the name of the tool and three buttons: **See more**, **Allow** and **Deny**. Tap See more first. Only then do you see the command.

Discord asks in the same way, but its setup is different. iMessage needs a Mac and no bot. It asks only you, in your chat with yourself, and you answer `yes` or `no` with the short code from the message. [The steps for both](https://code.claude.com/docs/en/channels).

Good to know:

- The question stays open at the computer too. The first answer counts.
- Start with `--channels` every time, otherwise the chat is silent.
- Everybody on your Telegram or Discord list can say yes. Add only people that you would let sit at your computer.
- On Team and Enterprise plans, an owner has to allow channels first.

## 3. A hook that asks somebody

`PermissionRequest` is the moment when Claude Code is about to ask. A [hook](claude-code-hooks-examples.md) can give the answer in its place, and this one gets it from a person. It asks through [Human in da Loop](https://www.humanindaloopai.com/human-approval-api.html). We make it, and it is free.

1. [Create an organisation](https://www.humanindaloopai.com/signup.html), no card needed. You get two secrets, and both are shown only once: a key for the agent and a login for yourself. The key can only ask. To answer, you need the login.

2. In your project, get the script. You need `jq` and `curl`.

```bash
mkdir -p .claude/hooks
curl -fsSL -o .claude/hooks/ask-on-phone.sh https://raw.githubusercontent.com/fainir/agent-harness/main/examples/approve-from-your-phone/ask-on-phone.sh
chmod +x .claude/hooks/ask-on-phone.sh
```

This is what it does:

```bash
#!/bin/bash
# PermissionRequest hook: ask a person on their phone, then allow or deny.
# Needs HITL_API_KEY. No key, no network, no answer, or a text that is too long to show
# in full: this script decides nothing, and Claude Code asks as usual.
[ -n "$HITL_API_KEY" ] || exit 0
question=$(jq -c '
  select(.tool_name | test("^(AskUserQuestion|ExitPlanMode)$") | not)
  | (.tool_input | to_entries | map("\(.key): \(.value | tostring)") | join("\n")) as $all
  | select(($all | length) <= 15000)
  | (.tool_input | .command // .file_path // .url // .query // . | tostring | gsub("^\\s+|\\s+$"; "")) as $what
  | ($what | split("\n")[0] // "" | .[0:100]) as $start
  | {
    type: "approval", agent_name: "claude-code", agent_session: .session_id,
    title: "\(.tool_name): \($start)\(if $start == $what then "" else " ... (more below)" end)",
    body: "\(.tool_name) in \(.cwd)\n\n\($all)",
    wait_ms: 540000, ttl_ms: 540000, force_human: true
  }')
[ -n "$question" ] || exit 0
answer=$(curl -fsS -m 560 "${HITL_URL:-https://www.humanindaloopai.com}/v1/requests" \
  -H @<(printf 'Authorization: Bearer %s' "$HITL_API_KEY") -H "Content-Type: application/json" \
  --data-binary @- <<< "$question") || exit 0
jq -c 'select(.outcome == "answered") | {hookSpecificOutput: {
  hookEventName: "PermissionRequest",
  decision: (if .answer.approved == true then {behavior: "allow"}
    else {behavior: "deny", message: "Denied by a person. \(.answer.reason // .answer.notes // "")"} end)
}}' <<< "$answer"
```

3. Put this into `.claude/settings.json`, together with the rules from above:

```json
{
  "permissions": {
    "ask": ["Bash(git push *)", "Bash(npm publish *)"]
  },
  "hooks": {
    "PermissionRequest": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "\"${CLAUDE_PROJECT_DIR}/.claude/hooks/ask-on-phone.sh\"",
            "timeout": 600
          }
        ]
      }
    ]
  }
}
```

4. In the terminal, type `export HITL_API_KEY=` with your key behind it, and start Claude Code there. Keep the key out of the repository.

5. Open [humanindaloopai.com](https://www.humanindaloopai.com/) on the phone and sign in with your login. The next question looks like this:

<img src="../assets/approve-from-your-phone.png" width="390" alt="The question on a phone: the command git push origin main, a field for a reason, and the buttons Approve and Reject">

When you reject, Claude reads your reason and can act on it.

Good to know:

- **There is no push message yet.** Keep the page open, or have each question posted in your Slack, with a link to answer ([how to set that](https://www.humanindaloopai.com/human-approval-api.html)). If a push message matters most to you, look at [claude-remote-approver](https://github.com/yuuichieguchi/claude-remote-approver): the same kind of hook, with the free app ntfy. It is not ours and we have not tried it.
- **Somebody else should be able to decide too?** Add them in the console as an owner. Others are not asked.
- **The whole text goes to the service**: the command, or the file that Claude wants to write, the name of the folder, and any password that stands in them. It is kept there for 30 days ([privacy](https://www.humanindaloopai.com/privacy.html)).
- **Should that stay with you?** The software is free under the MIT licence. [Run your own](https://www.humanindaloopai.com/self-host.html) and set `HITL_URL` to its address, one that your phone can reach. Its setup offers more hooks for Claude Code. Say no there if you only want this one.
- **Scripts:** `claude -p` asks through the hook as well. `claude -p --bare` does not, because it skips all hooks.

### What happens when nobody answers?

| | At the computer | With `claude -p` |
|---|---|---|
| Nobody answers within nine minutes | The usual question is still on the screen | The command does not run |
| No network, a wrong key, or a text of more than 15,000 characters | Nobody is asked on the phone, the usual question is on the screen | The command does not run |
| Somebody rejects | The command does not run | The command does not run |
| You answer at the computer first | Claude goes on. The question stays on the phone until the nine minutes are over, but an answer there does nothing any more | |

Claude's own questions and plans are not sent. They need more than a yes, so they wait at the computer.

## Before you tap Allow

- Read the command, not only its description. The description was written by Claude.
- A `deny` rule in your settings stays a no, whatever the phone says.
- Do not write a hook that always says yes. For harmless commands there is `"allow"` in the permissions, and it says which ones.

---

Checked on December 30, 2026. We tried the hook by hand in Claude Code 2.1.358 on a Mac, with a copy of the service on the same computer: yes, no, no answer, no network, a wrong key, a text that is too long, and an answer at the computer first. The script also has [its own tests](../tests/test_ask_on_phone.py). We have not tried it on Linux or Windows. Remote Control and the chat plugins are described from Anthropic's documentation and the source of the plugins. Something is outdated? [Open an issue](https://github.com/fainir/agent-harness/issues/new).

More: [Claude Code hooks, examples to copy](claude-code-hooks-examples.md) · [the documentation on permission modes](https://code.claude.com/docs/en/permission-modes)
