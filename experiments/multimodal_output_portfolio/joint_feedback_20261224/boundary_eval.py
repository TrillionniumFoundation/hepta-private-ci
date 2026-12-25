"""Averaged and paired outcomes. Never replace the original affine, GRU or bilateral controls."""
from itertools import product
import os
from pathlib import Path
import sys
from statistics import median
import numpy as np

from av_data import dump, digest, identity, weights
from boundary_fit import CODES, SEEDS, RISKS, read_fit
from boundary_live import sources
from exchange_eval import pair
from filtered_eval import summaries
from resource_opt import require
from switching_eval import average
from verify_ewt import read


def table(root, stage):
    fresh = read(f"boundary-{stage}-live.json")
    orig = read(f"exchange-{stage}-live.json")
    require(fresh["sources"] == sources(stage), "live source")
    fixed = None
    data, parts, costs, aligned = {}, {}, {}, {}
    fits = read_fit()
    for body, risk in product((*CODES, "leak", "centered", "gru"), RISKS):
        rows = []
        key = f"{body}_{risk}"
        for seed in SEEDS:
            if body in CODES:
                name = f"{key}_{seed}"
                folder, source = "boundary", fresh["fits"][name]
            else:
                name = f"{body}_exchange_{risk}_{seed}"
                folder, source = "exchanges", orig["results"][name]
            with np.load(root/folder/f"{stage}-{name}.npz", allow_pickle=False) as z:
                row = dict(z)
            require(source["arrays"] == identity(row), "ledger")
            if fixed is None:
                fixed = row["ids"], row["preference"]
            ids, p = fixed
            require(np.array_equal(ids, row["ids"]) and np.array_equal(p, row["preference"]), "same rows")
            rows.append(row)
        if body in CODES:
            costs[key] = median(fits["fits"][f"{key}_{s}"]["cpu"] for s in SEEDS)
        for mode in ("on", "off"):
            label = key if mode == "on" else key+"_off"
            data[label] = average([row[mode] for row in rows])
            parts[label] = [summaries(row[mode], ids, p)[0]["ce"] for row in rows]
        w = weights(ids)
        v = w @ np.mean([row["effect"] for row in rows], 0)
        aligned[key] = dict(linear=v[1:].sum(), penalty=v[0])
    return data, ids, p, parts, costs, aligned


def review(root, stage):
    data, ids, p, parts, costs, aligned = table(root, stage)
    scores, people = {}, {}
    for k, rows in data.items():
        scores[k], people[k] = summaries(rows, ids, p)
        print(k, *(round(scores[k][j], 7) for j in ("ce", "exp_ce", "nll", "exact_hit")))
    contrasts = []
    for risk in RISKS:
        for ref in ("qlocal", "qstatic", "z", "tanh", "leak", "centered", "gru"):
            contrasts.append(pair("q_"+risk, ref+"_"+risk, scores, people))
        for key in CODES:
            label = key+"_"+risk
            contrasts.append(pair(label, label+"_off", scores, people))
    for key in CODES:
        contrasts.append(pair(key+"_risk", key+"_mean", scores, people))
    names = ("boundary_eval.py", "boundary-fits.json", "switching_eval.py", "filtered_eval.py", "exchange_eval.py",
             f"exchange-{stage}-live.json", f"boundary-{stage}-live.json")
    return dict(n=len(ids), subjects=len(np.unique(ids)), stage=stage, scores=scores, costs=costs, alignment=aligned,
                seeds=parts, contrasts=contrasts, sources={k: digest(k) for k in names})


if __name__ == "__main__":
    stage = sys.argv[1]
    require(stage in ("dev", "test"), "phase")
    dump(Path(f"boundary-{stage}-scores.json"), review(Path(os.environ["GRID_ROOT"]), stage))
