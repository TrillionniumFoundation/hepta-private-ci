"""Exact old-score changes when the next cohort introduces only new classes."""
import argparse
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import hybrid as h
from . import clinc as c, study_stream as study


def changes(old, new, truth, drift):
    rows = np.arange(len(old))
    before = old.argmax(axis=1)
    full = np.column_stack((old+drift, new))
    old_after = (old+drift).argmax(axis=1)
    after = full.argmax(axis=1)
    top = old[rows, before]
    margin = top-np.partition(old, -2, axis=1)[:, -2]
    bound = np.abs(drift).max(axis=1)
    certified = (margin-2*bound > 1e-10) & (top-bound-new.max(axis=1) > 1e-10)
    correct = truth == before
    lost_order = correct & (old_after != before)
    overtaken = correct & (old_after == before) & (after != before)
    recovered = ~correct & (after == truth)
    checks = dict(rows=len(old), before=int(correct.sum()), after=int(np.sum(after == truth)),
                  lost_old_order=int(lost_order.sum()), lost_new_winner=int(overtaken.sum()),
                  recovered=int(recovered.sum()), unchanged=int(np.sum(before == after)),
                  guaranteed=int(certified.sum()), guaranteed_correct=int(np.sum(certified & correct)),
                  false_guarantees=int(np.sum(certified & (before != after))))
    if (checks["false_guarantees"] or checks["before"]+checks["recovered"] !=
            checks["after"]+checks["lost_old_order"]+checks["lost_new_winner"]):
        raise ArithmeticError("retention accounting")
    return checks


def compare(prior, addition, test):
    x, y = prior
    u, labels = addition
    ids, new_ids = np.unique(y), np.unique(labels)
    if np.intersect1d(ids, new_ids).size:
        raise ValueError("needs disjoint labels")
    dev, truth = test
    keep = np.isin(truth, ids)
    z, target = dev[keep], np.searchsorted(ids, truth[keep])
    old = h.readout(x, (y[:, None] == ids[None, :]).astype(float))
    gram = x.T @ x+u.T @ u+h.RIDGE*np.eye(x.shape[1])
    error = u @ old
    change = -np.linalg.solve(gram, u.T @ error)
    added = np.linalg.solve(gram, u.T @ (labels[:, None] == new_ids[None, :]).astype(float))
    before, drift, new = z @ old, z @ change, z @ added
    all_x = np.vstack((x, u))
    classes = np.r_[ids, new_ids]
    expected = z @ h.readout(all_x, (np.r_[y, labels][:, None] == classes[None, :]).astype(float))
    result = np.column_stack((before+drift, new))
    residual = float(np.abs(result-expected).max())
    if residual >= 1e-7 or np.any(expected.argmax(axis=1) != result.argmax(axis=1)):
        raise ArithmeticError("profile update and direct solve disagree")
    return dict(**changes(before, new, target, drift), max_error=residual)


def run(root):
    chunks, test, data = study.prepare(root)
    frozen = json.loads((Path(__file__).parent/"class_stream_results.json").read_bytes())
    for name in ("archive", "schedule", "features", "test_counts", "removed"):
        if data[name] != frozen["inputs"][name]:
            raise ValueError("panel drift")
    path = [compare(study.stack(chunks[:i]), chunks[i], test) for i in range(1, len(chunks))]
    terminal = compare(chunks[0], study.stack(chunks[1:]), test)
    return dict(per_batch=path, initial_to_final=terminal, identity=data["features"],
                source=c.digest(Path(__file__).read_bytes()), parent=c.digest(c.canonical(frozen)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.root)).decode())
