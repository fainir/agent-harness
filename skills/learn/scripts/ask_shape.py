#!/usr/bin/env python3
"""How easy were the asks to the owner to find? Reads the messages that ended a turn in Claude Code and Codex chats.

An ask is highlighted when the last line of the answer is the one bold NEEDS YOU line (owner-actions skill, step 3).
It is loose when it sits higher up, is not bold, appears twice, or is a plain closing question.
Usage: ask_shape.py [days, default 7]     zero tokens, reads the end of each transcript, stops after 50 seconds.
"""
import collections, glob, json, os, re, sys, time

BOLD_LAST = re.compile(r"^\W{0,4}\*\*[^*]*NEEDS YOU\b.*\*\*\W*$")
NOTHING = re.compile(r"NEEDS YOU[\s*`'\":.\-]{0,8}(nothing|none|n/a|no\b[^.]{0,20}\baction)\b", re.I)
TAIL = 6 << 20


def shape(text):
    """'none' (nothing asked), 'highlighted' or 'loose'."""
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    asks = [l for l in lines if "NEEDS YOU" in l and not NOTHING.search(l)]
    if not asks:
        return "loose" if lines and lines[-1].rstrip("*_` ").endswith("?") else "none"
    return "highlighted" if len(asks) == 1 and BOLD_LAST.match(lines[-1]) else "loose"


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(c.get("text", "") for c in content or [] if isinstance(c, dict) and c.get("type") in ("text", "input_text", "output_text"))


def finals(path, tool, since):
    """The last agent message before each prompt, and the last one of the file, written after `since` (ISO time)."""
    with open(path, "rb") as fh:
        size = os.path.getsize(path)
        fh.seek(max(0, size - TAIL))
        lines = fh.read().decode("utf-8", "ignore").split("\n")
    last, judge = "", False
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not isinstance(r, dict) or str(r.get("timestamp") or "") < since:
            continue
        if tool == "codex":
            m = r.get("payload") if r.get("type") == "response_item" else None
            if not isinstance(m, dict) or m.get("type") != "message":
                continue
            role = m.get("role")
        else:
            m = r.get("message")
            if r.get("type") not in ("user", "assistant") or r.get("isMeta") or r.get("isSidechain") or not isinstance(m, dict):
                continue
            role = r["type"]
        text = text_of(m.get("content")).strip()  # a tool result has no text of its own
        if role == "user" and text:
            judge = text.startswith("You are a done-check judge")  # the stop hook's own process, not a chat with the owner
        if role == "assistant" and text and not judge:
            last = text
        elif role == "user" and text and last:
            yield last
            last = ""
    if last:
        yield last


def main(days):
    start, cut = time.time(), time.time() - days * 86400
    since = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(cut))
    home = os.path.expanduser("~")
    files = [("claude", p) for p in glob.glob(home + "/.claude/projects/*/*.jsonl")] + [("codex", p) for p in glob.glob(home + "/.codex/sessions/*/*/*/*.jsonl")]
    files = sorted(((os.path.getmtime(p), t, p) for t, p in files if os.path.getmtime(p) > cut), reverse=True)
    count, read = collections.defaultdict(collections.Counter), 0
    for _, tool, path in files:
        if time.time() - start > 50:
            break
        read += 1
        for text in finals(path, tool, since):
            count[tool][shape(text)] += 1
    for tool, c in sorted(count.items()):
        asks = c["highlighted"] + c["loose"]
        print("%s: %d answers, %d ask the owner, %d of them highlighted on the last line (%d%%)" % (tool, sum(c.values()), asks, c["highlighted"], 100 * c["highlighted"] // max(asks, 1)))
    if read < len(files):
        print("read %d of %d chats, newest first" % (read, len(files)))


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 7)
