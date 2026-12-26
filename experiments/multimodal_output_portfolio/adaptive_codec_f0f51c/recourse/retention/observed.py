"""Time a fixed subset of contributions to the actual all-training-set gradient."""

import argparse
import os
from pathlib import Path

import numpy as np
import torch
from adjoint import fit_rule
from freeze_nine import digest
from generator import ancestors
from nine_data import piece
from policy_tree import MENU, recover
from recursive_value import routing
from select_rule import save, sha
from train_nine import restore, training, version

from speed import KEYS, matched

HERE = Path(__file__).resolve().parent


def prior_active(prior, roots):
    tree = tuple(recover(t) for t in prior)
    actions, _ = routing(tree)
    w = np.zeros((len(roots), len(MENU)))
    w[np.arange(len(roots))[:, None], actions[roots]] = 1
    return ancestors(w)


def run(repo, study, dest):
    batch, law, meta = training(repo, study, dest)
    n = len(law.b) // 2
    idx = np.concatenate(
        [np.flatnonzero(law.actor[:n] == p)[:8] for p in range(1001, 1009)]
    )
    rows = np.r_[idx, idx + n]
    if len(rows) != 128:
        raise ValueError("wrong sample")
    sample = piece(batch, rows)
    output = {}
    for kind in ("hepta", "direct"):
        for arm in ("W", "E"):
            item, model = restore(dest, kind, 17, arm, meta)
            _, _plan, u, w, log = fit_rule(model, batch, law, "E")
            end = item["steps"][-1]
            if (
                log["plan"] != end["plan"]
                or abs(log["objective"] - end["objective"]) > 1.0e-14
            ):
                raise ArithmeticError("different fit")
            keep = (
                ancestors(w[rows])
                if arm == "W"
                else prior_active(item["steps"][-2]["plan"], law.b[rows])
            )
            q = w[rows]
            profile = matched(model, sample, keep, q)
            output[item["name"]] = {
                "weight": item["weight"],
                "objective": log["objective"],
                "terminal": digest(u),
                "weights": digest(w),
                "active": ancestors(q).sum(0).tolist(),
                "forecast": "oracle" if arm == "W" else "previous",
                "forecast_counts": keep.sum(0).tolist(),
                "nonzero": int(np.count_nonzero(q)),
                "timing": profile,
            }
            print(
                item["name"],
                [
                    (method, e["median"][-1], e["delta_grad"])
                    for method, e in profile.items()
                ],
                flush=True,
            )
    return {
        "code": {
            **version(),
            **{
                "retention/" + p: sha(HERE / p)
                for p in ("observed.py", "retained.py", "speed.py")
            },
        },
        "rows": len(rows),
        "all": len(law.b),
        "meta": meta["normalization"],
        "keys": KEYS,
        "models": output,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    save(a.out, run(a.repo, a.study, a.dest))
