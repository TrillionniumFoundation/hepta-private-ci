"""Observed and oracle gains from fixed parents, learners and B verification."""
from fractions import Fraction
import json
from pathlib import Path
import sys

import numpy as np

from circuit import Circuit, digest
from evaluate import THRESHOLDS, gain, require
import factorial
import labels
from replay import read, same
import shared

PARENTS = ("constant", "threshold")
RULES = ("plain", "label", "shared")
CHOICES = (*RULES, "other_sources")
NAMES = (tuple(labels.FILES)+tuple(q[0] for q in factorial.DATA)+tuple(q[0] for q in shared.SOURCES))


def propose(a, b, parent, api, op):
    masks, packed = [0, 0], []
    for g, (n, w, l, _, d) in enumerate(a):
        old = parent>>g & 1
        for j in (0, 1):
            k = min(j, d-(w if old else l))
            bit = api.call("local_credit", n, w, l, old, k)
            require(bit == labels.relabel(n, w, l, d, old, j), "per-group reference")
            masks[j] |= bit << g
        packed.append(op(n, w, l, d, old))
    changes, worst, _ = shared.optimal(packed, 1)
    masks.append(parent ^ changes)
    parts = [shared.evidence(n, w, l, d, parent>>g & 1) for g,(n,w,l,_,d) in enumerate(a)]
    require(worst == shared.robust(parts, changes, 1), "shared")
    net = lambda mask: gain([row[:4] for row in b], mask)
    incumbent = net(parent)
    feedback = [net(mask)-incumbent for mask in masks]
    return masks, feedback


def sources(root, replay, api):
    f = replay/"second"/"counts.npy"
    same(digest(f), read("locks.json")["labels"]["counts_sha256"], "panel source")
    counts = np.load(f, allow_pickle=False)
    for i, name in enumerate(NAMES[:4]):
        yield name, counts[i].astype(np.int64)
    for group in (factorial, shared):
        for i in range(4):
            if group is factorial:
                x, y, _ = factorial.read(root, i)
                name = factorial.DATA[i][0]
            else:
                x, y, _ = shared.source(root, i)
                name = shared.SOURCES[i][0]
            tables = []
            for seed in range(32):
                stream = group.split(x, y, i, seed, True)
                tables.append([factorial.stats(api, stream, m)[1] for m in (0, 1)])
            yield name, np.array(tables)


def train(tables, api, op):
    # Receive only A/B. There is no argument for C.
    result = {}
    for name, ab in tables.items():
        recipes = {key: [] for key in PARENTS}
        for seed, metric in np.ndindex(32, 2):
            a, b = ab[seed, metric].tolist()
            order = [gain([r[:4] for r in a], mask) for mask in THRESHOLDS]
            for key, options in zip(PARENTS, ((0, 7), range(8)), strict=True):
                parent = THRESHOLDS[max(options, key=order.__getitem__)]
                masks, v = propose(a, b, parent, api, op)
                recipes[key].append((parent, masks, v))
        result[name] = recipes
    return result


def select(training, sizes):
    # Equal per-source weights, no results from the excluded task family.
    chosen = {}
    for name in training:
        chosen[name] = {}
        for key in PARENTS:
            scores = []
            for arm in range(3):
                sums = {k: sum(max(0, v[arm]) for _, _, v in training[k][key])
                        for k in training if k != name}
                scores.append(sum(Fraction(value, sizes[k]) for k, value in sums.items()))
            j = max(range(3), key=scores.__getitem__)
            # Direct, flattened exhaustive search over exactly the same A/B inputs.
            direct = max(range(3), key=lambda i: sum(
                Fraction(max(0, entry[2][i]), sizes[k]) for k in training
                for entry in training[k][key] if k != name))
            same(direct, j, "unrolled search")
            chosen[name][key] = j
    return chosen


def prior_scores():
    records = {}
    for name, p in read("label_scores.json")["panels"].items():
        records[name] = [p["arms"][k][2] for k in ("parent", "plain", "label")]
    for name, p in read("factorial_scores.json")["panels"].items():
        records[name] = [p["controls"]["parent"], p["controls"]["plain"], p["full"][2]]
    for name, p in read("shared_scores.json")["panels"].items():
        records[name] = [p["values"][k][2] for k in ("parent", "plain", "label", "shared")]
    return records


