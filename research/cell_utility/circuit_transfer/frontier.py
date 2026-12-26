"""Exact finite ceilings for the exposed sample. No candidate selection for use."""
from fractions import Fraction
import json
from pathlib import Path
import sys

import numpy as np

from corpus import canonical, corpus, features
from experiment import HERE, freeze, save
from student import K, macro, predict


def frontier(truth, entry, success, ridge, original):
    """Rows are turns, columns the possible second cells, self for no edge."""
    groups, counts = np.unique([t.group for t in truth], return_counts=True)
    sizes = dict(zip(groups.tolist(), counts.tolist(), strict=True))
    if success.shape != (len(truth), K) or success.dtype != np.bool_:
        raise ValueError("shape")
    w = [Fraction(1, len(groups)*sizes[t.group]) for t in truth]

    def total(x):
        return sum((wt for wt, ok in zip(w, x, strict=True) if ok), Fraction(0))

    rows = np.arange(len(entry))
    local = success[rows, entry]
    current = success[rows, np.asarray(original)[entry]]
    per_turn = success.any(axis=1)
    fixed = []
    for i in range(K):
        scores = [total((entry == i) & column) for column in success.T]
        fixed.append(max([i] + list(range(K)), key=scores.__getitem__))
    oracle = success[rows, np.array(fixed)[entry]]
    if not total(per_turn) >= total(oracle) >= max(total(local), total(current)):
        raise ValueError("ceiling ordering")

    def metric(a):
        return dict(hits=int(a.sum()), macro=str(total(a)))

    return dict(local=metric(local), frozen=metric(current), entry_ceiling=metric(oracle),
                turn_ceiling=metric(per_turn), pooled=metric(ridge),
                pooled_alone=metric(ridge & ~per_turn), circuit_alone=metric(per_turn & ~ridge),
                both=metric(per_turn & ridge), neither=metric(~per_turn & ~ridge),
                union=metric(per_turn | ridge), selected_gap=str(total(oracle)-total(current)),
                fixed_partition_gap=str(total(per_turn)-total(oracle)),
                pooled_minus_best_fixed=str(total(ridge)-total(oracle)),
                turns_per_entry=np.bincount(entry, minlength=K).tolist())


def run(path):
    lock, model, cal, _ = freeze(path, {})
    if canonical(lock) != canonical(json.loads((HERE/"freeze.json").read_bytes())):
        raise ValueError("model drift")
    results = {}
    for name, turns in (("calibration", cal), ("test", corpus(path, score=True)[2])):
        x = features(turns)
        entry = (x@model["centers"].T).argmax(axis=1)

        def hits(arm, links=None):
            seqs, _ = predict(model, x, arm, links)
            return np.array([t.calls == a for t, a in zip(turns, seqs, strict=True)])

        success = np.stack([hits("graph", [j]*K) for j in range(K)], axis=1)
        out = frontier(turns, entry, success, hits("ridge"), lock["edges"]["graph"])
        if name == "calibration" and out["selected_gap"] != "0":
            raise ValueError("choice did not maximize selection metric")
        if name == "test":
            seq, _ = predict(model, x, "graph", lock["edges"]["graph"])
            if out["frozen"]["macro"] != str(macro(turns, seq)):
                raise ValueError("frozen route")
        results[name] = out
    return {"schema": "hepta.bfcl.frontier.v1", "exposed": True,
            "installable": False, "results": results}


if __name__ == "__main__":
    save(Path(sys.argv[2]), run(sys.argv[1]))
