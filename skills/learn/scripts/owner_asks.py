#!/usr/bin/env python3
"""One memory of what was asked of the owner, for every chat of both tools (called by owner-log.sh).

Several chats talk to the same person. Before this existed each asked on its own: of 434 asks in 30 days about 150 to
200 repeated an earlier one in other words (2026-12-29). Asks live in owner-actions.log, answers in owner-answers.log.

  owner_asks.py check "<ask>" ["<again: reason>"]   exit 0 when it is new; exit 4 and say what to do when it is a repeat
  owner_asks.py log <project> <class> "<ask>" "<how to avoid>" "<staged>" ["<again: reason>"]   check and append as one step
  owner_asks.py open [project]                      what still waits on the owner, one line per thing, all projects
  owner_asks.py answered "<ask in any words>" "<yes | no | later | done>[: what the owner said]"
"""
import contextlib, datetime as dt, functools, os, re, sys, time

DIR = os.environ.get("LEARNINGS_DIR") or os.path.expanduser("~/.agents/learnings")
ASKS, ANSWERS = os.path.join(DIR, "owner-actions.log"), os.path.join(DIR, "owner-answers.log")
DAYS = 14  # an older ask may be raised again: the situation has probably changed
STOP = set("the a an to of in on for and or is it its be by at as with from this that yes no one may i you your owner approve approval confirm "
           "review click open press staged prepared existing current please so can into per up if under before after same action once again".split())


@functools.lru_cache(maxsize=None)
def words(text):
    text = re.sub(r"(\d),(?=\d{3})", r"\1", text.lower())
    found = re.findall(r"[$\u20ac\u00a3\u20aa]\d+(?:\.\d+)?|[^\W_]+(?:\.\d+)?", text)  # $25 is an amount, 25 a count
    return frozenset(w if any(c.isdigit() for c in w) else w[:7] for w in found if w not in STOP and (len(w) > 1 or w.isdigit()))


@functools.lru_cache(maxsize=None)
def names(text):
    """Words written as names (a capital inside a sentence): products, shops, services."""
    return frozenset().union(*(words(w) for w in re.findall(r"(?<=[^.!?:\s] )[A-Z][\w.-]+", text)))


ACTS = [set(a.split()) for a in ("publish post send submit launch release", "delete remove cancel withdraw stop", "buy pay order renew upgrade", "refund")]


def acts(text):
    """Which kinds of action an ask names: publishing the listings and deleting them are two asks."""
    found = {re.sub(r"(ing|ed|e|s)$", "", w) for w in re.findall(r"[a-z]+", text.lower())}
    return {i for i, a in enumerate(ACTS) if found & {re.sub(r"e$", "", w) for w in a}}


def same(a, b):
    """Two asks mean one thing: most of the shorter one's words are shared, and neither the numbers, the names nor the
    action differ (build 137 and 138, two products, publish and delete are different asks). In doubt they are different:
    a repeated question costs the owner seconds, a needed one that was swallowed costs the work."""
    wa, wb = words(a), words(b)
    if wa == wb and (wa or a.strip().lower() == b.strip().lower()):
        return True
    number = lambda ws: {w for w in ws if re.match(r"\W?\d", w)}  # noqa: E731
    for x, y in ((number(wa), number(wb)), (acts(a), acts(b))):
        if x and y and not (x <= y or y <= x):
            return False
    if names(a) - wb and names(b) - wa:
        return False
    shared = len(wa & wb)
    return shared >= 3 and shared / min(len(wa), len(wb)) >= 0.6


def read(path, columns):
    out = []
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                c = [x.strip() for x in line.rstrip("\n").split("|")]
                try:
                    day = dt.date.fromisoformat(c[0])
                except ValueError:
                    continue
                if len(c) >= columns:
                    out.append((day, c))
    except OSError:
        pass
    return out


def recent_asks(today):
    """The asks of the last DAYS days; `n` is the ask's place in the log, which only grows."""
    return [{"n": n, "day": d, "project": c[1], "class": c[2], "text": c[3]}
            for n, (d, c) in enumerate(read(ASKS, 4)) if (today - d).days <= DAYS]


def answer_to(target, ask):
    """(day, answer, the ask it answered) of the newest answer that came after this ask, or None. An answer row keeps how many asks the log
    held when it was given, so an ask that comes back on the same day is not taken as answered."""
    for day, c in reversed(read(ANSWERS, 4)):
        if c[3].isdigit() and int(c[3]) > ask["n"] and same(target, c[1]):
            return day, c[2], c[1]
    return None


