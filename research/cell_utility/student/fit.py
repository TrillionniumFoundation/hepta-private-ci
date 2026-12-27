"""Frozen archive arm, on-visit correction and equal-label passive controls."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np

from moments import solve, quantize
from prefix import root
from .features import array, demonstrations, encode, inventory, tasks
from .retail import Episode, check, source_tools, partitions, LABELS

HERE = Path(__file__).parent


def fit(records, separated):
    weights = []
    for stage in (range(3) if separated else [None]):
        group = [r for r in records if stage is None or stage == r[1]]
        if not group:
            weights.append([[0]*65 for _ in LABELS])
            continue
        x, y = array(group)
        # Client partition is based on simulated account or original training task.
        buckets = np.array([int(r[0][:8], 16) % 8 for r in group])
        g, b = np.zeros((65, 65), np.int64), np.zeros((65, 8), np.int64)
        for i in range(8):
            part = buckets == i
            g += x[part].T @ x[part]
            b += x[part].T @ y[part]
        check(np.array_equal(g, x.T @ x) and np.array_equal(b, x.T @ y), "partition drift")
        weights.append(quantize(solve(g, b)))
    return weights


def winner(scores):
    ids = np.flatnonzero(scores == np.max(scores))
    return int(ids[0]) if len(ids) == 1 else -1


def collect(tools, db, pilot, initial):
    # Student sees each question once. Present only the first incorrect
    # visited state for correction. Never peek at an unvisited future state.
    weights = fit(initial, True)
    additions, passive, curve = [], [], []
    totals = Counter()
    for j, task in enumerate(pilot):
        episode = Episode(tools, db, task)
        key = root(["feedback", task.uid])
        while not episode.ended:
            obs = episode.observe()
            v = encode(obs)
            action = winner(np.asarray(weights[obs.stage]) @ np.array(v+(1,), dtype=np.int64))
            end = episode.step(action)
            if end.startswith("wrong"):
                additions.append((key, obs.stage, v, episode.correct))
                weights = fit(initial+additions, True)
        totals[end] += 1
        if (j+1) % 14 == 0:
            curve.append([j+1, totals["complete"], len(additions)])
    # Independent teacher rollouts. Select the same number of labels, without
    # any reference to their values. These labels are not student corrections.
    for task in pilot:
        episode = Episode(tools, db, task)
        while not episode.ended:
            obs = episode.observe()
            y = episode.target()
            passive.append((root(["feedback", task.uid]), obs.stage, encode(obs), y))
            episode.step(y)
    indices = np.random.default_rng(24122600).permutation(len(passive))[:len(additions)]
    return additions, [passive[i] for i in indices], curve


def train(repo):
    archive = repo / "data/tau2/results/final"
    tools, db = source_tools(repo)
    groups = partitions(db, archive)
    pilot = list(tasks(db, groups["feedback"], "feedback"))
    g, c = [demonstrations(archive, name) for name in ("gpt", "claude")]
    both = g+c
    corrections, passive, curve = collect(tools, db, pilot, both)
    recipes = {"gpt": (g, True), "claude": (c, True), "combined": (both, True),
               "combined_pooled": (both, False), "corrected": (both+corrections, True),
               "corrected_pooled": (both+corrections, False), "passive": (both+passive, True),
               "feedback_only": (corrections, True), "passive_only": (passive, True)}
    arms = {key: fit(*args) for key, args in recipes.items()}
    summary = dict(groups={k: [len(v), root(v)] for k, v in groups.items()},
                   training={k: inventory(v) for k, v in (("gpt", g), ("claude", c),
                                                          ("corrections", corrections), ("passive", passive))},
                   fit_digest=root(arms), models={k: root(v) for k, v in arms.items()},
                   stages=["identity", "read", "decision"], feedback_curve=curve,
                   rule="retail-v1", actions=list(LABELS))
    return arms, summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tau_root", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    arms, summary = train(args.tau_root)
    args.work.mkdir(parents=True, exist_ok=True)
    (args.work/"models.json").write_text(json.dumps(arms, separators=(",", ":")))
    print(json.dumps(summary, indent=2, sort_keys=True))
