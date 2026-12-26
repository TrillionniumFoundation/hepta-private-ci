"""Enumerate the faults and resample whole speakers independently of the estimator."""

import itertools
import json
import math

import numpy as np

import contracts
import outcome_table as est


def pathwise(j, z, panel):
    vals = []
    for x, y in itertools.product(range(8), repeat=2):
        d, k = contracts.availability(j, z, x, y)
        scores = panel[d]
        q = scores[:4].tolist()
        r = sum(q) / 8 + min(q) / 2 - k / 128
        failure = k > 0 and (x == 0 or (k == 2 and y == 0))
        held = 0 if j == 0 else 1 if j in (1, 5) else 2
        vals.append(
            [
                -math.expm1(-4 * r) / 4,
                *scores,
                r,
                k,
                held,
                k == 2,
                failure,
                *[i == d for i in range(4)],
            ]
        )
    return np.mean(vals, axis=0)


def literal(person, ids, b, z, u):
    ix = np.concatenate([np.where(person == t)[0] for t in ids])
    s = 0
    for i in set(b[ix]):
        sub = ix[b[ix] == i]
        h = 0
        for j in set(z[sub]):
            values = u[sub[z[sub] == j]]
            avg = math.fsum(values) / len(values)
            h += len(values) * (avg - avg**2) / len(sub)
        s += len(sub) * (h - h**2) / len(ix)
    return s


def one_plan(j):
    a = np.zeros((4, 9), int)
    a[:, 0] = 4
    a[0, 0] = 0
    a[0, j] = 4
    return {
        "allocation": {
            "counts": [4] * 4,
            "tickets": [2**32],
            "budget": 8,
            "histograms": [a.tolist()],
        }
    }


def simulate(rng, n):
    panel = rng.random((n, 4, 10))
    panel[:, :, 0] = panel[:, :, 0] >= 0.5
    return panel


def verify():
    rng = np.random.default_rng(5617)
    b, z = np.arange(16) // 4, np.arange(16) % 4
    scores = simulate(rng, 16)
    peak = 0
    for j in range(9):
        u, metrics = est.settle(b, z, scores, one_plan(j))
        actual = np.column_stack((u, metrics))
        ref = np.stack([pathwise(j, i, scores[i]) for i in range(4)])
        peak = max(peak, np.max(abs(actual[:4] - ref)))
    if peak > 3e-15:
        raise ArithmeticError("payments or quality")
    # A nontrivial dyadic mixture and a missing root in the evaluation cohort.
    blend = one_plan(2)
    record = blend["allocation"]
    record["tickets"] = [2**31, 2**31]
    record["histograms"] += one_plan(8)["allocation"]["histograms"]
    u, m = est.settle(b, z, scores, blend)
    ref = np.stack([
        (pathwise(2, i, scores[i]) + pathwise(8, i, scores[i])) / 2
        for i in range(4)
    ])
    np.testing.assert_allclose(np.column_stack((u, m))[:4], ref, atol=3e-15, rtol=0)
    a = est.calibrate(b, z, scores[:, :, :4])
    p = est.quote([0, 1, 3, 4], a)
    est.marginal([0, 1, 3, 4], p)
    person = np.repeat(np.arange(12), np.arange(1, 13))
    root = person // 3
    signal = rng.integers(4, size=len(person))
    panels = simulate(rng, len(person))
    plans = ["stop", "half", est.quote(np.bincount(root), a)]
    w = est.resamples(12)
    ids = np.random.default_rng(919701).integers(12, size=(32768, 12))
    np.testing.assert_array_equal(w, np.eye(12, dtype=int)[ids].sum(1))
    selected = np.r_[0:128, 32767]
    largest = 0
    for plan in plans:
        u, m = est.settle(root, signal, panels, plan)
        rows, mass = est.aggregate(person, root, signal, u, list(range(12)))
        direct = [literal(person, ids[i], root, signal, u) for i in selected]
        via = est.draw(rows, mass, w)
        largest = max(largest, np.max(abs(via[selected] - direct)))
        if plan == "half" and not np.all(m[:, 11] == 0.5):
            raise ArithmeticError("uniform reference")
    if largest > 3e-16:
        raise ArithmeticError("nested evaluation")
    # Negative controls. No soft word or overcommitted plan may enter the estimator.
    rejected = 0
    for case in range(4):
        try:
            if case == 0:
                est.moment(np.full((16, 4, 4), 0.25))
            elif case == 1:
                est.marginal([1, 1, 1, 2], "half")
            elif case == 2:
                est.marginal([5, 3, 4, 4], one_plan(2))
            else:
                bad = one_plan(2)
                bad["allocation"]["histograms"][0][1][:2] = [3, 1]
                est.marginal([4] * 4, bad)
        except (ArithmeticError, ValueError):
            rejected += 1
    if rejected != 4:
        raise ArithmeticError("admission")
    return dict(
        enumerated=9 * 4 * 64,
        max_path_error=float(peak),
        checked_person_vectors=len(w),
        paired_nested_checks=len(selected) * len(plans),
        max_cluster_error=float(largest),
        negative_controls=rejected,
    )


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
