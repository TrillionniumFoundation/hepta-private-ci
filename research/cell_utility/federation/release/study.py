"""Only public simulations. No private releases, identities, or adaptive feedback."""
import argparse
from collections import defaultdict
import json
from math import sqrt
from pathlib import Path
import subprocess

import numpy as np

from moments import quantize
from prefix import read, root, split
from student.features import demonstrations
from student.retail import check

from ..blocks import SOURCES, TRI, WIDTH, solve_heads, stats
from ..register import freeze
from ..transport import PIN, registration
from .schedules import CLIPS, DIM, EPS, EXPIRE, REPEATS, composition, describe, distance, schedules
from .utility import Proxy

SEED = 24122711


def load_rows(repo):
    ref = freeze()
    records = defaultdict(list)
    roster = None
    archive = repo / "data/tau2/results/final"
    for source in SOURCES:
        keys = split(read(archive, "retail", source)[0])[0]
        check(roster is None or roster == keys, "different teachers' inventories")
        roster = keys
        data = demonstrations(archive, source)
        check(root(data) == ref["training"][source]["commitment"], "archive selection")
        for row in data:
            records[row[0]].append(row)
    order = sorted(roster, key=lambda key: root(["release-v1", key]))
    check(set(records) <= set(order), "outside roster")
    return order, np.asarray([stats(records[key]).ravel() for key in order])


def clipped(data, maximum):
    norms = np.linalg.norm(data, axis=1)
    factors = maximum / np.maximum(maximum, norms)
    return data * factors[:, None], int((norms > maximum).sum())


def readouts(vector, sigma):
    # Restore symmetry after one draw on each upper triangle coordinate.
    models = {"ridge4": [], "noise_ridge": []}
    saturation = {k: 0 for k in models}
    for stage in vector.reshape(3, WIDTH):
        g, rhs = expand_float(stage)
        eigen, u = np.linalg.eigh(g)
        projected = np.maximum(eigen, 0)[:, None]
        for name in models:
            ridge = 4 if name == "ridge4" else 4 + 2 * sqrt(65) * sigma
            raw = u @ ((u.T @ rhs) / (projected + ridge))
            saturation[name] += int((np.abs(raw) > 8).sum())
            models[name].append(quantize(np.clip(raw, -8, 8)))
    return models, saturation


def expand_float(values):
    g = np.zeros((65, 65), dtype=np.float64)
    g[TRI] = values[:len(TRI[0])]
    g[TRI[1], TRI[0]] = g[TRI]
    return g, values[len(TRI[0]):].reshape(65, 8)


def evaluate(records, proxy, baseline):
    stats = {}
    for field in records[0]:
        x = np.array([r[field] for r in records])
        stats[field] = dict(mean=float(x.mean()), sd=float(x.std(ddof=0)),
                            min=int(x.min()), max=int(x.max()))
    stats["range_eligible_runs"] = sum(r["out_of_range"] == 0 for r in records)
    stats["pass"] = bool(
        stats["completed"]["mean"] >= baseline["completed"] - .05 * proxy.attempts and
        stats["approved"]["mean"] >= .90 * proxy.eligible and
        stats["wrong_proposals"]["mean"] <= baseline["wrong_proposals"] + .05 * proxy.attempts)
    return stats


def one_setting(schedule, matrix, clipped_rows, eps, cap, rng, proxy, binary, baseline, checks):
    k = int(matrix.sum(axis=0).max())
    sigma = cap * sqrt(k) / distance(eps)
    final_sigma = sigma * sqrt(len(schedule.final))
    batches = matrix @ clipped_rows
    collected = defaultdict(list)
    for _ in range(REPEATS):
        released = batches + rng.normal(0, sigma, (len(matrix), DIM))
        current = released[list(schedule.final)].sum(axis=0)
        models, saturated = readouts(current, final_sigma)
        for name, heads in models.items():
            counts = proxy.score(heads)
            if "first_noisy" not in checks:
                checks["first_noisy"] = proxy.verify(heads, None)
                try:
                    proxy.verify(heads, binary)
                except subprocess.CalledProcessError as exc:
                    check(b"OutputRangeViolation" in exc.stderr and counts["out_of_range"] > 0,
                          "unexpected native failure")
                    checks["first_noisy"]["rust_rejected"] = "OutputRangeViolation"
            if "first_range_valid_noise" not in checks and counts["out_of_range"] == 0:
                checks["first_range_valid_noise"] = dict(
                    schedule=schedule.name, clip=cap, epsilon=eps, method=name,
                    **proxy.verify(heads, binary))
            collected[name].append(dict(**counts, saturated=saturated[name]))
    return dict(schedule=schedule.name, clip=cap, epsilon=eps, sigma=sigma,
                final_sigma=final_sigma, scores={name: evaluate(trials, proxy, baseline)
                                                for name, trials in collected.items()})


def study(repo, binary):
    manifest = registration()
    keys, data = load_rows(repo)
    plans = list(schedules(keys))
    proxy = Proxy(repo)
    check(root(solve_heads(data.sum(axis=0).reshape(3, WIDTH))) == manifest["models"]["combined"]["heads"],
          "archive moment drift")
    final = data[EXPIRE:].sum(axis=0)
    exact = solve_heads(final.reshape(3, WIDTH))
    checks = dict(exact=proxy.verify(exact, binary))
    baseline = proxy.score(exact)
    rng = np.random.default_rng(SEED)
    clipped_inputs, controls = {}, {}
    for cap in CLIPS:
        values, changed = clipped(data, cap)
        clipped_inputs[cap] = values
        heads, _ = readouts(values[EXPIRE:].sum(axis=0), 0)
        controls[str(cap)] = dict(clipped_tasks=changed, **proxy.score(heads["ridge4"]))
    grid, costs = [], {}
    for plan in plans:
        a = plan.matrix()
        check(np.array_equal((a @ data)[list(plan.final)].sum(axis=0), final), "wrong retained tasks")
        costs[plan.name] = describe(plan)
        for cap in CLIPS:
            for eps in EPS:
                grid.append(one_setting(plan, a, clipped_inputs[cap], eps, cap, rng, proxy,
                                        binary, baseline, checks))
    check("first_range_valid_noise" in checks, "missing native validation")
    return dict(pin=PIN, seed=SEED, repeats=REPEATS, terminal_cases=proxy.attempts,
                eligible=proxy.eligible, cache_rows=len(proxy.counts), final_exact=baseline,
                clipping_only=controls, full_checks=checks, schedules=costs,
                hypothetical_composition=composition(len(plans)), grid=grid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tau_root", type=Path)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    print(json.dumps(study(args.tau_root, args.binary), indent=2, sort_keys=True))
