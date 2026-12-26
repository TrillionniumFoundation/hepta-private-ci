"""Compare frozen and refitted graphs on the same held-out tasks."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..fit import program as original_program, stamp
from ..samples import SEED, SOURCES, check, materialize, roster
from ..scoring import score_heads
from .fit import HERE, program
from .transfer import ARMS, contrast, observed, reassign

DRAWS = 10000


def expected_overlap(edges, providers):
    """Random within-class addressing preserves each half's chosen class multiset."""
    a, b = providers[edges[:, 0]], providers[edges[:, 1]]
    # Class counts m and n give m*n/4 expected shared addresses out of two seats.
    return float((a[..., :, None] == b[..., None, :]).sum(axis=(-2, -1)).mean() / 8)


def summarize(split, arrays, data):
    brier, hit = score_heads(data, split.held, arrays["weights"])
    other, _ = score_heads(data, split.held, arrays["alternatives"])
    metrics, paired = {}, {}
    counts = np.random.default_rng([SEED, 81]).multinomial(
        SOURCES, np.full(SOURCES, 1/SOURCES), size=DRAWS)
    for i, arm in enumerate(ARMS):
        rows = brier[:, :, i, :]
        metrics[arm] = dict(brier=float(rows.mean()), hit=float(hit[:, :, i, :].mean()),
                            direction_brier=rows.mean(axis=(0, 2)).tolist(),
                            worst=float(rows.mean(axis=(0, 1)).max()))
        if arm.startswith("frozen"):
            paired[arm] = {key: contrast(rows, brier[:, :, j, :], counts)
                           for j, key in enumerate(ARMS) if key != arm}
    a = ARMS.index("frozen_joint")
    edges = arrays["graph"][:, 0, a, :, :]
    ref = observed(other, edges, split.providers)
    error = float(np.abs(ref - brier[:, 0, a, :]).max())
    check(error < 1e-12, "substitution")
    swaps = reassign(other, edges, split.providers)
    gates = {key: row["random"]["passed"] for key, row in paired.items()}
    gates["address_value"] = swaps["passed"]
    overlaps = {a: expected_overlap(arrays["graph"][:, :, ARMS.index(a)], split.providers)
                for a in paired}
    return dict(metrics=metrics, contrasts=paired, within_service=swaps, gates=gates,
                expected_address_overlap=overlaps,
                matched_error=error, draws=DRAWS)


def score(repo, folder):
    work = Path(folder)
    frozen = json.loads((HERE/"training.json").read_text())
    original = json.loads((HERE.parent/"training.json").read_text())
    check(frozen["program"] == program() and original["program"] == original_program(), "binding")
    with np.load(work/"heads.npz", allow_pickle=False) as f:
        arrays = {k: f[k] for k in f.files}
    check(stamp(arrays) == frozen["weights"] and frozen["arms"] == list(ARMS), "heads")
    start = perf_counter()
    split = roster(repo)
    check(split.meta == original["split"] == frozen["split"], "partitions")
    data = materialize(repo, split, held=True)
    loaded = perf_counter()
    report = summarize(split, arrays, data)
    done = perf_counter()
    report.update(dialogues=len(data), steps=sum(len(y) for _, y in data.values()),
                  weights=frozen["weights"])
    timing = dict(load_s=loaded-start, score_s=done-loaded,
                  fit=json.loads((work/"fit_time.json").read_text()))
    (work/"timing.json").write_text(json.dumps(timing, sort_keys=True, indent=1) + "\n")
    return report


if __name__ == "__main__":
    print(json.dumps(score(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
