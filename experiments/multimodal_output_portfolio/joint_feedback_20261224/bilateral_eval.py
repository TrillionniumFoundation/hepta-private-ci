"""External-clock pricing of a frozen paid generator and 48 paired diagnostic comparisons."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np

from av_data import digest, dump
from av_opt import ETA
from bank_eval import sign_p
from bilateral import BODIES
from bilateral_stop import groups, inputs, locked, paths
from clock_game import Calendar
from exit_tree import CONSTANT, propose
from nested_game import mixture
from resource_opt import require


def contrasts():
    for body in BODIES:
        for risk in ("fixed", "adaptive"):
            yield body+"_"+risk+"_joint", body+"_"+risk+"_full", "stop"
        for stop in ("full", "joint"):
            yield body+"_adaptive_"+stop, body+"_fixed_"+stop, "risk"
    for risk, stop in product(("fixed", "adaptive"), ("full", "joint")):
        tail = "_"+risk+"_"+stop
        for name in BODIES[1:]:
            yield name+tail, "leak"+tail, "body"
        for first, second in (("bilateral", "roll"), ("centered", "local"), ("centered", "bilateral")):
            yield first+tail, second+tail, "signed"


def decisions(meta):
    common = {label: [meta[label]["support"]]*3 for label in ("constant", "tree")}
    return dict(**common, full=[[[int(CONSTANT[-1]), 1.]]]*3, trained=[[[k, 1.]] for k in meta["train"]])


def stats(plans, history, w, info):
    totals = {}
    distribution = np.zeros(4)
    for run, seq in zip(info, plans, strict=True):
        mult = np.zeros((len(history), 4))
        for k, prob in seq:
            intended = propose(history, k)
            for t in range(4):
                mult[np.arange(len(history)), intended.clip(max=t)] += prob/4.
        require(abs(mult.sum(1)-1.).max() < 1.e-11, "arrival")
        distribution += w @ mult/len(info)
        for key, y in run.items():
            totals[key] = totals.get(key, 0.)+float(w @ (mult*y).sum(1))/len(info)
    return dict(**totals, delivered=distribution.tolist(), saved=1.5-float(distribution @ np.arange(4)))


def postpone(runs, plans, history, law):
    """A seed-specific stop enters the delivery lottery before the clock changes, not after pooling."""
    frozen = []
    for a, plan in zip(runs, plans, strict=True):
        require(len(plan) == 1 and plan[0][1] == 1., "deterministic seed-specific rule")
        end = propose(history, plan[0][0])
        freeze = np.minimum(end[law.parent, None], np.arange(4))
        frozen.append(np.take_along_axis(a, freeze, 1))
    return frozen


def by_person(tree, plan):
    policy = mixture(plan)
    idx = np.flatnonzero(policy)
    m = tree.actor[tree.law.parent]
    n = len(np.unique(m))
    out = []
    for i in range(n):
        x = tree.moments(tree.law.means*(m == i)*n)
        require(abs(x[:2].sum()-1.) < 1.e-11, "person law")
        val = tree.policy(x, idx)[0]
        out.append(-float(np.log(policy[idx] @ val))/ETA)
    return np.array(out)


def score(name):
    runs, info = paths(ROOT, "outer", name, LAW, PANEL, RECORDS)
    h, ids = PANEL["dist"], PANEL["ids"]
    tree = Calendar(LAW, h, runs, ids, True)
    outputs = {}
    cache = {}
    for label, plans in decisions(FIT[name]).items():
        alt = tree
        plan = plans[0]
        if label == "trained":
            fixed = postpone(runs, plans, h, LAW)
            alt = Calendar(LAW, h, fixed, ids, True)
            plan = [[int(CONSTANT[-1]), 1.]]
        key = str(plans)
        if key not in cache:
            v = alt.solve(plan=plan)
            row = stats(plans, h, LAW.w, info)
            cache[key] = dict(**row, ce=v["ce"], gap=v["gap"], steps=v["steps"],
                              known=-float(np.log(v["independent"]))/ETA)
        outputs[label] = cache[key]
        if label == "tree":
            actor = by_person(alt, plan)
    main = outputs["tree"]
    print(name, round(main["ce"][0], 7), round(main["known"], 7), round(main["exact"], 4), flush=True)
    return name, outputs, actor


def compare(scores, actor):
    results = {}
    for first, second, kind in contrasts():
        a, b = scores[first]["tree"], scores[second]["tree"]
        delta = actor[first]-actor[second]
        wins, losses = int((delta > 1.e-12).sum()), int((delta < -1.e-12).sum())
        change = {k: a[k]-b[k] for k in ("known", "exact", "characters", "saved", "brier", "production")}
        results[first+"__"+second] = dict(kind=kind, **change, wins=wins, losses=losses,
            minimum=float(delta.min()), maximum=float(delta.max()), actor_mean=float(delta.mean()),
            p=sign_p(wins, losses), adverse=[a["ce"][0]-b["ce"][1], a["ce"][1]-b["ce"][0]])
    require(len(results) == 48, "comparisons")
    level = 0.
    for j, v in enumerate(sorted(results.values(), key=lambda r: r["p"])):
        level = max(level, min(1., (len(results)-j)*v["p"]))
        v["holm"] = level
    return results


def run(root):
    global ROOT, FIT, LAW, PANEL, RECORDS
    ROOT = root
    FIT = locked()
    LAW, PANEL, RECORDS = inputs(root, "outer")
    results, actor = {}, {}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for k, out, scores in pool.map(score, groups()):
            results[k], actor[k] = out, scores
    contrasts_all = compare(results, actor)
    return dict(rows=len(LAW.w), people=len(np.unique(PANEL["ids"])), models=results, paired=contrasts_all,
                sources={k: digest(k) for k in ("BILATERAL_EVAL.md", "bilateral_eval.py",
                         "bilateral-stop.json", "bilateral-outer-live.json", "bilateral_stop.py",
                         "clock_game.py", "bank_eval.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("bilateral-results.json"), run(Path(os.environ["AV_CACHE"])))
