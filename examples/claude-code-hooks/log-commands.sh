#!/bin/bash
# PostToolUse and PostToolUseFailure hook for Bash: keep a list of the commands Claude ran.
# Only you can read the file.
umask 077
jq -r --arg when "$(date '+%Y-%m-%d %H:%M')" --arg project "$(basename "$CLAUDE_PROJECT_DIR")" \
  '"\($when)  \($project)  \(.tool_input.command | gsub("\n"; " ; "))"' >> "$HOME/.claude/command-log.txt"
