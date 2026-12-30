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
