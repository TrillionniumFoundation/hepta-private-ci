"""No target-score suffix enters the search for a parent or its shrinkage."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..hierarchy.clusters import (D, balanced, distances, embed, finish, group_sums, head,
                                  local_factors, shared_heads)
from ..hierarchy.fit import combine, program as upstream_program
from ..links import summaries
from ..samples import ROUNDS, check
from .gate import GATES, calibrate, folds
from .panels import BASE, G, K, cohorts

HERE = Path(__file__).parent
DIRECT = ("no_group", "nearest4", "pooled", "local", "global")


def program():
    paths = ("PLAN.md", "gate.py", "fit.py", "panels.py", "../training.json",
             "../samples.py", "../links.py", "../hierarchy/training.json")
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in paths}


def stamp(table):
    return {k: sha256(v.tobytes()).hexdigest() for k, v in table.items()}


def train(targets, ids, data):
    own = combine([summaries(v.local, v.data) for v in targets.values()])
    parts = folds(targets)
    factors = local_factors(own.gram)
    local = np.stack([head(g, b) for g, b in zip(own.gram, own.rhs, strict=True)])
    n = len(local)
    shape = (ROUNDS, 2, n)
    arrays = dict(weights=np.empty((*shape, G+len(DIRECT), D)),
                  selected=np.empty((*shape, len(GATES)), np.int16),
                  coefficients=np.empty((*shape, len(GATES))),
                  predicted=np.empty((*shape, len(GATES))), oof=np.empty((*shape, G)),
                  labels=np.empty((ROUNDS, 2, G, 4), np.int16),
                  nearest=np.empty((*shape, 4), np.int16))
    for r in range(ROUNDS):
        halves = [summaries(items, data) for items in np.split(ids[r], 2, axis=1)]
        for j, prospect in enumerate(halves):
            donor = halves[1-j]
            x, own_x = embed(prospect.profile, own.profile)
            groups, _ = balanced(x, G)
            centers = x[groups].mean(axis=1)
            def nearest(profile):
                xx = embed(prospect.profile, profile)[1]
                return np.argmin(distances(xx, centers), axis=1)
            choice = nearest(own.profile)
            four = np.argsort(-(own_x @ x.T), axis=1, kind="stable")[:, :4]
            gram, rhs = donor.gram.sum(axis=0), donor.rhs.sum(axis=0)
            global_head = head(gram, rhs)
            parents = np.vstack([global_head, shared_heads(
                *group_sums(donor.gram, donor.rhs, groups), global_head)])
            shared = np.broadcast_to(parents[:, None], (G+1, n, D))
            near = shared_heads(*group_sums(donor.gram, donor.rhs, four), global_head)
            adapted = finish(factors, own.rhs, np.concatenate([shared, near[None]]))
            pooled = np.stack([head(gram+g, rhs+b) for g, b in zip(own.gram, own.rhs, strict=True)])
            batch = np.concatenate([adapted, pooled[None], local[None], shared[:1]])
            arrays["weights"][r, j] = batch.transpose(1, 0, 2)
            arrays["labels"][r, j] = groups
            arrays["nearest"][r, j] = four
            result = calibrate(parts, shared, choice, nearest)
            for key, value in zip(("selected", "coefficients", "predicted", "oof"), result, strict=True):
                arrays[key][r, j] = value
    check(all(np.isfinite(v).all() for v in arrays.values()), "finite model archive")
    return arrays


def wire(users):
    size, moments = 321*8, 8*(321*322//2+321)
    return dict(clients=users, one_head=size, one_statistic=moments,
                upstream=K*moments, discovery_profiles=K*320*8,
                candidate_downlink=users*(G+1)*size, fixed_downlink=users*2*size,
                direct_global=users*size, cached_centroids=users*G*320*8,
                public_candidate_copy=(G+1)*size, public_centroid_copy=G*320*8)


def fit(repo, work):
    work = Path(work)
    work.mkdir(exist_ok=True, parents=True)
    prior = json.loads((BASE/"hierarchy/training.json").read_text())
    check(prior["program"] == upstream_program(), "prior")
    start = perf_counter()
    targets, ids, data, meta = cohorts(repo)
    loaded = perf_counter()
    arrays = train(targets, ids, data)
    done = perf_counter()
    np.savez(work/"heads.npz", **arrays)
    (work/"fit_time.json").write_text(json.dumps(dict(load_s=loaded-start, fit_s=done-loaded)))
    return dict(program=program(), inputs=meta, archive=stamp(arrays), direct=list(DIRECT),
                gates=list(GATES), rounds=ROUNDS, wire={str(n): wire(n) for n in (6, 9, 15)},
                support={k: v.overlap for k, v in targets.items()})


if __name__ == "__main__":
    print(json.dumps(fit(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
