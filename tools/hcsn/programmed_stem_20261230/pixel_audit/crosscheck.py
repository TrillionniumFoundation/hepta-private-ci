"""Retrospective independent identities. Makes no calls to Java or UI code."""
import hashlib
import itertools
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
lens = (ROOT.parent / "pixel_cell" / "Lens.java").read_text()
lock = (ROOT / "FROZEN.json").read_bytes()
results = json.loads((ROOT / "RESULTS.json").read_text())
assert hashlib.sha256(lock).hexdigest() == results["lock_sha256"]
assert hashlib.sha256(lens.encode()).hexdigest() == json.loads(lock)["pixel_cell/Lens.java"]
goals = re.findall(r'"(\d{4})"', lens)
masks = [int(x) for x in re.findall(r"(\d+)L", lens)]
assert (len(goals), len(masks), len(set(masks))) == (8, 12, 12)


def row(kind, key, arm="FULL"):
    return dict(zip(results["schema"][kind], results[kind][key][arm]))


def total(kind, field, arm="FULL"):
    return sum(row(kind, key, arm)[field] for key in results[kind])


def good_time(s):
    return int(s[:2]) in range(24) and int(s[2:]) in range(60)


for kind, count in (("lab", 640), ("world", 5000)):
    for arm in ("FULL", "DIRECT", "ATTENTION", "MAJORITY"):
        assert total(kind, "sameAll", arm) == total(kind, "n", arm) == count

pairs = list(itertools.combinations(range(10), 2))
err = []
for i, j in pairs:
    change = str.maketrans({str(i): str(j), str(j): str(i)})
    for g in goals:
        t = g.translate(change)
        if g != t:
            err.append((bin(masks[i] ^ masks[j]).count("1"), i, j, g, t))
wrong = sum(len(pairs) - math.comb(10-len(set(g)), 2) for g in goals)
valid = [x for x in err if good_time(x[-1])]
assert len(err) == wrong
for case in ("alias", "echoAlways"):
    r = row("world", case)
    assert r["wrong"] == r["falseDone"] == wrong
    assert r["wrongLegal"] == len(valid)
t = row("world", "echoTrain")
assert t["wrong"] == 0 and t["draftChanged"] == t["stop"] == wrong

# A strictly stronger no-edit control for the *promised* single-deletion case.
# Infer the sole unused label by set difference. No call to Eye, no probe echo.
by_code = {m: i for i, m in enumerate(masks)}
deduced = 0
for i in range(10):
    for bit in range(35):
        if not masks[i] & (1 << bit):
            continue
        board = masks[:]
        board[i] ^= 1 << bit
        observed = [by_code.get(code) for code in board]
        unseen = set(range(12)) - set(observed)
        assert observed.count(None) == 1 and unseen == {i}
        deduced += 1
for k in ("eraseBlock", "eraseCenter"):
    assert deduced * len(goals) == row("world", k)["good"]
    assert row("world", k, "NO_EDIT")["good"] == 0

assert total("world", "falseDone") == 2*wrong + 7*len(goals)
assert total("world", "missedUndo") == 5*len(goals)
assert total("world", "stateChanged") == wrong + 12*len(goals)
assert total("world", "recordsChanged") == 6*len(goals)
assert results["check"]["matched_lab"]["FULL"] == [64, 64, 64, 64, 64*7*160*200]
print(json.dumps({"changed_by_swap": wrong, "valid_wrong": len(valid),
                  "example_hamming_i_j_goal_store": min(valid),
                  "unique_one_missing": deduced,
                  "false_done": total("world", "falseDone"),
                  "unrestored": total("world", "stateChanged")}, sort_keys=True))
