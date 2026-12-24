#!/usr/bin/env bash
# One headless run of the harness in a company, product or portfolio folder: "continue" takes the next
# ledger row. Used by schedule.sh (launchd or cron) and by hand. One run at a time per folder (lock),
# bounded by TIMEOUT, logs under .runtime/runs/.
# Usage: run.sh [dir]
# Env:   RUNNER=claude|codex (default claude)  PROMPT="continue"  TIMEOUT=2400 (seconds)  CLAUDE_FLAGS  CODEX_FLAGS
set -uo pipefail
DIR="$(cd "${1:-.}" && pwd)"; cd "$DIR" || exit 1
RUNNER="${RUNNER:-claude}"; PROMPT="${PROMPT:-continue}"; TIMEOUT="${TIMEOUT:-2400}"
CLAUDE_FLAGS="${CLAUDE_FLAGS:---permission-mode default --no-session-persistence}"
default_codex_flags="--sandbox workspace-write"
if [ -f "${CODEX_HOME:-$HOME/.codex}/build.config.toml" ]; then default_codex_flags="$default_codex_flags --profile build"; fi
if ! git rev-parse --show-toplevel >/dev/null 2>&1; then default_codex_flags="$default_codex_flags --skip-git-repo-check"; fi
CODEX_FLAGS="${CODEX_FLAGS:-$default_codex_flags}"
# Inside a Claude Code session the shell carries that session's own expiring token; workers use the CLI login.
if [ "${CLAUDECODE:-}" = 1 ] && [ "${TICK_KEEP_ENV_AUTH:-0}" != 1 ]; then unset ANTHROPIC_API_KEY ANTHROPIC_BASE_URL; fi
ledger=""; for f in READINESS.md COMPANY.md PORTFOLIO.md; do [ -f "$f" ] && { ledger="$f"; break; }; done
[ -n "$ledger" ] || { echo "no ledger (READINESS.md, COMPANY.md or PORTFOLIO.md) in $DIR" >&2; exit 1; }
mkdir -p .runtime/runs; lock=.runtime/run.lock; LOCK_MIN=$(( TIMEOUT / 60 )); [ "$LOCK_MIN" -gt 0 ] || LOCK_MIN=1
# Idle gate (opt-in: the folder has an executable signals.sh printing its outside state, such as store health and
# order or message counts): with no buildable row and the same ledger, OWNER.md, git HEAD and signals as after the
# last successful model run, skip the model and spend no tokens. A real run still happens at least once a day.
signature() { { cat "$ledger" OWNER.md 2>/dev/null; git rev-parse HEAD 2>/dev/null; ./signals.sh 2>/dev/null; } | cksum | cut -d' ' -f1; }
gate=0; [ -x ./signals.sh ] && gate=1
if [ "$gate" = 1 ] && [ "${FORCE:-0}" != 1 ] && [ -f .runtime/idle.sig ] && [ -z "$(find .runtime/idle.sig -mmin +1440 2>/dev/null)" ] \
   && ! grep -E '^\|[[:space:]]*([A-Z]{1,3}[0-9]+|[A-Z][A-Za-z/ ]*:)' "$ledger" | grep -qE '\|[[:space:]]*(todo|building|building \(me\))[[:space:]]*\|' \
   && [ "$(signature)" = "$(cat .runtime/idle.sig)" ]; then  # rows are lines whose first cell is an ID, as in continue-ledger.sh
  echo "$(date +%Y%m%d-%H%M) $ledger idle: no buildable row and no change, model not run" >> .runtime/runs/summary.log; echo "idle: no change"; exit 0
fi
# Someone is working here (an open Claude Code or Codex session, or a person): a file changed in the last BUSY_MIN
# minutes, after the last scheduled check. A second agent on the same checkout would collide with them; wait.
BUSY_MIN="${BUSY_MIN:-30}"; busy=""; ref=""; [ -f .runtime/runs/summary.log ] && ref=.runtime/runs/summary.log
if [ "$BUSY_MIN" -gt 0 ] && [ "${FORCE:-0}" != 1 ]; then  # BUSY_MIN=0 turns the check off (macOS find matches -mmin -0)
  busy="$(find . \( -path ./.git -o -path ./.runtime -o -name node_modules \) -prune -o -type f -mmin -"$BUSY_MIN" ${ref:+-newer} ${ref:+"$ref"} -print 2>/dev/null | head -1)"
fi
if [ -n "$busy" ]; then
  echo "$(date +%Y%m%d-%H%M) $ledger busy: ${busy#./} changed in the last $BUSY_MIN min, a session is working here" >> .runtime/runs/summary.log; echo "busy: a session is working here"; exit 0
fi
if [ -e "$lock" ] && [ -z "$(find "$lock" -mmin +"$LOCK_MIN" 2>/dev/null)" ]; then echo "busy: $lock is fresh, another run is on"; exit 0; fi
STAMP="$(date +%Y%m%d-%H%M)"; log=".runtime/runs/$STAMP.log"; echo "$STAMP $$" > "$lock"
# Starting a new run makes the old success stale, even if this run is interrupted.
if [ "$gate" = 1 ] && ! rm -f .runtime/idle.sig; then rm -f "$lock"; exit 1; fi
(
  if [ "$RUNNER" = codex ]; then exec codex exec $CODEX_FLAGS -- "$PROMPT"; else exec claude -p $CLAUDE_FLAGS -- "$PROMPT"; fi
) > "$log" 2>&1 < /dev/null &
pid=$!
timeout_flag=".runtime/run-timeout.$$.$pid"
(
  sleep "$TIMEOUT" || exit 0
  kill -0 "$pid" 2>/dev/null || exit 0
  kids=$(pgrep -P "$pid" 2>/dev/null)
  # Record the deadline before signaling: the runner can catch TERM and exit zero.
  : > "$timeout_flag"
  kill "$pid" 2>/dev/null
  [ -n "$kids" ] && kill $kids 2>/dev/null
) > /dev/null 2>&1 < /dev/null &
dog=$!; disown "$dog" 2>/dev/null
{ wait "$pid"; rc=$?; } 2>/dev/null
pkill -P "$dog" 2>/dev/null; kill "$dog" 2>/dev/null
if [ -f "$timeout_flag" ]; then
  rm -f "$timeout_flag"
  echo "[run] timed out after ${TIMEOUT}s" >> "$log"
  [ "$rc" = 0 ] && rc=124
fi
[ "$gate" = 1 ] && [ "$rc" = 0 ] && signature > .runtime/idle.sig
rm -f "$lock"
printf '%s %s %s exit %s %s\n' "$STAMP" "$ledger" "$RUNNER" "$rc" "$log" >> .runtime/runs/summary.log
ls -t .runtime/runs/*.log 2>/dev/null | tail -n +31 | xargs rm -f 2>/dev/null
echo "== $ledger run $STAMP ($RUNNER, exit $rc) =="; tail -n 8 "$log"
exit "$rc"
