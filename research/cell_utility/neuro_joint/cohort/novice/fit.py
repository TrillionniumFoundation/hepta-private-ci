"""Fit all branches before replay. Never reconstruct a small-budget prior from full-support heads."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.linalg import cho_factor, cho_solve

from ..hierarchy.clusters import D, balanced, distances, embed, group_sums, head, shared_heads
from ..hierarchy.fit import combine
from ..links import summaries
from ..online.initial import HERE as PREVIOUS, archive
from ..samples import ROUNDS, check
from ..support.panels import G, cohorts
from ..support.fit import stamp

HERE = Path(__file__).resolve().parent
N = (0, 1, 2, 4, 8, 16)
LAMBDA = (.5, 4.)
ARMS = ("local", "half", "quarter", "global", "centroid", "nearest4", "selected")
EPS = 1e-10


def program():
    paths = ("PLAN.md", "fit.py", "scoring.py", "../online/paths.py", "../online/initial.json",
             "../online/results.json", "../support/results.json", "../support/training.json",
             "../hierarchy/clusters.py", "../links.py", "../samples.py")
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in paths}


def inputs(targets, n):
    size = sum(len(p.local) for p in targets.values())
    if n == 0:
        return np.zeros((size, D, D)), np.zeros((size, D)), np.zeros((size, D-1))
    record = combine([summaries(p.local[:, :n], p.data) for p in targets.values()])
    return record.gram, record.rhs, record.profile[:, :D-1]


def solve_heads(gram, rhs, parents, reg):
    """One factorization per local design. The first three columns need no supplier."""
    if gram[-1, -1] == 0.:
        return parents.copy()
    factor = cho_factor(gram+reg*np.eye(len(gram)), check_finite=False)
    regular = reg*parents.reshape(-1, len(gram)) + rhs
    return cho_solve(factor, regular.T, check_finite=False).T.reshape(parents.shape)


def routes(n, profile, suppliers):
    """The caller supplies n-prefix means only; return None for an empty support set."""
    if n == 0:
        return None
    peer, groups, _, _, _, _ = suppliers
    x, target = embed(peer, profile)
    pick = distances(target, x[groups].mean(axis=1)).argmin(axis=1)
    near = np.argsort(-(target @ x.T), axis=1, kind="stable")[:, :4]
    return pick, near


def donors(ids, data, table):
    for r in range(ROUNDS):
        parts = [summaries(a, data) for a in np.split(ids[r], 2, axis=1)]
        for j, discovery in enumerate(parts):
            demand = parts[1-j]
            x = embed(discovery.profile, discovery.profile)[0]
            groups, _ = balanced(x, G)
            check(np.array_equal(groups, table["labels"][r, j]), "group drift")
            gram, rhs = demand.gram, demand.rhs
            base = head(gram.sum(axis=0), rhs.sum(axis=0))
            group = shared_heads(*group_sums(gram, rhs, groups), base)
            check(np.max(np.abs(base - table["weights"][r, j, :, G+4])) < EPS, "global drift")
            yield discovery.profile[:, :D-1], groups, base, group, gram, rhs


def fit(targets, ids, data, table):
    count = 2*ROUNDS
    size = sum(len(p.local) for p in targets.values())
    beta = np.empty((len(N), len(LAMBDA), size, count, len(ARMS), D))
    chosen = table["selected"].reshape(count, size, -1)
    alpha = table["coefficients"].reshape(count, size, -1)[:, :, 0].T
    blocks = [inputs(targets, n) for n in N]
    priors = np.zeros((len(N), size, count, len(ARMS), D))
    priors[:, :, :, 1, -1] = .5
    priors[:, :, :, 2, -1] = .25
    for r, supplier in enumerate(donors(ids, data, table)):
        _, _, base, group, gram, rhs = supplier
        for j, (n, block) in enumerate(zip(N, blocks, strict=True)):
            prior = priors[j, :, r]
            prior[:, 3:6] = base
            result = routes(n, block[2], supplier)
            if result is not None:
                pick, near = result
                prior[:, 4] = group[pick]
                prior[:, 5] = shared_heads(*group_sums(gram, rhs, near), base)
            if n == 16:
                # This old rule is not assigned to any smaller budget.
                prior[:, 6] = group[chosen[r, :, 0]]
                check(np.array_equal(pick, chosen[r, :, -1]), "full route")
                check(np.array_equal(near, table["nearest"].reshape(count, size, 4)[r]), "full nearest")
    for j, block in enumerate(blocks):
        for i, (gram, rhs) in enumerate(zip(*block[:2], strict=True)):
            for k, penalty in enumerate(LAMBDA):
                beta[j, k, i] = solve_heads(gram, rhs, priors[j, i], penalty)
    check(np.isfinite(beta).all(), "coefficients")
    check(np.all(beta[:, :, :, :, :3] == beta[:, :, :, :1, :3]), "supplier-free baselines")
    old = table["weights"].reshape(count, size, G+5, D).transpose(1, 0, 2, 3)
    local, full = beta[-1]
    source, run = np.indices((size, count))
    drift = [local[:, :, 0]-old[:, :, G+3], full[:, :, 3]-old[:, :, 0],
             full[:, :, 4]-old[source, run, chosen[:, :, -1].T+1],
             full[:, :, 5]-old[:, :, G+1], full[:, :, 6]-old[source, run, chosen[:, :, 0].T+1]]
    worst = float(max(np.abs(x).max() for x in drift))
    check(worst < EPS, "old paths")
    return dict(beta=beta, alpha=alpha, gram=blocks[-1][0]), worst


def initialize(repo, support, work):
    folder = Path(work)
    folder.mkdir(exist_ok=True, parents=True)
    started = perf_counter()
    old, table = archive(support)
    initial = json.loads((PREVIOUS/"initial.json").read_text())
    targets, ids, data, inputs = cohorts(repo)
    check(inputs == old["inputs"] and old["archive"] == initial["support_archive"], "support partition")
    prepared = perf_counter()
    arrays, worst = fit(targets, ids, data, table)
    check(stamp(arrays)["gram"] == initial["initial"]["gram"], "full local gram")
    done = perf_counter()
    np.savez(folder/"weights.npz", **arrays)
    (folder/"prepare.json").write_text(json.dumps(dict(load_s=prepared-started, fit_s=done-prepared)))
    return dict(program=program(), archive=stamp(arrays), source=old["archive"],
                n=N, penalties=LAMBDA, arms=ARMS, old_error=worst, roster=initial["roster"])


if __name__ == "__main__":
    print(json.dumps(initialize(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
