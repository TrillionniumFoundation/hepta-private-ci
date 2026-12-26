"""Check complete per-window public position/credit totals and two independent native runs."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from native_life import Q, need, packet

HERE = Path(__file__).resolve().parent
FILES = ("NATIVE_LIFE_PLAN.md", "neuron_files.json", "neuron_workspace.py", "native_life.rs",
         "native_life.py", "native_life_check.py", "prefix.py", "pipe_replay.py", "sources.json")
INPUT = "399424efc7d4ec52f5f1ebfc6a73f6904e61f09aff245726de09d05325455658"


def recompute(active):
    # Separate positive and negative histograms, with a bias fixed on their pooled centroid.
    h = [[0]*64 for _ in range(2)]
    for block in active.values():
        for x, label in block:
            for j in range(64):
                h[label][j] += (x >> j) & 1
    neg, pos = h
    a, b = neg[0], pos[0]
    n = a + b
    x = [lo+hi for lo, hi in zip(neg, pos, strict=True)]
    payload = dict(n=n, y=b, x=x, xy=pos)
    w = []
    for lo, hi in zip(neg, pos, strict=True):
        num = Q * (a*hi - b*lo)
        w.append(abs(num) // ((n+8)**2 * 64) * (-1 if num < 0 else 1))
    bias = -sum(u*v for u, v in zip(x, w, strict=True))
    w.append((abs(bias)//max(1, n)) * (-1 if bias < 0 else 1))
    return n, sha256(packet(payload)).hexdigest(), w


def verify_domain(trials, report):
    panels = report["panels"]
    need(len(panels) == (len(trials)+15)//16, "batches")
    active, counts, runs, previous = {}, [0]*4, sha256(), None
    w = [0]*65
    for j, rec in enumerate(panels):
        batch = trials[16*j:16*j+16]
        conf = [0]*4
        for _, _, rows in batch:
            for x, y in rows:
                s = w[-1] + sum(w[i] for i in range(64) if x & (1 << i))
                z = int(s > 0)
                conf[2*y+z] += 1
                runs.update(packet([x, z, s]))
        need(rec["trials"] == len(batch) and rec["n"] == sum(conf)
             and rec["confusion"] == conf, "prefix")
        new = {k:rows for k, (g, ok, rows) in enumerate(batch, 16*j) if g and ok}
        need(rec["accepted"] == len(new) and rec["credited"] == sum(map(len, new.values())),
             "authorization")
        active.update(new)
        size = len(active)
        if j == 4:
            del active[min(active)]
        if j+1 == len(panels):
            active.clear()
        need(rec["revoked"] == size-len(active), "withdrawal")
        n, digest, proposed = recompute(active)
        need(rec["retained"] == n and rec["dataset"] == digest and
             rec["change"] == int(w != proposed), "trained state")
        if previous is not None:
            need((previous != rec["head"]) == bool(rec["change"]), "generation")
        w, previous = proposed, rec["head"]
        need(len(bytes.fromhex(rec["trace"])) == len(bytes.fromhex(previous)) == 32, "identity")
        need(set(rec["bytes"]) == {"journal", "witness", "control"}
             and all(v > 0 for v in rec["bytes"].values()), "bytes")
        counts = [a+b for a,b in zip(counts, conf, strict=True)]
    need(runs.hexdigest() == report["decisions"] and not any(w), "positions")
    need(sum(r["revoked"] for r in panels) == sum(r["accepted"] for r in panels), "active")
    nums = {k:sum(r[k] for r in panels) for k in ("trials","n","accepted","credited","revoked","change")}
    sizes = {k:sum(r["bytes"][k] for r in panels) for k in ("journal","witness","control")}
    return dict(**nums, confusion=counts, windows=len(panels), bytes=sizes)


def summary(source, one, two):
    need(sha256(source).hexdigest() == INPUT, "fixture")
    trials = json.loads(source)
    need(set(one) == set(two) == set(trials) == {"airline", "retail"}, "domains")
    result = dict(inputs=INPUT, code={p:sha256((HERE/p).read_bytes()).hexdigest() for p in FILES})
    for domain, data in trials.items():
        a, b = one[domain].copy(), two[domain].copy()
        wall = [a.pop("ns"), b.pop("ns")]
        need(a == b and min(wall) > 0, "device mismatch")
        result[domain] = dict(verify_domain(data, a), ns=wall, **a)
    return result


if __name__ == "__main__":
    src, *runs = map(Path, sys.argv[1:])
    print(json.dumps(summary(src.read_bytes(), *(json.loads(f.read_bytes()) for f in runs)),
                     sort_keys=True, indent=2))