def check(text, again, today):
    earlier = [a for a in recent_asks(today) if same(text, a["text"])]
    if not earlier:
        return 0
    first, last = earlier[0], earlier[-1]
    got = answer_to(text, last)  # an answer to an older round does not settle the ask that is open now
    if got and not got[1].lower().startswith(("done", "later")) and not again:
        print("not logged: on %s the owner answered \"%s\" to: \"%s\". If that is this very ask, act on the answer. A yes covers only the action, "
              "amount, target and account in those words, once; it is never permission for a similar one. If yours differs in any of them, ask with the "
              "sixth argument \"again: different: <what differs>\"." % got, file=sys.stderr)
        return 4
    if got and got[1].lower().startswith("done"):
        print("note: the owner did this on %s and it is needed again. In the ask, say what changed, and fix or propose what stops it coming back." % got[0])
        return 0
    if again:
        return 0
    where = ", ".join(sorted({a["project"] for a in earlier}))
    print("not logged: this was already asked %d time%s since %s (%s, last on %s): \"%s\". Do not ask it again. If the owner has answered, record it: "
          "owner-log.sh answered \"<the ask>\" \"yes|no|later|done: <their words>\". If it is still open, leave it out of the closing message, keep the "
          "row as owner, and go on with work that does not need it. Only a deadline within 48 hours, a real change or a different action justifies one more ask: add the "
          "sixth argument \"again: <the deadline or what changed>\" and open the ask with it."
          % (len(earlier), "" if len(earlier) == 1 else "s", first["day"], where, last["day"], last["text"][:200]), file=sys.stderr)
    return 4


def open_asks(project, today):
    groups = []
    for a in recent_asks(today):
        g = next((g for g in groups if same(a["text"], g[-1]["text"])), None)
        if g:
            g.append(a)
        else:
            groups.append([a])
    left = []
    for g in groups:
        got = answer_to(g[-1]["text"], g[-1])
        if (not got or got[1].lower().startswith("later")) and (not project or any(project.lower() in a["project"].lower() for a in g)):
            left.append(g)
    left.sort(key=lambda g: g[-1]["day"], reverse=True)
    print("%d thing%s asked of the owner in the last %d days with no recorded answer. Check each is still needed before you repeat it; "
          "tell the owner at most the 3 that unblock the most, in plain words." % (len(left), "" if len(left) == 1 else "s", DAYS))
    for g in left:
        a = g[-1]
        print("- %s | %s | %s | %s%s" % (a["day"], a["project"], a["class"], a["text"][:220], " (asked %d times)" % len(g) if len(g) > 1 else ""))
    return 0


def clean(text):
    return re.sub(r"[\s|]+", " ", text).strip()


@contextlib.contextmanager
def locked():
    """One writer at a time, so two chats that ask the same thing at once cannot both pass the check. After 10 seconds
    it goes on without the lock: a repeated ask is better than a lost one."""
    os.makedirs(DIR, exist_ok=True)
    with open(os.path.join(DIR, ".owner-asks.lock"), "w") as fh:
        try:
            import fcntl
            for _ in range(50):
                try:
                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    time.sleep(0.2)
        except ImportError:
            pass
        yield


def log(project, kind, text, avoid, staged, again, today):
    with locked():
        code = check(text, again, today)
        if code == 0:
            with open(ASKS, "a", encoding="utf-8") as fh:
                fh.write(" | ".join([str(today)] + [clean(x) for x in (project, kind, text, avoid, staged)]) + "\n")
        return code


def answered(text, answer, today):
    if not re.match(r"(yes|no|later|done)\b", answer.strip(), re.I):
        print("start the answer with yes, no, later or done", file=sys.stderr)
        return 2
    hits = [a for a in recent_asks(today) if same(text, a["text"])]
    with open(ANSWERS, "a", encoding="utf-8") as fh:
        fh.write("%s | %s | %s | %d\n" % (today, clean(hits[-1]["text"] if hits else text), clean(answer), len(read(ASKS, 4))))
    print("recorded; %s" % ("it closes %d logged ask%s, and no chat asks it again" % (len(hits), "" if len(hits) == 1 else "s") if hits else "no logged ask matches these words"))
    return 0


def main(argv):
    today = dt.date.fromisoformat(os.environ["OWNER_ASKS_TODAY"]) if os.environ.get("OWNER_ASKS_TODAY") else dt.date.today()
    reason = lambda i: len(argv) > i and argv[i].strip().lower().startswith("again:") and len(argv[i].strip()) > 10  # noqa: E731
    if len(argv) >= 3 and argv[1] == "check":
        return check(argv[2], reason(3), today)
    if len(argv) >= 7 and argv[1] == "log":
        return log(*argv[2:7], reason(7), today)
    if len(argv) >= 2 and argv[1] == "open":
        return open_asks(argv[2] if len(argv) > 2 else "", today)
    if len(argv) >= 4 and argv[1] == "answered":
        with locked():
            return answered(argv[2], argv[3], today)
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
