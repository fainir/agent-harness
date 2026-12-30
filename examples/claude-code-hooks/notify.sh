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
