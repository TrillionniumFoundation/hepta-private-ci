"""One cold command per process. No SDK, model, task file or business action."""
from collections import Counter
import json
import os
import sqlite3
import sys

SHAPES = {"large": (10, 16), "small": (2, 41)}
NAMES = ("rule", "rule_restart", "P3_local", "P3_joint", "P3_withdraw",
         "R9_local", "R9_joint", "R9_withdraw", "unknown")
RESTART = ("rule_restart", "P3_withdraw", "R9_withdraw")
PAIRS = [(k+"_withdraw", other) for k in ("P3", "R9")
         for other in (k+"_local", k+"_joint", "rule", "rule_restart")]
PAIRS += [("R9_withdraw", "P3_withdraw"), ("rule_restart", "rule")]
PAIRS += [(k+"_joint", ref) for k in ("P3", "R9") for ref in (k+"_local", "rule")]
SIZE = 6
SLOT = SIZE*(len(NAMES)+len(RESTART))
END, COMPLETE, ABSTAIN, MISSING, CONFLICT = range(5)
FIELDS = ("status", "flags", "questions", "issued", "confirmed", "checks",
          "interruptions", "approved", "entered", "denied", "model_calls", "outer")


def check(ok):
    if not ok:
        raise ValueError("invalid simulation accounting")


def encode(**data):
    check(set(data) == set(FIELDS))
    v = [data[k] for k in FIELDS]
    check(all(type(x) is int and 0 <= x < 16 for x in v))
    return bytes(a*16+b for a, b in zip(v[::2], v[1::2]))


def stage(word, name, first):
    x = dict(zip(FIELDS, (v for b in word for v in divmod(b, 16))))
    status, flags = x.pop("status"), x.pop("flags")
    issue, checks = x["issued"], x["checks"]
    old = first and name in RESTART
    absent = name == "unknown"
    if old or absent:
        check(status == (END if old else MISSING) and issue == 1)
    else:
        check(status in (COMPLETE, ABSTAIN, CONFLICT))
        check(status == COMPLETE or issue == 0)
        check(status != CONFLICT or not first)
    check(x["questions"] == 6 and issue <= 10 and x["outer"] <= min(1, issue))
    check(x["confirmed"] == issue-int(absent) and checks == int(status == COMPLETE))
    check(x["denied"] == int(old or absent))
    check(x["entered"] == x["approved"] == 1+issue+checks)
    check(x["interruptions"] == x["approved"]+x["denied"] == x["model_calls"]-1)
    check(flags <= 7 and (checks or flags == 0))
    calls = x["questions"]+issue+checks
    x.update(attempts=1, requests=calls, first_requests=int(first)*calls,
             recovery_requests=int(not first)*calls, passed=int(flags == 7),
             assertion_failure=int(checks and not flags & 1),
             wrong_order=int(checks and not flags & 2),
             drift=int(checks and not flags & 4),
             failed_audit=int(checks and flags != 7), no_consensus=int(status == ABSTAIN),
             conflict=int(status == CONFLICT), missing=int(absent))
    return x


def empty():
    return dict(slots=0, lanes={key: {} for key in NAMES},
                pairs={a+"-"+b: {} for a, b in PAIRS})


def fold(total, payload, count):
    check(len(payload) == count*SLOT)
    pos = 0
    for _ in range(count):
        slot = {}
        for name in NAMES:
            x = Counter()
            for t in range(1+int(name in RESTART)):
                x.update(stage(payload[pos:pos+SIZE], name, not t))
                pos += SIZE
            check(x["passed"] <= 1 and x["issued"] <= 10 and x["outer"] <= 1)
            x.update(tasks=1, partial=int(not x["checks"] and x["confirmed"] > 0),
                     passed_requests=x["passed"]*x["requests"],
                     incomplete_requests=(1-x["passed"])*x["requests"])
            slot[name] = x
            lane = Counter(total["lanes"][name])
            lane.update(x)
            total["lanes"][name] = dict(lane)
        for a, b in PAIRS:
            x, y = slot[a], slot[b]
            u, v = x["passed"], y["passed"]
            row = Counter(total["pairs"][a+"-"+b])
            row.update(both=u*v, candidate_only=u*(1-v), reference_only=v*(1-u),
                       neither=(1-u)*(1-v),
                       both_request_delta=u*v*(x["requests"]-y["requests"]))
            total["pairs"][a+"-"+b] = dict(row)
        total["slots"] += 1
    return total


def dump(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def execute(db, request):
    op, panel, index = request[:1], request[1:2], request[2]
    payload = request[3:]
    name = {b"L": "large", b"S": "small"}[panel]
    n, count = SHAPES[name]
    check(op in (b"I", b"R", b"C", b"B", b"A", b"E"))
    submit = op in (b"C", b"B", b"A")
    check(len(payload) == (SLOT*count if submit else 0))
    db.execute("PRAGMA synchronous=FULL")
    db.execute("BEGIN IMMEDIATE")
    if op == b"I":
        check(index == 0)
        # No reset path. This protocol has one registered panel per private study database.
        db.execute("CREATE TABLE progress(panel TEXT, cursor INTEGER, pending INTEGER, totals TEXT)")
        db.execute("INSERT INTO progress VALUES(?,0,0,?)", (name, dump(empty())))
        db.commit()
        return b"I"
    (registered, cursor, pending, raw), = db.execute("SELECT * FROM progress").fetchall()
    check(registered == name)
    totals = json.loads(raw)
    check(0 <= cursor <= n and totals["slots"] == cursor*count and pending in (0, 1))
    if op == b"E":
        check(index == cursor == n and not pending)
        return raw.encode("ascii")
    check(index < n)
    if index < cursor:
        return b"D"
    if index > cursor:
        return b"F"
    if op == b"R":
        if pending:
            return b"P"
        db.execute("UPDATE progress SET pending=1")
        db.commit()
        return b"R"
    check(pending)
    result = fold(totals, payload, count)
    db.execute("UPDATE progress SET cursor=cursor+1,pending=0,totals=?", (dump(result),))
    if op == b"B":
        os._exit(31)  # Deliberate worker exit before COMMIT. No caller retry of the SDK.
    db.commit()
    if op == b"A":
        os._exit(32)  # Committed but caller receives no reply.
    return b"C"


if __name__ == "__main__":
    con = sqlite3.connect(sys.argv[1])
    try:
        response = execute(con, sys.stdin.buffer.read())
    finally:
        con.close()
    sys.stdout.buffer.write(response)
