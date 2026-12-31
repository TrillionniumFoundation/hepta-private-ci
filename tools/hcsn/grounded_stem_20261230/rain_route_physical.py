"""Optional independent CPU replay of the primary arm with the archived small slow Stem."""
import argparse
import csv
import datetime
import hashlib
import io
import json
import math
from pathlib import Path
import sys

import numpy as np

BLOB = "0e7e853f4c5b67615da261d5d343824a43510f50"
SLOW = "6129d400e269cbb75e6289c7be4d20db1777003d4fe2cf886b71164d842d49f6"
COLUMNS = [8, 9, 1, 6]


def check(x, key):
    if not x:
        raise RuntimeError(key)


def segments(path):
    b = path.read_bytes()
    check(len(b) == 121417 and hashlib.sha1(b"blob 121417\x00"+b).hexdigest() == BLOB, "wrong dataset")
    groups = [[], []]
    for r in csv.DictReader(io.StringIO(b.decode("ascii"))):
        loc, day, rain = (r[k].strip() for k in ("location", "date", "precipitation"))
        if loc == "Seattle" and day < "2014-01-01":
            j = 0
        elif loc == "New York" and day >= "2014-01-01":
            j = 1
        else:
            continue
        if rain in ("", "NA", "NaN", "null"):
            continue
        check(math.isfinite(float(rain)) and float(rain) >= 0, "amount")
        groups[j].append((datetime.date.fromisoformat(day).toordinal(), int(float(rain) > 0)))
    for g in groups:
        out, last = [], -1
        for day, x in sorted(g):
            check(day > last, "duplicate")
            if day != last+1:
                out.append([])
            out[-1].append(x)
            last = day
        check(250 <= len(g) <= 2000 and len(g)-len(out) >= 200, "coverage")
        yield out


def kt(counts):
    return (int(counts[1])+.5)/(int(counts.sum())+1)


def logit(q):
    return math.log(q/(1-q))/8


def prob(w):
    return 1/(1+math.exp(-8*float(w)))


def risk(q):
    return .01+.98*q


def write(base, before, weights):
    raw = base.readout.astype(float)
    a, b, c, d = weights
    v = np.array([0., c, 1., -1., 0., 0., d, -d, a, b, -c])
    for i in (8, 12, 20):
        raw[i], raw[i+1] = -v, v
    prior = before.readout.astype(float)
    check(np.linalg.norm(raw-prior) <= 12., "request budget")
    model = base.replace_readout(raw.astype("<f4"))
    check(model.core_id == base.core_id, "changed core")
    check(np.linalg.norm(model.readout.astype(float)-prior) <= 12., "materialized budget")
    return model


def context(st):
    return int(st.memory[0, 0] > st.memory[1, 0])


def same(a, b):
    return (a.core_id == b.core_id and a.cursor == b.cursor and a.physical_time == b.physical_time
            and a.receipt == b.receipt and a.receipt_cursor == b.receipt_cursor
            and all(np.array_equal(getattr(a, k), getattr(b, k)) for k in ("memory", "ready", "boundary")))


def replay(base, margin, groups, expected):
    check(base.identity == SLOW, "slow identity")
    src, dst = groups
    a = np.zeros((4, 2), dtype=np.int64)
    b = np.zeros_like(a)
    inputs = np.zeros(32, dtype=float)
    base_calls = 0
    for seg in src:
        st, i = base.initial(), None
        for x in seg:
            if i is not None:
                a[i, x] += 1
            inputs[0] = 2*x-1
            _, st, _ = base.step(inputs, st)
            base_calls += 1
            i = 2*x+context(st)
    frozen = write(base, base, [logit(kt(row)) for row in a])
    active = frozen
    z = np.zeros(4, dtype=float)
    correct, n = 0, 0
    peak, nll, brier = 0., 0., 0.
    counts = [0]*4
    for seg in dst:
        st, waiting = base.initial(), None
        for t, x in enumerate(seg):
            if waiting is not None:
                i, p, candidates = waiting
                b[i, x] += 1
                z += np.log(candidates) if x else np.log1p(-candidates)
                nll -= math.log(p) if x else math.log1p(-p)
                n += 1
                correct += int((p > .5+1e-12) == bool(x))
                brier += (p-x)**2
                check(nll+max(z) <= math.log(4)+n*1e-6, "prefix")
            inputs[0] = 2*x-1
            old = st
            y, st, _ = base.step(inputs, old)
            base_calls += 1
            if t+1 == len(seg):
                continue
            rows = []
            for i in range(4):
                rows.append([kt(b[i & 2:(i & 2)+2].sum(axis=0)), kt(b[i]),
                             prob(frozen.readout[9, COLUMNS[i]]), kt(a[i]+b[i])])
            post = np.exp(z-max(z))
            forecast = np.array(rows) @ (post / post.sum())
            active = write(base, active, list(map(logit, forecast)))
            actual, next_state, _ = active.step(inputs, old)
            check(same(st, next_state), "state")
            peak = max(peak, float(np.max(np.abs(y-actual))), abs(margin(y)-margin(actual)))
            check(peak <= 1e-12, "old output drift")
            i = 2*x+context(next_state)
            counts[i] += 1
            route = np.zeros(11)
            route[COLUMNS[i]] = 1.
            output = active.readout.astype(float) @ route
            p = risk(prob(margin(output)/2))
            waiting = i, p, np.array(list(map(risk, rows[i])))
    check(expected["audit"]["addresses"] == counts, "context counts")
    for key, model in (("frozen", frozen), ("final", active)):
        check(np.array_equal(model.readout[9, COLUMNS], np.asarray(expected[key])), key+" field")
    scores = expected["scores"]["mixture"]
    check(scores["n"] == n and scores["correct"] == correct, "classification")
    check(abs(nll/n-scores["nll"]) < 1e-12 and abs(brier/n-scores["brier"]) < 1e-12, "loss")
    return dict(base_steps=base_calls, edited_steps=n, masks=n, writes=1+n, correct=correct,
                old_output_peak=peak, nll=nll/n, brier=brier/n, frozen_identity=frozen.identity,
                final_identity=active.identity, route="external one-hot on stored readout", base=base.identity)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("csv", type=Path)
    cli.add_argument("result", type=Path)
    args = cli.parse_args()
    sys.path.insert(0, str(args.root.resolve()))
    from tools.hcsn.clock_organ_20261230.model import load_cells, margin
    result = json.loads(args.result.read_text(encoding="utf8"))
    check(result["blob"] == BLOB, "wrong result")
    print(json.dumps(replay(load_cells()["slow"], margin, list(segments(args.csv)),
                            result["results"]["theta"]), sort_keys=True))
