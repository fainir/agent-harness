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
