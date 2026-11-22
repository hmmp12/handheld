#!/usr/bin/env python3
"""Work the handheld board through Statevec. Standard library only.

The board link (it holds the write keys) is read from the BOARD_LINK environment
variable or from private/board-link.txt. Neither is committed: private/ is gitignored.

  python tools/board.py status                 is it running, which program, last reading
  python tools/board.py pull [file]            save the program that's on the board
  python tools/board.py push board/program.py  back up the live program, push, wait for running
  python tools/board.py rollback               push the newest backup again
  python tools/board.py cmd '{"menu": 1}'      send a command and wait for the board's ack
  python tools/board.py feed [n]               show the last n readings (default 5)
"""
import json, os, re, sys, time, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKUPS = os.path.join(ROOT, "private", "backups")


def link():
    v = os.environ.get("BOARD_LINK", "").strip()
    p = os.path.join(ROOT, "private", "board-link.txt")
    if not v and os.path.exists(p):
        v = open(p, encoding="utf-8").read().strip()
    m = re.search(r"card=([0-9a-fA-F]{16,})", v)
    if not m:
        sys.exit("No board link. Set BOARD_LINK or put the link in private/board-link.txt.")
    return m.group(1)


def http(method, url, key=None, body=None):
    h = {"content-type": "application/json", "user-agent": "handheld-tool/1"}
    if key:
        h["x-statevec-key"] = key
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        sys.exit("%s %s failed: HTTP %d%s" % (method, url.split("/v/")[0], e.code, " (rate limited, wait a minute)" if e.code == 429 else ""))


class Board:
    def __init__(self):
        self.card = http("GET", "https://statevec.com/v/" + link())["val"]
        self.base, self.key = self.card["base"], self.card["api_key"]

    def get(self, name):
        return http("GET", "%s/v/%s" % (self.base, name), self.key)

    def put(self, key, val):
        return http("PUT", self.base + "/v", self.key, {"key": key, "val": val})

    def status(self):
        return self.get(self.card["status"])

    def feed(self):
        return self.get(self.card["feed"])

    def program(self):
        return (self.get(self.card["code"]["read"]).get("val") or {})


def age(resp):
    ts, now = resp.get("ts"), resp.get("now") or time.time()
    if not ts:
        return None
    return now - (ts / 1000 if ts > 1e12 else ts)


def cmd_status(b, _):
    st, fd = b.status(), b.feed()
    v = st.get("val") or {}
    rows = fd.get("val") or []
    a = age(fd)
    print("state     ", v.get("state"), "(offline: last post %ds ago)" % a if a and a > 90 else "")
    print("program v ", v.get("v"))
    print("uptime s  ", v.get("up"), " boot", v.get("boot"), " ack", v.get("ack"), " rssi", v.get("rssi"))
    print("led       ", v.get("led"))
    if v.get("err"):
        print("error     \n" + v["err"])
    if rows:
        print("last post ", "%ds ago" % a if a is not None else "?", json.dumps(rows[-1]))


def cmd_feed(b, args):
    n = int(args[0]) if args else 5
    for r in (b.feed().get("val") or [])[-n:]:
        print(json.dumps(r))


def cmd_pull(b, args):
    p = b.program()
    out = args[0] if args else os.path.join(BACKUPS, "board-%s.py" % p.get("v", "unknown"))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, "w", encoding="utf-8").write(p.get("src", ""))
    print("saved v%s to %s" % (p.get("v"), out))
    return out


def wait_running(b, v, limit=30):
    for _ in range(limit):
        time.sleep(1)
        s = b.status().get("val") or {}
        if s.get("v") == v and s.get("state") == "running":
            return True, s
        if s.get("v") == v and s.get("state") == "crashed":
            return False, s
    return False, s


def push_src(b, src, rollback_to=None):
    v = int(time.time() * 1000)
    b.put(b.card["code"]["key"], {"src": src, "v": v})
    print("pushed v%d (%d bytes), waiting for the board…" % (v, len(src.encode())))
    ok, s = wait_running(b, v)
    if ok:
        print("running v%d" % v)
        return True
    print("NOT running. state=%s v=%s" % (s.get("state"), s.get("v")))
    if s.get("err"):
        print(s["err"])
    if rollback_to:
        print("restoring the previous program…")
        push_src(b, open(rollback_to, encoding="utf-8").read())
    return False


def cmd_push(b, args):
    if not args:
        sys.exit("push needs a file")
    src = open(args[0], encoding="utf-8").read()
    if re.search(r"^\s*except\s*:", src, re.M):
        sys.exit("Refusing: bare 'except:' blocks code updates on the board. Use 'except Exception:'.")
    backup = cmd_pull(b, [])
    sys.exit(0 if push_src(b, src, rollback_to=backup) else 1)


def cmd_rollback(b, _):
    files = sorted(f for f in os.listdir(BACKUPS) if f.endswith(".py")) if os.path.isdir(BACKUPS) else []
    if not files:
        sys.exit("No backups in private/backups.")
    src = open(os.path.join(BACKUPS, files[-1]), encoding="utf-8").read()
    print("restoring", files[-1])
    sys.exit(0 if push_src(b, src) else 1)


def cmd_cmd(b, args):
    val = json.loads(args[0]) if args else {}
    cur = (b.get(b.card["command"]["read"]).get("val") or {})
    seq = int(cur.get("seq", 0)) + 1
    val["seq"] = seq
    b.put(b.card["command"]["key"], val)
    for _ in range(12):
        time.sleep(1)
        s = b.status().get("val") or {}
        if s.get("ack") == seq:
            print("acknowledged seq %d. led=%s" % (seq, s.get("led")))
            return
    print("no ack for seq %d after 12 s. Check status: did it reboot, or is it offline?" % seq)


if __name__ == "__main__":
    ops = {"status": cmd_status, "feed": cmd_feed, "pull": cmd_pull, "push": cmd_push, "rollback": cmd_rollback, "cmd": cmd_cmd}
    if len(sys.argv) < 2 or sys.argv[1] not in ops:
        sys.exit(__doc__)
    ops[sys.argv[1]](Board(), sys.argv[2:])
