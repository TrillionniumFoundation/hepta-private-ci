"""Exact root isolation and paired inference when procurement fails before any spending."""

import argparse
import json
import os
from fractions import Fraction as Q
from pathlib import Path

import assessment as ev
import numpy as np
import sympy as sp
import torch
from blend_rule import SEEDS
from freeze_nine import canonical, digest, verify
from policy_tree import PRICE
from recursive_value import history
from screen import load
from select_rule import save, sha
from train_nine import key

GRID = (0.0, 0.10, 0.25, 0.5, 0.75, 1.0)
X = sp.Symbol("x")
PAIRS = {
    "hepta": ("hepta-E-flex", "hepta-S-flex"),
    "direct": ("direct-E-flex", "direct-S-flex"),
    "commit": ("hepta-E-commit", "hepta-S-commit"),
    "direct_commit": ("direct-E-commit", "direct-S-commit"),
    "warm": ("hepta-E-flex", "hepta-W-flex"),
    "direct_warm": ("direct-E-flex", "direct-W-flex"),
    "dynamics": ("hepta-E-flex", "direct-E-flex"),
    "regularized": ("hepta-H-flex", "hepta-E-flex"),
    "direct_regularized": ("direct-H-flex", "direct-E-flex"),
    "curvature": ("hepta-L-flex", "hepta-E-flex"),
    "training_restriction": ("hepta-C-flex", "hepta-E-flex"),
}


def exact(parts):
    # Float inputs are per-person contributions to p, E[u], E[u_now], E[n].
    m, s, early, count = (
        [sum(Q(float(x)) for x in col) / len(col) for col in t.T] for t in parts
    )
    ans = [Q(0)] * 5
    for b in range(4):
        ids = range(b * 4, b * 4 + 4)
        p = sum(m[i] for i in ids)
        if not p:
            continue
        h = [Q(0)] * 3
        for i in ids:
            if not m[i]:
                continue
            diff = early[i] - s[i]
            bill = Q(PRICE) * count[i]
            h[0] += s[i] - s[i] ** 2 / m[i] - bill
            h[1] += diff - 2 * s[i] * diff / m[i] + bill
            h[2] -= diff**2 / m[i]
        for i, v in enumerate(h):
            ans[i] += v
            for j, w in enumerate(h):
                ans[i + j] -= v * w / p
    return tuple(ans)


def curve(parts, w):
    m, s, early, count = ((w @ v).reshape(len(w), 4, 4) for v in parts)
    p = m.sum(2)

    def divide(a, b):
        return np.divide(a, b, out=np.zeros_like(a), where=b > 0)

    d = early - s
    h = [
        (s - divide(s * s, m) - PRICE * count).sum(2),
        (d - divide(2 * s * d, m) + PRICE * count).sum(2),
        -divide(d * d, m).sum(2),
    ]
    v = np.zeros((len(w), 5))
    for i, a in enumerate(h):
        v[:, i] += a.sum(1)
        for j, c in enumerate(h):
            v[:, i + j] -= divide(a * c, p).sum(1)
    return v


def isolate(a):
    poly = sp.Poly(sum(sp.Rational(q) * X**i for i, q in enumerate(a)), X, domain="QQ")
    if poly.is_zero:
        return {"identical": True, "cuts": [], "signs": [0]}
    roots = poly.intervals(inf=0, sup=1, eps=sp.Rational(1, 10**16))
    signs = []
    prev = sp.Rational(0)
    cuts = []
    for (lo, hi), multiplicity in roots:
        if prev < lo:
            signs.append(int(sp.sign(poly.eval((prev + lo) / 2))))
        cuts.append(
            {
                "bracket": [str(lo), str(hi)],
                "p": float((lo + hi) / 2),
                "multiplicity": int(multiplicity),
            }
        )
        prev = hi
    if prev < 1:
        signs.append(int(sp.sign(poly.eval((prev + 1) / 2))))
    return {"identical": False, "cuts": cuts, "signs": signs}


