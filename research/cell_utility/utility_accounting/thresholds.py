"""Evaluation entry point. Output contains only aggregate measurements."""
import json
import sys

import numpy as np

from .accounting import check
from .decisions import policies, report
from .replay import brier, evaluate


def analyze(y, ids, scores, groups):
    refs = ("baseline", "matched")
    out = dict(dialogues=len(np.unique(ids)), steps=len(y), brier=brier(y, ids, scores),
               policies={}, groups={})
    for ref in refs:
        out["policies"][ref] = {}
        for k, p in policies(scores[ref], scores["mixed"]).items():
            out["policies"][ref][k] = report(y, ids, scores[ref], p)
        records = out["policies"][ref]
        total = records["replace"]["dialogues"]["brier_sum_gain"]
        parts = sum(records[k]["dialogues"]["brier_sum_gain"] for k in ("add_only", "cancel_only"))
        check(abs(total - parts) < 1e-10, "sum by direction")
    for name, group in groups.items():
        take = group[ids]
        check(take.any(), "empty group")
        subset = dict(dialogues=len(np.unique(ids[take])), steps=int(take.sum()))
        for ref in refs:
            subset[ref] = report(y[take], ids[take], scores[ref][:, take],
                                 scores["mixed"][:, take], False)
        out["groups"][name] = subset
    return out


if __name__ == "__main__":
    print(json.dumps(evaluate(*sys.argv[1:], analyze), sort_keys=True, indent=1, allow_nan=False))
