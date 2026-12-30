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
