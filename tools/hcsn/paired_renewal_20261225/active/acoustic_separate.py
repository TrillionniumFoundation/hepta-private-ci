"""Cross-fit on nine development speakers and lock methods before checking speaker 11."""

import json
import sys
import time
from pathlib import Path

import torch
from torch.nn import functional as F

from acoustic_cv import encode
from acoustic_model import ARMS, combined, fit, hit, project, transform
from hear_search import load


@torch.no_grad()
def one(train, target, key):
    x, y = train
    v, t = target
    start = time.perf_counter()
    p = project(x, y)
    prep = time.perf_counter() - start
    report = {"held": key, "n": len(v), "projection": prep, "methods": {}}
    scores = {}
    for arm in ARMS:
        (mu, w), elapsed = fit(x, y, arm, p)
        start = time.perf_counter()
        z = transform(v, arm, p)
        fitted = F.normalize(z - mu) @ w
        pred = time.perf_counter() - start
        scores[arm] = F.normalize(z - z.mean(0)) @ w
        parameters = (
            w.numel()
            + mu.numel()
            + (sum(c.numel() for c in p) if arm != "linear" else 0)
        )
        report["methods"][arm] = {
            "correct": hit(fitted, t),
            "total_fit": elapsed + (prep if arm != "linear" else 0),
            "apply": pred,
            "parameters": parameters,
        }
    space = v.flatten(1)
    start = time.perf_counter()
    answers = combined(space, scores)
    report["smooth_seconds"] = time.perf_counter() - start
    report["batch"] = {k: hit(z, t) for k, z in answers.items()}
    order = torch.randperm(len(v), generator=torch.Generator().manual_seed(113))
    rev = order.argsort()
    repeated = combined(space[order], {k: z[order] for k, z in scores.items()})
    report["permuted"] = max(
        int((repeated[k][rev].argmax(1) != z.argmax(1)).sum())
        for k, z in answers.items()
    )
    report["score_max"] = max(
        float((repeated[k][rev] - z).abs().max()) for k, z in answers.items()
    )
    print(
        key,
        *[round(100 * r["correct"] / len(v), 2) for r in report["methods"].values()],
        max(report["batch"].values()),
        report["permuted"],
        flush=True,
    )
    return report


def run(path):
    torch.set_num_threads(1)
    (x, y, s), test = load(path, False)
    assert test is None
    x = encode(x, "roll")

    def fold(held):
        mask = (s != 11) & (s != held)
        return one((x[mask], y[mask]), (x[s == held], y[s == held]), held)

    rows = [fold(k) for k in sorted(set(s.tolist()) - {11})]
    singles = {
        k: sum(r["methods"][k]["correct"] / r["n"] for r in rows) / len(rows)
        for k in ARMS
    }
    batches = {
        k: sum(r["batch"][k] / r["n"] for r in rows) / len(rows)
        for k in rows[0]["batch"]
    }
    selection = {
        "single": max(singles, key=singles.get),
        "batch": max(batches, key=batches.get),
    }
    for k in ARMS:
        selection[k] = max(
            [m for m in batches if m.removeprefix("scaled_").startswith(k + "_")],
            key=batches.get,
        )
    Path("acoustic_fold.json").write_text(json.dumps(selection, indent=1) + "\n")
    print(selection, flush=True)
    row = fold(11)
    for k in ARMS:
        print(
            k,
            round(singles[k], 5),
            selection[k],
            round(batches[selection[k]], 5),
            row["batch"][selection[k]],
            flush=True,
        )
    return {
        "selection": selection,
        "single": singles,
        "batch": batches,
        "folds": rows,
        "validation": row,
    }


if __name__ == "__main__":
    Path("acoustic_separate.json").write_text(
        json.dumps(run(sys.argv[1]), allow_nan=False, separators=(",", ":")) + "\n"
    )
