"""Post hoc joint-search experiment. The seed range is disjoint from reproduce.py."""
import csv
from pathlib import Path

from reproduce import (BITS, LABELS, adam, edit, fit, flat, forward, grouped, init,
                       measure, np, plant, proposals)

ROOT = Path(__file__).resolve().parent


def joint(weights, diag):
    # All pairs of a first-layer edit (or none) and an output sign flip
    # (or none) fit a 40-coordinate budget. Reuse hidden activations.
    u, v, w = weights
    x, y, _ = diag
    best, score = weights, measure(weights, diag)
    if score[0] == 0:
        return best, 1
    outs = np.repeat(w[None, :, :], 17, axis=0)
    inds = np.arange(16)
    outs[inds + 1, :, inds] *= -1
    labels = np.arange(len(y))
    options = [u] + [c[0] for op, c in proposals(weights) if op != "out"]
    for a in options:
        h = forward((a, v, w), x)[1]
        z = h @ outs[:, :, :-1].transpose(0, 2, 1) + outs[:, None, :, -1]
        mistakes = (z.argmax(axis=2) != y).sum(axis=1)
        ce = (np.logaddexp.reduce(z, axis=2) - z[:, labels, y]).mean(axis=1)
        i = np.lexsort((ce, mistakes))[0]
        loss = int(mistakes[i]), float(ce[i])
        if loss < score:
            best, score = (a, v, outs[i]), loss
    assert np.count_nonzero(flat(best) - flat(weights)) <= 40
    assert measure(best, diag)[0] == score[0]
    return best, 17 * len(options)


def novel_fault(clean, diag):
    # Middle-layer sign changes do not occur in the structural dictionary.
    u, v, w = clean
    cases = []
    for i in range(len(v)):
        a = v.copy()
        a[i] *= -1
        cases.append((u, a, w))
    return max(cases, key=lambda item: measure(item, diag))


def run():
    rows = []
    x, y, _ = grouped()
    accepted = 0
    for seed in range(201, 241):
        clean = adam(init(seed), x, y, 1 / 17)
        if not np.all(forward(clean, BITS)[-1].argmax(axis=1) == LABELS):
            print("base skipped (imperfect)", seed, flush=True)
            continue
        ids = np.random.default_rng(seed + 4000).choice(len(BITS), 64, replace=False)
        held = np.ones(len(BITS), bool)
        held[ids] = False
        diag = BITS[ids], LABELS[ids], 1 / 64
        original = plant(clean, diag)
        cases = {"double": original["double"], "unseen_family": novel_fault(clean, diag),
                 "intact": clean}
        for name, broken in cases.items():
            print(seed, name, flush=True)
            models = {"broken": (broken, 0), "greedy": edit(broken, diag, rounds=2),
                      "joint": joint(broken, diag)}
            if name != "intact":
                models["adam40_64"] = fit(broken, diag), 3000
                models["adam40_full"] = fit(broken, diag, full=True), 3000
                models["adam_dense_full"] = fit(broken, diag, full=True, dense=True), 3000
            for method, (repaired, probes) in models.items():
                correct = forward(repaired, BITS)[-1].argmax(axis=1) == LABELS
                rows.append(dict(seed=seed, fault=name, method=method, diagnostic_ops=probes,
                                 changed=np.count_nonzero(flat(repaired) - flat(broken)),
                                 exact_restore=int(np.array_equal(flat(clean), flat(repaired))),
                                 diagnostic_accuracy=correct[ids].mean(),
                                 unseen_accuracy=correct[held].mean(),
                                 full_accuracy=correct.mean(), passed=int(correct.mean() >= .99)))
        accepted += 1
        if accepted == 12:
            break
    assert len(rows) == 180
    with (ROOT / "joint.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for name in cases:
        for method in sorted(set(row["method"] for row in rows)):
            part = [row for row in rows if row["fault"] == name and row["method"] == method]
            if part:
                print(name, method, sum(row["passed"] for row in part),
                      np.mean([row["unseen_accuracy"] for row in part]))


if __name__ == "__main__":
    run()
