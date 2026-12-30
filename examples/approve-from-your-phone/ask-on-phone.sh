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
