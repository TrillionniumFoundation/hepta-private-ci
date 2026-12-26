"""Commit the routing, every head and the held-out roster before evaluation."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..fit import program as original_program, stamp
from ..links import Moments, coefficients, summaries, similarities, top_two
from ..samples import SOURCES, ROUNDS, check, materialize, roster
from .clusters import (D, G, K, cocluster, diagnostics, finish, group_sums,
                       head, local_factors, routing, shared_heads)
from .panels import SEED, additional
from .wire import traffic

HERE = Path(__file__).parent
ARMS = ("hierarchy", "shuffled", "random_groups", "nearest4", "no_group",
        "pooled", "global", "local", "nearest2")


def program():
    names = ("PLAN.md", "panels.py", "clusters.py", "wire.py", "fit.py",
             "../training.json", "../scoring.py", "../../relay/source_credit/panels.py",
             "../../../transfer_domain/methods/model.py")
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in names}


def combine(matrix):
    return Moments(*(np.concatenate([getattr(m, k) for m in matrix])
                     for k in ("gram", "rhs", "profile")))


def stages(own, factors, discover, donor, random, shuffle):
    members, chosen, coin, nearest, trace = routing(discover.profile, own.profile, random)
    selected = top_two(similarities(own.profile, discover.profile)["profile"])
    check(np.array_equal(nearest[:, :2], selected), "two-neighbor reduction")
    g, b = donor.gram.sum(axis=0), donor.rhs.sum(axis=0)
    base = head(g, b)
    aggregate = np.broadcast_to(base, own.rhs.shape)
    group_g, group_b = group_sums(donor.gram, donor.rhs, members)
    leaders = shared_heads(group_g, group_b, base)
    # A separate root collects 26 group sums instead of all 104 contributions.
    distributed = head(group_g.sum(axis=0), group_b.sum(axis=0))
    alternative = shared_heads(group_g, group_b, distributed)
    group_random = shared_heads(*group_sums(donor.gram, donor.rhs, random), base)
    nearest4 = shared_heads(*group_sums(donor.gram, donor.rhs, nearest), base)
    parents = np.stack((leaders[chosen], leaders[shuffle[chosen]], group_random[coin],
                        nearest4, aggregate, alternative[chosen]))
    updated = finish(factors, own.rhs, parents)
    error = float(np.max(np.abs(updated[0] - updated[-1])))
    check(error < 1e-9, "distributed mismatch")
    pooled = np.stack([head(g+x, b+y) for x, y in zip(own.gram, own.rhs, strict=True)])
    local = np.stack([head(x, y) for x, y in zip(own.gram, own.rhs, strict=True)])
    pair = coefficients(own, donor, K, selected)
    rows = np.concatenate((updated[:5], np.stack((pooled, aggregate, local, pair))))
    return rows, members, chosen, nearest, coin, trace, error, base


def train(split, training, extra):
    original = summaries(split.local, training)
    own = combine([original] + [summaries(p.local, p.data) for p in extra.values()])
    n = len(own.rhs)
    factors = local_factors(own.gram)
    identity = np.array([np.flatnonzero(split.providers == s) for s in split.targets])
    weights = np.empty((ROUNDS, 2, len(ARMS), n, D))
    oracle = np.empty((ROUNDS, 2, SOURCES, D))
    groups = np.empty((ROUNDS, 2, G, 4), np.int16)
    selectors = np.empty((ROUNDS, 2, n), np.int16)
    nearest = np.empty((ROUNDS, 2, n, 4), np.int16)
    random = np.empty_like(groups)
    random_choice = np.empty_like(selectors)
    shuffle = np.empty((ROUNDS, 2, G), np.int16)
    audit, reuse, counts, error = [], [], [], 0.
    rng = np.random.default_rng([SEED, 101])
    for r in range(ROUNDS):
        halves = [summaries(block, training) for block in np.split(split.donor[r], 2, axis=1)]
        for direction in (0, 1):
            donor = halves[1-direction]
            random[r, direction] = rng.permutation(K).reshape(G, 4)
            shuffle[r, direction] = rng.permutation(G)
            result = stages(own, factors, halves[direction], donor,
                            random[r, direction], shuffle[r, direction])
            rows, members, chosen, closest, coin, trace, drift, base = result
            weights[r, direction] = rows
            groups[r, direction], selectors[r, direction] = members, chosen
            nearest[r, direction], random_choice[r, direction] = closest, coin
            error = max(error, drift)
            counts.append(len(trace))
            # Service labels are used only for the diagnostics and the oracle below.
            audit.append(diagnostics(members, chosen, split.providers))
            same = shared_heads(*group_sums(donor.gram, donor.rhs, identity), base)
            oracle[r, direction] = finish(factors[:SOURCES], original.rhs, same[None])[0]
        reuse.append(cocluster(*groups[r]))
    arrays = dict(weights=weights, oracle=oracle, groups=groups, selectors=selectors,
                  random=random, nearest=nearest, shuffle=shuffle, random_choice=random_choice)
    check(all(np.isfinite(v).all() for v in arrays.values()), "nonfinite")
    info = {k: float(np.mean([a[k] for a in audit])) for k in audit[0]}
    info.update(retained_pairs=float(np.mean(reuse)), max_distributed_error=error,
                iterations=[min(counts), max(counts)], total_receivers=n)
    return arrays, info


def fit(repo, folder):
    work = Path(folder)
    work.mkdir(exist_ok=True, parents=True)
    locked = json.loads((HERE.parent/"training.json").read_text())
    check(locked["program"] == original_program(), "upstream")
    start = perf_counter()
    split = roster(repo)
    check(split.meta == locked["split"], "split")
    training = materialize(repo, split)
    extra = additional(repo, split)
    loaded = perf_counter()
    arrays, diagnostics = train(split, training, extra)
    done = perf_counter()
    np.savez(work/"heads.npz", **arrays)
    (work/"fit_time.json").write_text(json.dumps(dict(load_s=loaded-start, fit_s=done-loaded)))
    return dict(program=program(), weights=stamp(arrays), original=split.meta,
                panels={k: v.meta for k, v in extra.items()}, diagnostics=diagnostics,
                arms=list(ARMS), wire={str(m): traffic(m) for m in (8, 14, 26, 48)})


if __name__ == "__main__":
    print(json.dumps(fit(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
