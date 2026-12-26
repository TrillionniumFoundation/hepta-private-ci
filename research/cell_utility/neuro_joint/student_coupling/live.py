"""Independent replies in the exposed B panel, after certificate verification."""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import lcm
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..profile_edit.train import mark, duration
from ..student_leaf import live as old
from . import train

s, check = train.s, train.check


def profile(lock, key):
    info = [ctx["policies"][key] for ctx in lock["contexts"].values()]
    report = {}
    for channel in ("risk", "revealed"):
        bounds = [(F(a), F(b)) for item in info for a, b in item[channel]]
        check(len(bounds) == 64)
        report[channel] = dict(lower=str(max(a for a, b in bounds)), upper=str(max(b for a, b in bounds)),
                               violations=sum(a > s.LIMIT for a, b in bounds),
                               uncertain=sum(a <= s.LIMIT < b for a, b in bounds))
    return report


def execute(records, names, plans, key, lock):
    d = int(key[-1])
    denom = 20**d * lcm(*(x.denominator for v in plans.values() for x in v[key].values()))
    check(16 * denom * len(records) < 2**63)
    counts = np.zeros((len(names), len(old.FIELDS)), dtype=np.int64)
    totals = np.zeros(len(names), dtype=np.int64)
    seen, net, freq = {}, {}, {}
    paths = 0
    for ep, cue, state, _, _ in records:
        mix = plans[state, cue][key]
        # True intent is only used by the respondent and for outcome checks.
        goal = s.c.GOALS.index(ep.task.goal)
        idx = names[ep.task.uid]
        totals[idx] += 1
        spent, score, wrong = 0, 0, 0
        for tree, x in mix.items():
            for p, a, q, refused in s.paths(tree, goal, "independent"):
                units = p * x * denom
                check(units.denominator == 1 and units > 0 and q <= d)
                n = units.numerator
                out = old.previous.sim.execute(ep, a, q, refused, q > 0)
                check(out[4] == 0 and (not refused or a == s.REFUSE))
                out[7] = int(q == 3)
                counts[idx] += out * n
                score += n * (10 * (int(out[0]) - int(out[2])) - int(not out[1]) - q)
                wrong += n * int(out[2])
                spent += n
                paths += 1
        check(spent == denom)
        ctx = f"{state},{cue}"
        cell = ctx, goal
        check(seen.setdefault(cell, wrong) == wrong)
        net[ctx] = net.get(ctx, 0) + score
        freq[ctx] = freq.get(ctx, 0) + 1

    check(len(seen) == 64 and np.all(totals == 48) and len(freq) == 16)
    for ctx, score in net.items():
        predicted = F(lock["contexts"][ctx]["policies"][key]["value"])
        check(F(score, 10 * denom * freq[ctx]) == predicted)
    total = len(records) * denom
    exact = F(sum(net.values()), 10 * total)
    summary = dict(paths=paths, net=float(exact), exact=str(exact),
                   worst_independent=str(F(max(seen.values()), denom)), **profile(lock, key))
    summary.update({k: int(v) / total for k, v in zip(old.FIELDS, counts.sum(0), strict=True)})
    scaled = counts / (48 * denom)
    check(abs(old.old.utility(scaled, s.c.ASK).mean() - summary["net"]) < 1e-12)
    return scaled, summary


def gate(panel, accuracy):
    main = panel[train.MAIN]
    baseline = panel["safe3"]
    checks = dict(feasible=F(main["risk"]["upper"]) <= s.LIMIT,
                  optimal_gap=F(accuracy["max_gap"]) <= F(1, 10**6),
                  gain=main["net"] > baseline["net"],
                  paired=baseline["paired"]["ci"][0] > 0,
                  protected=all(row["unauthorized"] == 0 for row in panel.values()))
    return dict(checks=checks, passed=all(checks.values()))


def run(repo):
    begin = mark()
    lock, plans, (tools, db, groups, reader) = train.load(repo)
    before = root(db.model_dump())
    records, clusters = old.previous.sequences(tools, db, groups, reader, "aligned")
    names = {u: idx for idx, u in enumerate(sorted(uid for uid, _ in groups["B"]))}
    n = len(names)
    check(clusters == 1232 and len(records) == 7392 and n == 154)
    rows, panel = {}, {}
    for key in train.KEYS:
        print(key, file=sys.stderr, flush=True)
        rows[key], panel[key] = execute(records, names, plans, key, lock)
        check(root(db.model_dump()) == before)
    draws = np.random.default_rng(24122578).integers(0, n, size=(4000, n))
    for key in train.KEYS:
        panel[key]["paired"] = old.old.compare(rows[train.MAIN], rows[key], draws)
    earlier = json.loads((train.prior.HERE/"results.json").read_bytes())["results"]["independent"]
    for key in ("joint3", "open3"):
        check(earlier[key]["exact"] == panel[key]["exact"])
    return dict(results=panel, gate=gate(panel, lock["accuracy"]), pristine=True, elapsed=duration(begin),
                sources={k: sha256((train.HERE/k).read_bytes()).hexdigest() for k in
                         ("lock.json", "live.py", "../student_leaf/results.json")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