def statistics(rows):
    def total(k):
        return sum(r[k] for r in rows)
    value = total("observed")
    missed = sum(r["delta"] for r in rows if not r["go"] and r["delta"] > 0)
    accepted_loss = sum(-r["delta"] for r in rows if r["go"] and r["delta"] < 0)
    oracle = sum(max(0, r["delta"]) for r in rows)
    same(value+missed+accepted_loss, oracle, "loss decomposition")
    return dict(offers=total("offered"), adopted=total("go"), all=total("delta"), actual=value,
                refused_positive=missed, accepted_negative=accepted_loss, oracle=oracle,
                improved=sum(r["observed"]>0 for r in rows), declined=sum(r["observed"]<0 for r in rows),
                parent=total("base"), scored=total("base")+value, reads=total("reads"),
                correct=total("correct"), rows=total("n"))


def result(c, training, chosen, api):
    matched, expected, panels = 0, prior_scores(), {}
    logs = {p: {k: [] for k in CHOICES} for p in PARENTS}
    for name in NAMES:
        entry = {}
        for key in PARENTS:
            actions = training[name][key]
            runs = {k: [] for k in CHOICES}
            for seed, metric in np.ndindex(32, 2):
                parent, masks, v = actions[2*seed+metric]
                n, w, l, hits, _ = c[name][seed, metric].T
                def score(mask):
                    buy = (mask>>np.arange(32)) & 1
                    reads, correct = int(n@buy), int(hits.sum()+buy@(w-l))
                    return 16*correct-reads, reads, correct
                base = score(parent)[0]
                for rule in CHOICES:
                    j = RULES.index(rule) if rule in RULES else chosen[name][key]
                    alt = masks[j]
                    accepted = api.call("verify", parent, 131072, alt, 131072+v[j])
                    same(accepted, alt if v[j]>0 else parent, "B")
                    observed, reads, correct = score(accepted)
                    delta = score(alt)[0]-base
                    row = dict(offered=int(alt != parent), go=int(accepted != parent),
                               base=base, observed=observed-base, delta=delta, reads=reads,
                               correct=correct, n=int(n.sum()))
                    runs[rule].append(row)
                    logs[key][rule].append(row)
            if key == "threshold":
                for m in (0, 1):
                    previous = expected[name+("_l1", "_l2")[m]]
                    actual = [statistics(runs["plain"][m::2])["parent"]]
                    actual.extend(statistics(runs[k][m::2])["scored"] for k in RULES)
                    same(actual[:len(previous)], previous, name+" prior scores")
                    matched += len(previous)
            entry[key] = {k: statistics(v) for k, v in runs.items()}
        panels[name] = entry
    overall = {p: {k: statistics(v) for k, v in logs[p].items()} for p in PARENTS}
    for p in PARENTS:
        for k in CHOICES:
            per = [panels[n][p][k] for n in NAMES]
            overall[p][k]["equal_source_per_row"] = float(sum(
                Fraction(v["actual"], v["rows"]) for v in per)/len(per))
            overall[p][k]["source_sign"] = [sum(v["actual"] > 0 for v in per),
                                             sum(v["actual"] == 0 for v in per),
                                             sum(v["actual"] < 0 for v in per)]
    diffs = {}
    for first, second in (("label", "plain"), ("shared", "label"), ("other_sources", "plain")):
        d = [overall[p][first]["scored"]-overall[p][second]["scored"] for p in PARENTS]
        diffs[first+"-"+second] = [*d, d[1]-d[0]]
    return dict(post_hoc=True, prior_values=matched, panels=len(expected), overall=overall,
                differences=diffs, groups=panels, learned={k:{p:RULES[i] for p,i in d.items()}
                                                          for k,d in chosen.items()})


def run(root, replay, lib):
    api = Circuit(replay)
    same(api.libs, read("shared_lock.json")["native"], "HIA libraries")
    same(digest(lib), read("shared_lock.json")["kernel"], "shared kernel")
    data = dict(sources(root, replay, api))
    same(tuple(data), NAMES, "sources")
    ab = {k: v[:, :, :2].copy() for k, v in data.items()}
    sizes = {k: int(v[:, :, 1, :, 0].sum()) for k,v in ab.items()}
    actions = train(ab, api, shared.load(lib))
    selected = select(actions, sizes)
    return result({k: v[:, :, 2].copy() for k,v in data.items()}, actions, selected, api)


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, indent=2))
