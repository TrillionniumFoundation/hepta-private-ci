"""Additional head-first screening and abstention on disjoint model seeds."""
import csv
from itertools import combinations
from pathlib import Path

from joint import joint, novel_fault
from reproduce import (BITS, LABELS, adam, edit, flat, forward, grouped, init, measure,
                       np, plant, proposals)

ROOT = Path(__file__).resolve().parent


def rotate_fault(clean, diag):
    u, v, w = clean
    theta = .7
    rot = np.array([[np.cos(theta), -np.sin(theta)],
                    [np.sin(theta), np.cos(theta)]])
    candidates = []
    for i, j in combinations(range(len(u)), 2):
        a = u.copy()
        a[[i, j]] = rot @ u[[i, j]]
        candidates.append((a, v, w))
    return max(candidates, key=lambda item: measure(item, diag))


def head_first(weights, diag, extend=False):
    # Exactly one no-op, 16 head, 528 first-layer and optionally 16 middle
    # proposals. Never use the injected fault or the clean parameters.
    if measure(weights, diag)[0] == 0:
        return weights, 1
    source, count = edit(weights, diag, allowed={"out"})
    choices = [source] + [c for op, c in proposals(source) if op in {"in", "swap"}]
    if extend:
        u, v, w = weights
        for i in range(len(v)):
            a = v.copy()
            a[i] *= -1
            choices.append((u, a, w))
    best = min(choices, key=lambda item: measure(item, diag))
    assert np.count_nonzero(flat(best) - flat(weights)) <= 40
    return best, count + len(choices) - 1


def matched(weights, diag, mode, seed):
    """Score 1 no-op + 16 output + 528 first-layer + 16 middle options."""
    if measure(weights, diag)[0] == 0:
        return weights, 1
    u, v, w = weights
    heads = [weights] + [c for op, c in proposals(weights) if op == "out"]
    if mode == "ranked":
        h = forward(weights, diag[0])[1]
        strength = np.linalg.norm(w[:, :16] - w[:, :16].mean(axis=0), axis=0)
        route = np.full(528, np.argmax(strength * h.mean(axis=0)) + 1)
    elif mode == "unconditioned":
        route = np.zeros(528, dtype=int)
    elif mode == "random":
        route = np.random.default_rng(seed).integers(17, size=528)
    else:
        raise ValueError(mode)
    first = [c[0] for op, c in proposals(weights) if op in {"in", "swap"}]
    options = heads + [(a, v, heads[j][2]) for a, j in zip(first, route)]
    for i in range(len(v)):
        a = v.copy()
        a[i] *= -1
        options.append((u, a, w))
    assert len(options) == 561
    return min(options, key=lambda item: measure(item, diag)), len(options)


def run():
    rows = []
    x, y, _ = grouped()
    accepted = 0
    for seed in range(301, 341):
        clean = adam(init(seed), x, y, 1 / 17)
        if not np.all(forward(clean, BITS)[-1].argmax(axis=1) == LABELS):
            print("base skipped (imperfect)", seed, flush=True)
            continue
        rng = np.random.default_rng(seed + 4000)
        ids = rng.choice(len(BITS), 128, replace=False)
        held = np.ones(len(BITS), bool)
        held[ids] = False
        diag = BITS[ids[:64]], LABELS[ids[:64]], 1 / 64
        check = BITS[ids[64:]], LABELS[ids[64:]], 1 / 64
        original = plant(clean, diag)
        cases = {"double": original["double"], "middle": novel_fault(clean, diag),
                 "rotation": rotate_fault(clean, diag), "intact": clean}
        for name, broken in cases.items():
            proposals_by_method = {
                "broken": (broken, 0),
                "greedy": edit(broken, diag, rounds=2),
                "joint": joint(broken, diag),
                "head_first": head_first(broken, diag),
                "extended": head_first(broken, diag, extend=True),
                **{key: matched(broken, diag, key, seed + 8000)
                   for key in ("ranked", "unconditioned", "random")},
            }
            for method, (repaired, count) in proposals_by_method.items():
                correct = forward(repaired, BITS)[-1].argmax(axis=1) == LABELS
                changed = np.count_nonzero(flat(repaired) - flat(broken))
                ok = (changed > 0 and measure(repaired, diag)[0] == 0
                      and measure(repaired, check)[0] == 0)
                rows.append(dict(seed=seed, fault=name, method=method, diagnostic_ops=count,
                                 changed=changed,
                                 exact_restore=int(np.array_equal(flat(clean), flat(repaired))),
                                 diagnostic_accuracy=correct[ids[:64]].mean(),
                                 validation_accuracy=correct[ids[64:]].mean(),
                                 unseen_accuracy=correct[held].mean(),
                                 full_accuracy=correct.mean(),
                                 passed=int(correct.mean() >= .99), accept=int(ok)))
        accepted += 1
        if accepted == 12:
            break
    assert len(rows) == 384
    with (ROOT / "budget.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for name in cases:
        for method in sorted(set(row["method"] for row in rows)):
            part = [row for row in rows if row["fault"] == name and row["method"] == method]
            print(name, method, "pass", sum(row["passed"] for row in part),
                  "accept", sum(row["accept"] for row in part),
                  "unseen", round(np.mean([row["unseen_accuracy"] for row in part]), 4),
                  "ops", np.mean([row["diagnostic_ops"] for row in part]))


if __name__ == "__main__":
    run()
