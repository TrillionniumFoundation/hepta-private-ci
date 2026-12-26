"""Recompute an aggregate at a caller-specified threshold without saving prediction curves."""
import argparse
import json

import numpy as np

from .decisions import fixed, policies, weights
from .replay import brier, evaluate


def measure(t):
    def analyze(y, ids, scores, groups):
        seeds = len(scores["mixed"])
        def subset(take):
            target = np.tile(y[take].astype(float), seeds)
            w, scale = weights(ids[take], seeds)
            table = {}
            for k in ("baseline", "matched"):
                a = scores[k][:, take].ravel()
                candidates = policies(a, scores["mixed"][:, take].ravel())
                table[k] = {name: fixed(target, a, b, w, scale, seeds, t)
                            for name, b in candidates.items()}
            return table
        return dict(brier=brier(y, ids, scores), threshold=t, overall=subset(slice(None)),
                    groups={k: subset(v[ids]) for k, v in groups.items()})
    return analyze


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("folder")
    parser.add_argument("threshold", type=float)
    args = parser.parse_args()
    if not 0 <= args.threshold <= 1:
        parser.error("threshold outside [0,1]")
    results = evaluate(args.repo, args.folder, measure(args.threshold))
    print(json.dumps(results, sort_keys=True, indent=1, allow_nan=False))
