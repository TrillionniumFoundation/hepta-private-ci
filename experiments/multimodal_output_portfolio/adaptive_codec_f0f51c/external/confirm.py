"""Read a sealed study, score once on final actors and publish aggregate results only."""

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

import learn
import numpy as np
import torch
from portfolio import (
    ARMS,
    COST,
    IV,
    MASK,
    SEEDS,
    SOURCE,
    I,
    V,
    at,
    columns,
    interaction,
)

import fit
import freeze
import segments
from evidence import METHODS, assess, ce, cluster


def choose(law, z, fixed):
    n = len(z)
    b = freeze.CAP
    if fixed not in columns(b):
        raise ValueError("unfunded static plan")
    feedback, initial = law.execute(z, b)
    commit = law.plan(z[:, 0], b, False)
    indices = np.column_stack(
        (np.zeros(n, dtype=int), np.full(n, IV), np.full(n, fixed), commit, feedback)
    )
    if indices.shape != (n, len(METHODS)) or not np.isin(indices, columns(b)).all():
        raise ArithmeticError("inadmissible plan")
    return indices, initial


def outcome(q, m, indices):
    realized = np.stack([at(m, j) for j in indices.T], 1)
    qualities = q[np.arange(len(q))[:, None, None], SOURCE[indices], np.arange(4)]
    # Independent reconstruction by gathering all four selected heads.
    due = COST[indices] / 128
    average = qualities.mean(-1)
    floor = qualities.min(-1)
    np.testing.assert_allclose(
        realized, np.exp(-4 * (0.5 * (average + floor) - due)), rtol=1e-14, atol=1e-15
    )
    return realized, np.concatenate((qualities, floor[:, :, None], due[:, :, None]), -1)


def digest(*items):
    h = hashlib.sha256()
    for a in items:
        h.update(str(a.dtype).encode())
        h.update(str(a.shape).encode())
        h.update(a.tobytes())
    return h.hexdigest()


def frequencies(y):
    return {str(k): int(v) for k, v in sorted(Counter(y.tolist()).items())}


def score_arm(root, seal, raw, x, arm):
    static = seal["validation"][arm]["chosen"]
    traces = []
    detail = {}
    for seed in SEEDS:
        key = f"{arm}-{seed}"
        _, model = fit.recover(root, arm, seed)
        law = freeze.restore_law(root, key, seal["controller"][key])
        data, m, q = freeze.infer(raw, x, model)
        choices, first = choose(law, data.x, static)
        realized, metrics = outcome(q, m, choices)
        by = data.group
        cross, both = interaction(q)
        oracle = m[:, columns(freeze.CAP)].min(1)
        aux = np.column_stack((m[:, I], m[:, V], oracle, cross, both))
        cues = np.repeat([0, 1], len(raw["actor"]))
        traces.append((realized, metrics, choices, by, first, aux, cues))
        detail[str(seed)] = {
            "trace": digest(choices, first, q),
            "ce": dict(zip(METHODS, ce(cluster(realized, by)).tolist(), strict=True)),
        }
    r, met, plans, groups, order, z, labels = (
        np.concatenate(a) for a in zip(*traces, strict=True)
    )
    results = assess(r, groups)
    combined = cluster(met, groups).mean(0)
    diagnostics = cluster(z, groups).mean(0)
    results.update(
        {
            "primary": arm == "supervised",
            "static": static,
            "seed": detail,
            "rows": len(groups),
            "distinct_recordings": len(raw["actor"]),
            "mean_components": ["script", "still", "audio", "video", "min", "fee"],
            "mean": dict(zip(METHODS, combined.tolist(), strict=True)),
            "choices": {
                k: frequencies(j) for k, j in zip(METHODS, plans.T, strict=True)
            },
            "initial_grant": frequencies(order),
            "final_mask": frequencies(MASK[plans[:, -1]]),
            "versus_static_different": int((plans[:, -1] != static).sum()),
            "versus_commit_different": int((plans[:, -1] != plans[:, -2]).sum()),
            "ce_hidden": dict(
                zip(
                    METHODS,
                    ce(cluster(r[labels == 0], groups[labels == 0])).tolist(),
                    strict=True,
                )
            ),
            "ce_disclosed": dict(
                zip(
                    METHODS,
                    ce(cluster(r[labels == 1], groups[labels == 1])).tolist(),
                    strict=True,
                )
            ),
            "ce_i": -np.log(diagnostics[0]) / 4,
            "ce_v": -np.log(diagnostics[1]) / 4,
            "clairvoyant_ce": -np.log(diagnostics[2]) / 4,
            "mean_interaction": diagnostics[3],
            "iv_profitable_neither_single_profitable": int(z[:, 4].sum()),
            "iv_profitable_neither_single_profitable_actor_weight": diagnostics[4],
        }
    )
    return results


def run(root, lock):
    torch.set_num_threads(1)
    seal = json.loads(lock.read_text())
    freeze.verify(root, seal)
    raw, screen = segments.load(root / "bins", "final")
    if screen["source"] != 336:
        raise ValueError("unexpected roster")
    x = freeze.presentation(raw, root)
    result = {"lock": learn.sha(lock), "screen": screen, "models": {}}
    for arm in ARMS:
        result["models"][arm] = score_arm(root, seal, raw, x, arm)
        print(arm, result["models"][arm]["ce"], flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("root", "lock", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.output.exists():
        raise ValueError("results already recorded")
    freeze.write(args.output, run(args.root, args.lock))
