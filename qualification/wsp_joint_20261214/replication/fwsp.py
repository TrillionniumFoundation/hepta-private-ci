"""Reimplement protected linear compilation (FWSP v4, eq. 2) on the mod-3 cube."""
import csv
from pathlib import Path

from reproduce import BITS, LABELS, adam, flat, forward, grouped, init, np, plant

ROOT = Path(__file__).resolve().parent


def margin_residual(z, labels):
    """Euclidean projection onto true-logit >= competitor + 1 for three classes."""
    targets = z.copy()
    for i, label in enumerate(labels):
        other = np.delete(z[i], label) + 1.
        a, count = z[i, label], 1
        for lower in np.sort(other)[::-1]:
            if lower > a:
                a = (count * a + lower) / (count + 1)
                count += 1
        targets[i] = np.minimum(z[i], a - 1.)
        targets[i, label] = a
    return targets - z


def compile_update(x, r, k, policy):
    """X and K are column stacks of selected features. Bias remains frozen."""
    n = x.shape[0]
    eye = np.eye(n)
    rank = np.linalg.matrix_rank(k) if k.size else 0
    u = np.linalg.svd(k, full_matrices=True)[0][:, rank:] if policy == "hard" else eye
    ridge = 1e-4 * max(float(np.sum(x ** 2)) / n, 1e-10)
    gram = x @ x.T + ridge * eye
    if policy == "soft":
        gram += k @ k.T
    if u.shape[1] == 0:
        return np.zeros((3, n)), rank, float(np.linalg.norm(r))
    z = u.T @ x
    b = np.linalg.solve(u.T @ gram @ u, z @ r.T).T
    update = b @ u.T
    # Independent check of projected normal equations and residual lower bound.
    diff = (update @ gram - r @ x.T) @ u
    assert np.linalg.norm(diff) < 1e-7 * (1 + np.linalg.norm(r @ x.T))
    floor = np.linalg.norm(r - r @ np.linalg.pinv(z) @ z)
    assert np.linalg.norm(update @ x - r) + 1e-6 >= floor
    if policy == "hard":
        assert np.linalg.norm(update @ k) < 1e-7
    return update, rank, float(floor)


def repair(weights, diag, policy):
    x, y, _ = diag
    u, v, w = weights
    _, h, z = forward(weights, x)
    miss = z.argmax(axis=1) != y
    if not np.any(miss):
        return weights, dict(anchor_rank=0, residual_floor=0., residual=0., drift=0.)
    r = margin_residual(z[miss], y[miss]).T
    strength = np.linalg.norm(r @ h[miss], axis=0)
    idx = np.argsort(-strength, kind="stable")[:13]
    h = h[:, idx]
    a, k = h[miss].T, h[~miss].T
    d, rank, floor = compile_update(a, r, k, policy)
    head = w.copy()
    head[:, idx] += d
    info = dict(anchor_rank=rank, residual_floor=floor,
                residual=np.linalg.norm(d @ a - r), drift=np.linalg.norm(d @ k))
    return (u, v, head), info


def run():
    x, y, _ = grouped()
    rows = []
    # Match the first experiment by its exact seed and diagnostic indices.
    for seed in (101, 102, 103):
        clean = adam(init(seed), x, y, 1 / 17)
        assert np.all(forward(clean, BITS)[-1].argmax(axis=1) == LABELS)
        ids = np.random.default_rng(seed + 4000).choice(len(BITS), 64, replace=False)
        held = np.ones(len(BITS), bool)
        held[ids] = False
        diag = BITS[ids], LABELS[ids], 1 / 64
        for name, broken in plant(clean, diag).items():
            orig = forward(broken, BITS)[-1].argmax(axis=1) == LABELS
            for policy in ("free", "soft", "hard"):
                repaired, details = repair(broken, diag, policy)
                correct = forward(repaired, BITS)[-1].argmax(axis=1) == LABELS
                changed = int(np.count_nonzero(flat(repaired) - flat(broken)))
                assert changed <= 39
                rows.append(dict(seed=seed, fault=name, policy=policy, changed=changed,
                                 lost_correct=int(np.sum(orig & ~correct & held)),
                                 new_correct=int(np.sum(~orig & correct & held)),
                                 diagnostic_accuracy=correct[ids].mean(),
                                 unseen_accuracy=correct[held].mean(),
                                 full_accuracy=correct.mean(),
                                 passed=int(correct.mean() >= .99), **details))
    with (ROOT / "fwsp.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for policy in ("free", "soft", "hard"):
        part = [r for r in rows if r["policy"] == policy and r["fault"] not in ("double", "intact")]
        print(policy, sum(r["passed"] for r in part), np.mean([r["unseen_accuracy"] for r in part]),
              max(r["drift"] for r in part), sum(r["lost_correct"] for r in part),
              sum(r["new_correct"] for r in part))


if __name__ == "__main__":
    run()
