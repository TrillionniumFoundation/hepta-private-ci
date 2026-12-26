"""Retrospective mechanism checks after the first video purchase, with no refit."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch
from backward import child_x
from portfolio import FEE, IV, SEEDS, SOURCE, at, columns

import confirm
import fit
import freeze
import segments
from evidence import cluster


def inspect(law, data, m, q):
    out, first = law.execute(data.x, 6)
    rows = np.flatnonzero(first == 2)
    group = data.group[rows]
    realized = out[rows]
    scores = law.one[2](child_x(data.x[rows, 0], data.x[rows, 2]))
    candidates = columns(6, 2)
    choice = candidates[np.argmax(scores[:, candidates], 1)]
    np.testing.assert_array_equal(realized, choice)
    best = candidates[m[rows][:, candidates].argmin(1)]
    text = q[rows, 2, 0] - q[rows, 0, 0]
    disclosed = data.x[rows, 0, 20]
    improvement = m[rows, IV] - m[rows, realized]
    estimated = at(scores, realized) - scores[:, IV]
    head = SOURCE[realized]
    np.testing.assert_array_equal(FEE[choice], FEE[realized])
    return np.column_stack(
        (
            group,
            realized,
            estimated,
            improvement,
            text,
            disclosed,
            best,
            m[rows, IV] - m[rows, best],
            head[:, 0],
            q[rows, 2, 1] - q[rows, 0, 1],
            q[rows, 2, 3] - q[rows, 0, 3],
        )
    )


def summarize(rows):
    actor, choice, predicted, observed, delta, cue, oracle, benefit, language, i, v = (
        rows.T
    )
    changed = choice != IV
    if not np.allclose(predicted[~changed], 0) or not np.allclose(
        observed[~changed], 0
    ):
        raise ValueError("unchanged package")

    def counts(x):
        return [int((x > 0).sum()), int((x == 0).sum()), int((x < 0).sum())]

    by_package = {}
    for j in np.unique(choice[changed]):
        use = choice == j
        by_package[str(int(j))] = {
            "n": int(use.sum()),
            "revealed": int(cue[use].sum()),
            "forecast": float(predicted[use].mean()),
            "realized": float(observed[use].mean()),
            "sign": counts(observed[use]),
            "text": counts(delta[use] * (language[use] > 0)),
            "new_still": counts(i[use]),
            "new_video": counts(v[use]),
        }
    if not np.all(benefit >= 0):
        raise ArithmeticError("invalid ceiling")
    return {
        "grants": len(rows),
        "speakers": len(np.unique(actor)),
        "changed": int(changed.sum()),
        "changed_speakers": len(np.unique(actor[changed])),
        "edits": by_package,
        "beneficial_changes": int((benefit > 0).sum()),
        "unobserved_hindsight_by_package": {
            str(int(j)): {
                "n": int((oracle == j).sum()),
                "mean_moment_contribution_per_buyer": float(
                    cluster(benefit * (oracle == j), actor).mean()
                ),
            }
            for j in np.unique(oracle)
        },
        "disagreement": {
            str(k): {
                "potential": int(((delta == k) & (cue == 0)).sum()),
                "chosen": int(((delta == k) & (cue == 0) & (language > 0)).sum()),
            }
            for k in (-1, 0, 1)
        },
    }


def run(root):
    torch.set_num_threads(1)
    seal = json.loads(Path("lock_v1.json").read_text())
    freeze.verify(root, seal)
    ref = json.loads(Path("final_v1.json").read_text())["models"]["supervised"]
    raw, _ = segments.load(root / "bins", "final")
    x = freeze.presentation(raw, root)
    rows = []
    for seed in SEEDS:
        _, model = fit.recover(root, "supervised", seed)
        law = freeze.restore_law(
            root, f"supervised-{seed}", seal["controller"][f"supervised-{seed}"]
        )
        data, m, q = freeze.infer(raw, x, model)
        decisions, first = confirm.choose(law, data.x, ref["static"])
        if confirm.digest(decisions, first, q) != ref["seed"][str(seed)]["trace"]:
            raise ValueError("changed reference")
        rows.append(inspect(law, data, m, q))
    return summarize(np.concatenate(rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    os.umask(0o077)
    freeze.write(a.output, run(a.root))
