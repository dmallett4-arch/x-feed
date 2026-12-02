#!/usr/bin/env python3
"""Runs on GitHub's servers: reads the latest post of each account with the free `x` CLI and writes posts.json."""
import json, subprocess, sys
from datetime import datetime, timezone

ACCOUNTS = ["elonmusk", "grok", "bot"]   # handles without the @
OUT = "posts.json"


def pick(o, *keys):
    for k in keys:
        v = o.get(k)
        if v not in (None, "", []):
            return v
    return None


def when(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return v / 1000 if v > 1e11 else float(v)
    s = str(v).strip()
    if s.isdigit():
        return when(int(s))
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        pass
    try:
        return datetime.strptime(s, "%a %b %d %H:%M:%S %z %Y").timestamp()
    except ValueError:
        return None


TIME_KEYS = ("created_at", "createdAt", "created", "time", "date", "timestamp")


def latest(handle):
    r = subprocess.run(["x", "timeline", handle, "-o", "jsonl", "--guest"],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError("x exited with code %d: %s" % (r.returncode, r.stderr.strip()[:300]))
    rows = []
    for line in r.stdout.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    if rows:
        print("  first row for @%s: %s" % (handle, json.dumps(rows[0])[:600]))
    posts = [o for o in rows
             if pick(o, "text", "full_text", "content") and not pick(o, "pinned", "is_pinned")]
    if not posts:
        return None
    posts.sort(key=lambda o: when(pick(o, *TIME_KEYS)) or 0, reverse=True)
    return posts[0]


def main():
    try:
        with open(OUT) as f:
            data = json.load(f)
    except Exception:
        data = {}
    ok = 0
    for h in ACCOUNTS:
        try:
            o = latest(h)
            if o is None:
                print("@%s: no posts came back" % h)
                continue
            ts = when(pick(o, *TIME_KEYS))
            data["xpost_" + h.lower()] = {
                "value": pick(o, "text", "full_text", "content"),
                "title": "@" + h,
                "sub": datetime.fromtimestamp(ts, timezone.utc).isoformat() if ts else "",
            }
            ok += 1
            print("@%s: ok" % h)
        except Exception as e:
            print("@%s: failed - %s" % (h, e))
    if ok == 0:
        sys.exit("No account returned a post, so posts.json was left as it was.")
    data["checked"] = datetime.now(timezone.utc).isoformat()
    with open(OUT, "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