def assess(a, mat, n):
    np.testing.assert_allclose(mat[0], [float(q) for q in a], rtol=0, atol=3e-14)
    shown = (a[0], sum(a[1:]))
    values = []
    for p in GRID:
        shift = mat @ np.array([p**i for i in range(5)])
        values.append(
            {
                "p": p,
                "mean": float(shift[0]),
                "paired": np.quantile(shift[1 + n :], [0.025, 0.975]).tolist(),
                "leave_one": [
                    float(shift[1 : n + 1].min()),
                    float(shift[1 : n + 1].max()),
                ],
            }
        )
    return {
        "coefficients": [float(q) for q in a],
        "unobserved": isolate(a),
        "announced": isolate(shown),
        "points": values,
    }


def analyze(dest, primary, score, index, study, known, cut):
    lock = json.loads(primary.read_bytes())
    d = json.loads(score.read_bytes())
    stage = d["stage"]
    if stage not in ("validation", "final") or d["lock"] != sha(primary):
        raise ValueError("reference")
    raw, meta = load(study, stage, index)
    if canonical(meta) != canonical(lock["integrity"][stage]) or known & set(
        raw["actor"]
    ):
        raise ValueError("unknown population")
    law = history(raw, cut)
    del raw
    n = len(np.unique(law.actor))
    w = ev.draws(n)
    entries = {}
    for item in sorted({k for pair in PAIRS.values() for k in pair}):
        kind, arm, mode = item.split("-")
        matrices = []
        coefficients = []
        for seed in SEEDS:
            name = key(kind, seed, arm)
            policy = lock["rules"][name]["plans"]
            g = np.load(
                dest / (stage + "-grades") / (name + ".npy"), allow_pickle=False
            )
            if digest(g) != d["grade_digests"][name]:
                raise ValueError("unbound data")
            m, s, c = ev.by_actor(law, g, ev.plan_for(policy, mode))
            _, early, _ = ev.by_actor(law, g, ev.plan_for(policy, "now"))
            data = (m, s, early, c)
            coef = exact(data)
            mat = np.concatenate([curve(data, y) for y in np.array_split(w, 8)])
            np.testing.assert_allclose(
                mat[0], list(map(float, coef)), rtol=0, atol=1e-14
            )
            row = d["details"][name]
            if (
                max(
                    abs(float(coef[0]) - row[mode]["J"]),
                    abs(float(sum(coef)) - row["now"]["J"]),
                )
                > 1e-14
            ):
                raise ArithmeticError("endpoint")
            matrices.append(mat)
            coefficients.append(coef)
        entries[item] = (
            tuple(sum(r) / len(SEEDS) for r in zip(*coefficients, strict=True)),
            np.mean(matrices, axis=0),
        )
    report = {}
    for k, (a, b) in PAIRS.items():
        coef = tuple(v - t for v, t in zip(entries[a][0], entries[b][0], strict=True))
        report[k] = assess(coef, entries[a][1] - entries[b][1], n)
        print(stage, k, [r["p"] for r in report[k]["unobserved"]["cuts"]], flush=True)
    return {
        "contrasts": report,
        "people": n,
        "scores": sha(score),
        "models": {k: [float(q) for q in v[0]] for k, v in entries.items()},
    }


def run(repo, study, dest, primary, validation, final):
    index, _, cut, known = verify(study, repo, dest, json.loads(primary.read_bytes()))
    result = {
        "primary": sha(primary),
        "code": sha(Path(__file__)),
        "pairs": PAIRS,
        "replicates": ev.DRAWS,
        "sympy": str(sp.__version__),
    }
    for stage, path in (("validation", validation), ("final", final)):
        if json.loads(path.read_bytes())["stage"] != stage:
            raise ValueError("wrong split")
        result[stage] = analyze(dest, primary, path, index, study, known, cut)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "primary", "validation", "final", "out"):
        p.add_argument(k, type=Path)
    a = vars(p.parse_args())
    os.umask(0o077)
    torch.set_num_threads(1)
    path = a.pop("out")
    save(path, run(**a))
