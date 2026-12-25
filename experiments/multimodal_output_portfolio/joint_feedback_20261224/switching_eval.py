"""Same-seed comparisons and per-head stress repriced from the deployed controls."""
import sys
import os
from pathlib import Path

import numpy as np
from scipy.special import logsumexp
from av_data import dump, digest, identity, weights
from exchange_eval import pair
from filtered_eval import summaries
from filtered_live import NAMES
from resource_opt import require
from exchange_fit import SEEDS
from switching_fit import BODIES, MODES
from switching_live import sources
from switching_market import EPS
from verify_ewt import read


def average(matrices):
    z = np.stack(matrices)
    x = z.mean(0)
    x[:, 7] = logsumexp(z[:, :, 7], axis=0)-np.log(len(z))
    return x


def table(root, stage):
    live = read(f"switching-{stage}-live.json")
    other = read(f"exchange-{stage}-live.json")
    require(live["sources"] == sources(stage) and live["names"] == list(NAMES), "live records")
    fixed = None
    data = {}
    for body in BODIES:
        rows = []
        for seed in SEEDS:
            name = f"{body}_exchange_risk_{seed}"
            with np.load(root/"exchanges"/f"routed-{stage}-{name}.npz", allow_pickle=False) as z:
                fresh = dict(z)
            with np.load(root/"exchanges"/f"{stage}-{name}.npz", allow_pickle=False) as z:
                old = dict(z)
            require(identity(fresh) == live["models"][name]["arrays"] and
                    identity(old) == other["results"][name]["arrays"], "paired units")
            if fixed is None:
                fixed = fresh["ids"], fresh["preference"]
            for x in (fresh, old):
                require(np.array_equal(x["ids"], fixed[0]) and np.array_equal(x["preference"], fixed[1]), "pair")
            rows.append(dict(**{k: fresh[k] for k in MODES}, disabled=old["off"], enabled=old["on"]))
        for mode in rows[0]:
            data[f"{body}_{mode}"] = average([z[mode] for z in rows])
    return data, *fixed


def effects(u, v, ids):
    diff = u[:, [6, 0, 1, 2, 3]]-v[:, [6, 0, 1, 2, 3]]
    nominal = weights(ids) @ diff
    top = diff.max(0)
    protected = nominal+(top-nominal)*EPS
    group = [float(diff[ids == j, 0].mean()) for j in np.unique(ids)]
    require(np.max(abs(u[:, 4]-v[:, 4])) < 1.e-14, "identical fee per record")
    return dict(nominal=nominal.tolist(), worst=top.tolist(), robust=protected.tolist(),
                people=group, feasible=bool(max(*protected[1:], *group) <= 0.))


def compare(root, stage):
    data, ids, p = table(root, stage)
    plans = read("switching-plans.json")["schedules"]
    metrics = {}
    people = {}
    impact = {}
    for name, a in data.items():
        body, mode = name.split("_")
        metrics[name], people[name] = summaries(a, ids, p)
        outcome = effects(a, data[body+"_disabled"], ids)
        impact[name] = outcome
        if stage == "dev":
            expected = plans[body][mode]
            if mode in MODES:
                expected = expected["actual"]
            for k in ("nominal", "worst", "robust", "people"):
                require(np.max(abs(np.array(expected[k])-outcome[k])) < 1.e-9, "plans")
            if mode == "protected":
                require(outcome["feasible"] and outcome["robust"][0] <= 0., "deploy")
        print(name, metrics[name]["ce"], outcome["robust"], outcome["feasible"])
    pairs = []
    for body in BODIES:
        for mode in MODES:
            for ref in ("disabled", "enabled", "shared"):
                if mode != ref:
                    pairs.append(pair(body+"_"+mode, body+"_"+ref, metrics, people))
    for other in ("leak", "gru"):
        pairs.append(pair("centered_protected", other+"_protected", metrics, people))
    names = ("switching_eval.py", "switching-plans.json", f"switching-{stage}-live.json",
             f"exchange-{stage}-live.json", "exchange_eval.py", "filtered_eval.py")
    return dict(stage=stage, n=len(ids), people=len(np.unique(ids)), scores=metrics,
                effects=impact, contrasts=pairs, sources={k: digest(k) for k in names})


if __name__ == "__main__":
    stage = sys.argv[1]
    require(stage in ("dev", "test"), "phase")
    dump(Path(f"switching-{stage}-scores.json"), compare(Path(os.environ["GRID_ROOT"]), stage))
