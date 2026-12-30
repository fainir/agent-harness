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
