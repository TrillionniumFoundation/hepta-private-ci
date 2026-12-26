"""Freeze every candidate and counterfactual head before reading the held-out scores."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..fit import program as original_program, stamp
from ..links import coefficients, connect, known_identity, similarities, summaries
from ..samples import ROUNDS, SOURCES, check, materialize, roster
from .transfer import ARMS, observed, stability, substitute

HERE = Path(__file__).parent
N = 104


def program():
    paths = ("PLAN.md", "fit.py", "transfer.py", "../training.json", "../scoring.py")
    return {name: sha256((HERE/name).read_bytes()).hexdigest() for name in paths}


def train(split, data):
    own = summaries(split.local, data)
    n = SOURCES
    weights = np.empty((ROUNDS, 2, len(ARMS), n, 321))
    graph = np.full((ROUNDS, 2, len(ARMS), n, 2), -1, dtype=np.int16)
    alternatives = np.empty((ROUNDS, 4, 4, n, 321))
    ranks = {k: np.empty((ROUNDS, 2, n, N)) for k in ("joint", "profile")}
    for r in range(ROUNDS):
        blocks = np.split(split.donor[r], 2, axis=1)
        check(not np.intersect1d(*blocks).size, "disjoint materials")
        halves = [summaries(ids, data) for ids in blocks]
        choices = []
        for j, receiver_pool in enumerate(halves):
            profiles = receiver_pool.profile
            choices.append(connect(own.profile, profiles, r))
            measures = similarities(own.profile, profiles)
            for k in ranks:
                ranks[k][r, j] = measures[k]
        for j in range(2):
            prior, now = choices[j], choices[1-j]
            training = halves[1-j]
            pairs = dict(frozen_joint=prior["joint"], frozen_profile=prior["profile"],
                         current_joint=now["joint"], current_profile=now["profile"],
                         random=prior["random"],
                         identity=known_identity(split.targets, split.providers, r))
            for a, arm in enumerate(ARMS):
                edges = pairs.get(arm)
                if edges is not None:
                    check((edges[:, 0] != edges[:, 1]).all(), "distinct edges")
                    graph[r, j, a] = edges
                if arm == "local" and (r or j):
                    weights[r, j, a] = weights[0, 0, a]
                else:
                    weights[r, j, a] = coefficients(own, training, N, edges, arm == "all")
            if j == 0:
                alternatives[r] = substitute(own, training, prior["joint"], split.providers)
    check(np.isfinite(weights).all() and np.isfinite(alternatives).all(), "finite")
    ref = ARMS.index("frozen_joint")
    check(np.array_equal(observed(alternatives, graph[:, 0, ref], split.providers),
                         weights[:, 0, ref]), "matched assignment")
    stats = {}
    for k in ranks:
        orig = graph[:, :, ARMS.index("frozen_"+k)]
        check(np.array_equal(orig, graph[:, ::-1, ARMS.index("current_"+k)]), "crossed")
        stats[k] = stability(ranks[k], orig, split.providers)
        stats[k]["same_edge"] = float((split.providers[orig] == split.targets[None, None, :, None]).mean())
    return dict(weights=weights, graph=graph, alternatives=alternatives), stats


def fit(repo, folder):
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    old = json.loads((HERE.parent/"training.json").read_text())
    check(old["program"] == original_program(), "original program")
    start = perf_counter()
    split = roster(repo)
    check(split.meta == old["split"], "locked roster")
    data = materialize(repo, split)
    loaded = perf_counter()
    arrays, stats = train(split, data)
    done = perf_counter()
    np.savez(work/"heads.npz", **arrays)
    (work/"fit_time.json").write_text(json.dumps(dict(load_s=loaded-start, fit_s=done-loaded)))
    return dict(program=program(), split=split.meta, arms=list(ARMS), weights=stamp(arrays),
                stability=stats, training_dialogues=len(data), directions=2, rounds=ROUNDS)


if __name__ == "__main__":
    print(json.dumps(fit(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
