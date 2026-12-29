#!/usr/bin/env python3
"""Effort against results: is this company's loop moving a number, or only running? (run-company skill, section 3)

Usage: python3 -I effort.py [dir] [--days 14]
Reads the runs of this folder from ~/.agents/learnings/runs.log (run-log.sh writes one line a run) and the Numbers table
of COMPANY.md now and `--days` ago (from git), and prints a few lines ending in one verdict: MOVING, STALLED or UNKNOWN.
Result numbers are the ones a customer moves: orders, revenue, profit, subscriptions, signups, customers, users.
A script counts because the agent that ran the loop is a poor judge of it: on 2026-12-29 two companies had logged 1,251
runs and 444 agent hours in 30 days for 142 dollars of sales, with targets a month overdue and no change of course.
"""
import argparse, datetime as dt, os, re, subprocess, sys

RUNS = os.path.join(os.environ.get("LEARNINGS_DIR") or os.path.expanduser("~/.agents/learnings"), "runs.log")
RESULT = re.compile(r"order|revenue|sales|profit|proceeds|mrr|subscri|sign-?ups?|customer|paying|active users|installs|bookings", re.I)
MANY_RUNS = 20   # in the window: enough effort to expect a result number to move
LONG_CELL = 220  # characters: past this the owner cannot read the table


def numbers(text):
    """{KPI: (now, target, by)} of the Numbers table."""
    out, on, head = {}, False, None
    for line in (text or "").splitlines():
        if line.startswith("## "):
            on, head = bool(re.match(r"## (Numbers|KPIs)\b", line, re.I)), None
        elif on and line.startswith("|"):
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            low = [x.lower() for x in c]
            if head is None:
                if "kpi" in low and "now" in low:
                    head = {k: low.index(k) for k in ("kpi", "now", "target", "by") if k in low}
            elif not re.fullmatch(r"[-: ]*", c[0]) and len(c) > head["now"]:
                pick = lambda k: c[head[k]] if k in head and head[k] < len(c) else ""  # noqa: E731
                out[c[0]] = (pick("now"), pick("target"), pick("by"))
    return out


WORDS = dict(((w, i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                          "seventeen eighteen nineteen twenty".split())), no=0, none=0)


MONEY = re.compile(r"revenue|sales|profit|margin|income|mrr|arr\b|gross|cash|receipts", re.I)


def figure(cell, kpi=""):
    """The figure a cell leads with: for a money KPI the first amount of money, else the number or number word near its
    start. None when the figure is buried in a sentence: a number from the middle of a story is not the KPI."""
    cell = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell)
    cell = re.sub(r"\b20\d\d-\d\d-\d\d\b|\b\d{1,2}:\d\d\b", " ", cell).strip()
    cell = re.split(r"(?<=[^\W_])\.\s", cell)[0]  # the first sentence: a later one tells the story
    money = re.search(r"(-?)[$\u20ac\u00a3\u20aa]\s?(\d[\d,]*(?:\.\d+)?)", cell[:120])
    m = money if MONEY.search(kpi) else None
    first = re.match(r"[A-Za-z]+", cell)
    if not m and first and first.group(0).lower() in WORDS:
        return float(WORDS[first.group(0).lower()])
    m = m or re.search(r"(-?)[$\u20ac\u00a3\u20aa]?\s?\b(\d[\d,]*(?:\.\d+)?)", cell[:40]) or money
    if not m:
        return None
    unit = re.match(r"[km]\b", cell[m.end():], re.I)
    return float(m.group(1) + m.group(2).rstrip(",").replace(",", "")) * ({"k": 1e3, "m": 1e6}[unit.group(0).lower()] if unit else 1)


def before(root, days):
    """COMPANY.md as committed `days` ago, or '' when git cannot say."""
    def git(*a):
        try:
            r = subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
            return r.stdout if r.returncode == 0 else ""
        except (OSError, subprocess.TimeoutExpired):
            return ""
    rev = git("rev-list", "-1", "--before=%d.days.ago" % days, "HEAD", "--", ".").strip()
    return git("show", rev + ":./COMPANY.md") if rev else ""


