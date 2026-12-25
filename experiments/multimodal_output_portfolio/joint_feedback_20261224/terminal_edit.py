"""Train shared integer corrections on hard E64 losses. Keep every observation unchanged."""
from pathlib import Path
import sys
import time

import numpy as np
import torch

from anchor_fixed import Replay, integer, start, next_state, compare, summarize
from hard_paths import pricing, hard
from join_hard import readout
from terminal_math import Surface, Market, root
from tower import file_hash, ROOT, output, check, peak
from tower_directions import read

FIT = ("plain", "fixed", "budget")
KEYS = ("base",)+tuple(a+str(j) for a in FIT for j in (1,2,4))
BOUNDS = ((0,255), (-32768,32767), (0,255))


def difference(k, h, target):
    z = h.flatten().double()
    labels = np.asarray(target[1], dtype=np.int64)
    residual = torch.round(32767.*z if k == 2 else 127.5*(1.+z)).to(torch.int64).numpy()-labels
    return residual


def episode(obj, j):
    bundle, x = obj.case(j, "base")
    target = obj.ctx.targets(obj.ids[j])
    b, state = bundle[0], start(bundle, x)
    law = [integer(bundle, state)]
    errors = [[], [], []]
    q = np.empty((73,4))
    words = []
    signals = []

    def get(s, k, side, mutable):
        v = b.head(s, k, side)
        if k == 0:
            words.append(v.argmax(-1).tolist())
        elif mutable:
            errors[k-1].append(difference(k, v, target[k]))
        score, f, _, _ = readout(k, v, target[k], not mutable)
        if not mutable:
            signals.append(f)
        return score, f

    for k in range(4):
        q[0,k] = get(state, k, 0, True)[0]
    for a in range(8):
        i, k = a+1, a//2
        q[i] = q[0]
        q[i,k], f = get(state, k, 2*(a%2)-1, False)
        s = next_state(bundle, state, k, f)
        law.append(integer(bundle, s))
        for c in range(8):
            t = 8*i+1+c
            q[t] = q[i]
            q[t,c//2] = get(s, c//2, 2*(c%2)-1, True)[0]
    check(len(words) == 19 and len(signals) == 8 and [len(u) for u in errors] == [17]*3, "scope")
    _, l, ref = hard(bundle, x, target)
    check(np.array_equal(l, law) and np.array_equal(q, ref), "reference")
    return (q, l, errors, [np.array(t[1], dtype=np.int64) for t in target[1:]],
            np.array(words), np.array(signals))


def build(obj):
    rows = []
    for j in range(8):
        rows.append(episode(obj, j))
        print("initial", j+1, peak(), flush=True)
    heads = []
    for k, (lo, hi) in enumerate(BOUNDS):
        errors = np.stack([r[2][k] for r in rows])
        target = np.stack([r[3][k] for r in rows])
        heads.append(Surface(k+1, errors, target, lo, hi))
    return Market(np.stack([r[1] for r in rows]), np.stack([r[0] for r in rows]), heads), rows


def control(m):
    plans = {"base":m.empty}
    dual = {}
    for a in FIT:
        if a == "plain":
            x = m.plain()
        else:
            x, dual[a] = m.solve(a)
        for j in (1, 2, 4):
            plans[a+str(j)] = tuple(np.rint(u*(j/4.)).astype(np.int64) for u in x)
    return plans, dual


def select(data):
    out = {}
    for task in ("direct","tree"):
        out[task] = {}
        for how in ("plain", "protected"):
            best = "base"
            for k in KEYS[1:]:
                row = data[k][task]
                if how == "protected" and not row["admissible"]:
                    continue
                if row["minimum_gain"] > data[best][task]["minimum_gain"]+1.e-12:
                    best = k
            out[task][how] = best
    return out


def replay(m, plans, train):
    rows, sizes = {}, {}
    for key in KEYS:
        x = plans[key]
        q, changes = m.apply(x, True)
        if train:
            check(np.array_equal(q, m.apply(x)[0]) and not sum(changes), "training quadratic")
        check(np.array_equal(q[:,:,0], m.base[:,:,0]), "text")
        for a in range(1,9):
            k = (a-1)//2
            check(np.array_equal(q[:,a,k], m.base[:,a,k]), "preserved observation")
        scores = []
        for law, y in zip(m.law, q):
            r = pricing(law, y)
            r["initial"] = y[0].tolist()
            scores.append(r)
        rows[key] = scores
        sizes[key] = dict(clipped=changes, nonzero=[int(np.count_nonzero(u)) for u in x],
                          maximum=[int(np.abs(u).max()) for u in x])
        for mode in ("fixed", "budget"):
            z = root(q, m.law, mode)[0]
            values = [r["hard_"+mode] for r in scores]
            check(abs(z+np.log(np.mean(np.exp(-np.array(values))))) < 2.e-12, "independent price")
    summary = {k:summarize(r) for k,r in rows.items()}
    return summary, compare(rows, summary), sizes


@torch.no_grad()
def run(store, source, model, dst, phase):
    begin = time.monotonic()
    check(phase in ("training", "evaluation"), "phase")
    train = phase == "training"
    filename = store/("terminal-edit-"+phase+".json")
    params = store/"terminal-edit.npz"
    names = ["TERMINAL_EDIT.md", "terminal_edit.py", "terminal_math.py", "anchor_fixed.py",
             "tower-budget-"+phase+".json", "hard_paths.py", "join_hard.py", "risk_value.py", "saved.py"]
    check(not filename.exists(), "fresh")
    if not train:
        names.append("terminal-edit-training.json")
        prior = read(store/names[-1])
        check(file_hash(params) == prior["edits"] and all(file_hash(ROOT/p) == v
              for p,v in prior["sources"].items()) and select(prior["pairs"]) == prior["decisions"], "freeze")
        with np.load(params, allow_pickle=False) as f:
            plans = {k:tuple(f[k+str(i)] for i in range(3)) for k in KEYS}
        check(all(not np.any(u) for u in plans["base"]), "zero")
        dual = {}
    else:
        check(not params.exists(), "fresh weights")
    obj = Replay(store, source, model, dst, phase)
    m, before = build(obj)
    if train:
        plans, dual = control(m)
    summary, pairs, sizes = replay(m, plans, train)
    choices = select(pairs) if train else prior["decisions"]
    base = obj.ref["scores"]["base"]
    for field in ("hard_direct","hard_fixed","hard_budget"):
        check(abs(summary["base"][field]["ce"]-base[field]["ce"]) < 2.e-12, "anchor")
    for mode, d in dual.items():
        check(abs(d["lower"]-summary[mode+"4"]["hard_"+mode]["ce"]) < 2.e-12, "primal")
    for j, r in enumerate(before):
        other = episode(obj, j)
        check(all(np.array_equal(other[i], r[i]) for i in (0,1,4,5)), "frozen trace")
    obj.verify()
    if train:
        with params.open("xb") as f:
            np.savez(f, **{k+str(i):u for k,x in plans.items() for i,u in enumerate(x)})
    check(not train or all(pairs[k]["direct"]["worst"] > -1. for k in plans), "range")
    output(filename, dict(phase=phase, n=8, replay=dict(text=152, feedback=64, policy=72, leaves=584),
        seconds=time.monotonic()-begin, peak_kib=peak(), decisions=choices, edits=file_hash(params),
        summaries=summary, pairs=pairs, dual=dual, sizes=sizes, sources={k:file_hash(ROOT/k) for k in names}))


if __name__ == "__main__":
    run(*(Path(p) for p in sys.argv[1:5]), sys.argv[5])