def effort(project, days, today):
    """(runs, minutes) logged for this project in the window."""
    runs = minutes = 0
    try:
        with open(RUNS, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                c = [x.strip() for x in line.split("|")]
                try:
                    if len(c) < 8 or c[1] != project or not 0 <= (today - dt.date.fromisoformat(c[0])).days < days:
                        continue
                except ValueError:
                    continue
                runs += 1
                minutes += int(c[7]) if c[7].isdigit() else 0
    except OSError:
        pass
    return runs, minutes


def report(root, days, today):
    root = os.path.realpath(root)
    try:
        with open(os.path.join(root, "COMPANY.md"), encoding="utf-8", errors="ignore") as fh:
            now = numbers(fh.read())
    except OSError:
        return ["UNKNOWN: no COMPANY.md in %s" % root]
    old = numbers(before(root, days))
    runs, minutes = effort(os.path.basename(root), days, today)
    out = ["Effort, last %d days: %d runs, %d agent hours." % (days, runs, round(minutes / 60))]
    moved, still, fell, restarts, unread = [], [], [], [], []
    new_month = (today - dt.timedelta(days=days)).month != today.month
    for kpi, (cell, _, _) in now.items():
        if not RESULT.search(kpi) or kpi not in old:
            continue
        if new_month and re.search(r"month|\bmtd\b", kpi + " " + cell[:60], re.I):
            restarts.append(kpi)
            continue
        a, b = figure(old[kpi][0], kpi), figure(cell, kpi)
        if a is None or b is None:
            unread.append(kpi)
            continue
        (moved if b > a else fell if b < a else still).append("%s %g -> %g" % (kpi, a, b))
    if moved:
        out.append("Moved: " + "; ".join(moved) + ".")
    if fell:
        out.append("FELL, say so first in the report and find out why: " + "; ".join(fell) + ".")
    if still:
        out.append("Did not move: " + "; ".join(still) + ".")
    if restarts:
        out.append("Not compared, they restart each month (compare the same day of last month yourself): " + "; ".join(restarts) + ".")
    if unread:
        out.append("Not read, the cell does not start with its figure (fix the cell today): " + "; ".join(unread) + ".")
    late = []
    for kpi, (_, target, by) in now.items():
        m = re.search(r"20\d\d-\d\d-\d\d", by)
        if m and dt.date.fromisoformat(m.group(0)) < today:
            late.append("%s (target %s by %s)" % (kpi, target[:40] or "?", m.group(0)))
    if late:
        out.append("Past its date, needs a new decision and date today: " + "; ".join(late) + ".")
    wordy = [k for k, (cell, _, _) in now.items() if len(cell) > LONG_CELL]
    if wordy:
        out.append("Numbers the owner cannot read (lead with the figure, at most 15 words, move the story to the log): " + "; ".join(wordy) + ".")
    if not moved and not still and not fell:
        out.append("UNKNOWN: no result number can be compared with %d days ago. Give COMPANY.md at least one number a customer moves, with the figure first." % days)
    elif moved:
        out.append("MOVING: put this run into what moved it.")
    elif runs < MANY_RUNS:
        out.append("No result moved yet, and only %d runs went in: keep to the current bet until its read date." % runs)
    else:
        out.append("STALLED: %d runs and no result number moved. Do not repeat the routine. Write one Decision line today that takes ONE of: a different buyer, "
                   "offer or channel with a clearly larger expected effect (with its number and read date); a cut; or a pause. Until a result number "
                   "moves, one run a day is enough (schedule.sh . 24), and a check that changes nothing is not a run." % runs)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir", nargs="?", default=".")
    ap.add_argument("--days", type=int, default=14)
    a = ap.parse_args()
    print("\n".join(report(a.dir, a.days, dt.date.today())))
