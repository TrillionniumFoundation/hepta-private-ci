"""Allocation incidence of fixed total fees with unchanged purchases and media."""

import argparse
import json
import math
import os
from fractions import Fraction as F
from pathlib import Path

import assessment as ev
import numpy as np
import outage
import torch
from blend_rule import SEEDS
from freeze_nine import canonical, digest, verify
from outcome import actual
from recursive_value import TAU, history
from screen import load
from select_rule import sha

import freeze_hedge as fh
from market_joint import BUY, STOP, UNIT, decode
from reversal import C, U

GROWTH = math.expm1(2 * C)
D = 9
DENOM = np.array([math.comb(4, j) * GROWTH**j for j in range(5)] + [0.0] * 4)
BERN = np.array(
    [
        [math.comb(i, j) / math.comb(8, j) if j <= i else 0 for j in range(D)]
        for i in range(D)
    ]
)


def paired(law, p):
    if len(p) != 4 or any(
        a.arm != "S" or k != UNIT or a.tree not in (BUY, STOP) for a, k in p.items()
    ):
        raise ValueError("wrong policy")
    take = np.asarray(
        [int(next(a.tree == BUY for a in p if a.root == b)) for b in range(4)]
    )
    if (take[:2] + take[2:] != 1).any():
        raise ValueError("not paired")
    n = len(law.actor) // 2
    if (
        len(law.actor) != 2 * n
        or not np.array_equal(law.b[:n] + 2, law.b[n:])
        or not np.array_equal(law.actor[:n], law.actor[n:])
        or not np.array_equal(law.z[:n], law.z[n:])
    ):
        raise ValueError("not repeated prompts")
    return take[law.b]


def data(law, grades, p):
    paired(law, p)
    g, h = (actual(grades, np.full(len(law.b), a)) for a in (0, 5))
    x, y = (a.sum(1) / 8 + a.min(1) / 2 for a in (g, h))
    a = np.exp(-4 * x)
    b = np.exp(-4 * (y - C))
    ids, idx, n = np.unique(law.actor, return_inverse=True, return_counts=True)
    cells = idx * 16 + law.b * 4 + law.z
    return np.array(
        [
            np.bincount(cells, weights=t / n[idx], minlength=len(ids) * 16)
            for t in (np.ones(len(a)), a, b)
        ]
    ).reshape(3, len(ids), 4, 4), np.asarray(
        [int(next(o.tree == BUY for o in p if o.root == b)) for b in range(4)]
    )


def conv(a, b):
    out = np.zeros((*a.shape[:-1], a.shape[-1] + b.shape[-1] - 1))
    for i in range(a.shape[-1]):
        out[..., i : i + b.shape[-1]] += a[..., i : i + 1] * b
    return out


def means(m, q):
    d = m[..., None]
    return np.divide(q, d, out=np.zeros_like(q), where=d > 0)


def polynomial(m, a, b, take):
    # r = 1+GROWTH*z. The cell numerator is r times its utility mass.
    a = a * (1 - take[:, None])
    b = b * take[:, None]
    q = np.stack((m - a - b, GROWTH * (m - 2 * a), -(GROWTH**2) * a), axis=-1) / 4
    r = np.array([1.0, GROWTH])
    inner = (np.pad(conv(q, r), [(0, 0)] * 3 + [(0, 1)]) - means(m, conv(q, q))).sum(2)
    outer = np.pad(conv(inner, conv(r, r)), [(0, 0)] * 2 + [(0, 2)]) - means(
        m.sum(2), conv(inner, inner)
    )
    return outer.sum(1)


def value(parts, w, tau):
    features, take = parts
    mat = np.einsum("da,kabz->kdbz", w, features, optimize=True)
    if tau:
        mat = (mat + tau * mat.mean(axis=3, keepdims=True)) / (1 + tau)
    return polynomial(*mat, take) - polynomial(*mat, np.full(4, 0.5))


def direct(law, grades, plan, w, s, tau):
    take = paired(law, plan)
    x, y = (actual(grades, np.full(len(law.b), a)) for a in (0, 5))
    u = U(x.sum(1) / 8 + x.min(1) / 2 - C * s / 2)
    v = U(y.sum(1) / 8 + y.min(1) / 2 - C * (1 - s / 2))
    ids, idx, n = np.unique(law.actor, return_inverse=True, return_counts=True)
    if w.shape != (len(ids),):
        raise ValueError("weights")
    weight = w[idx] / n[idx]
    out = 0.0
    for prob, sign in [(take, 1.0), (0.5, -1.0)]:
        term = (1 - prob) * u + prob * v
        for b in range(4):
            h = 0.0
            root = weight[law.b == b].sum()
            if not root:
                continue
            for z in range(4):
                wt = weight * (law.b == b) * ((law.z == z) + tau / 4) / (1 + tau)
                if wt.sum():
                    t = wt @ term
                    h += t - t * t / wt.sum()
            out += sign * (h - h * h / root)
    return out


def at(s):
    z = math.expm1(2 * C * s) / GROWTH
    return np.array([z**i for i in range(D)]) / math.exp(8 * C * s)


def cuts(coeff):
    q = [F(float(x)) for x in coeff]
    der = [(i + 1) * q[i + 1] + F(GROWTH) * (i - 4) * q[i] for i in range(8)] + [
        4 * F(GROWTH) * q[8]
    ]
    result = {}
    for k, p in (("ties", q), ("stationary", der)):
        solved = outage.isolate(p)
        result[k] = {
            "identical": solved["identical"],
            "signs": solved["signs"],
            "fractions": [
                math.log1p(GROWTH * x["p"]) / (2 * C) for x in solved["cuts"]
            ],
            "multiplicity": [x["multiplicity"] for x in solved["cuts"]],
        }
    return result


def summarize(curves, n):
    out = cuts(curves[0])
    out["numerator"] = curves[0].tolist()
    errors = (curves[n + 1 :] - curves[0]) @ BERN.T
    bound = np.abs(errors / (BERN @ DENOM)).max(axis=1)
    out["uniform_radius"] = float(np.quantile(bound, 0.95, method="higher"))
    for s in (0.0, 0.5, 1.0):
        v = curves @ at(s)
        out[str(s)] = {
            "J": float(v[0]),
            "paired": np.quantile(v[1 + n :], [0.025, 0.975]).tolist(),
        }
    return out


def run(repo, study, dest, primary, policies, reversal, validation, final):
    original = json.loads(primary.read_bytes())
    lock = json.loads(policies.read_bytes())
    rev = json.loads(reversal.read_bytes())
    if (
        lock["primary"] != sha(primary)
        or rev["policies"] != sha(policies)
        or lock["code"] != fh.code()
    ):
        raise ValueError("protocol")
    index, _, cut, _ = verify(study, repo, dest, original)
    result = {
        "source": sha(Path(__file__)),
        "protocol": sha(Path(__file__).with_name("POOL_PLAN_ZH.md")),
        "policies": sha(policies),
        "reversal": sha(reversal),
        "replicates": ev.DRAWS,
    }
    for stage, path in (("train", None), ("validation", validation), ("final", final)):
        raw, info = load(study, stage, index)
        if canonical(info) != canonical(original["integrity"][stage]):
            raise ValueError("data")
        law = history(raw, cut)
        del raw
        n = len(np.unique(law.actor))
        draws = ev.draws(n)
        tau = TAU if stage == "train" else 0.0
        result[stage] = {}
        for kind in fh.KINDS:
            series = []
            for seed in SEEDS:
                name = f"{kind}-{seed}"
                key = name + "-S"
                p = decode(lock["models"][name]["plans"]["SN"]["lottery"], "SN")
                panel = (
                    dest
                    / (("training" if path is None else stage) + "-grades")
                    / (key + ".npy")
                )
                g = np.load(panel, allow_pickle=False)
                expected = (
                    json.loads(path.read_bytes())["grade_digests"][key]
                    if path
                    else original["rules"][key]["grades"]
                )
                if digest(g) != expected:
                    raise ValueError("foreign grades")
                parts = data(law, g, p)
                curves = np.concatenate(
                    [value(parts, w, tau) for w in np.array_split(draws, 32)]
                )
                for s in (0.0, 0.2, 0.5, 0.79, 1.0):
                    for i in (0, 3, n + 5):
                        if (
                            abs(direct(law, g, p, draws[i], s, tau) - curves[i] @ at(s))
                            > 2e-14
                        ):
                            raise ArithmeticError("pool")
                series.append(curves)
            row = summarize(np.mean(series, axis=0), n)
            if abs(row["0.0"]["J"] - rev[stage][kind]["J"]["mean"]) > 2e-14:
                raise ArithmeticError("regression")
            result[stage][kind] = row
            print(
                stage,
                kind,
                row["ties"],
                [row[k]["J"] * 1e6 for k in ("0.0", "0.5", "1.0")],
                flush=True,
            )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in (
        "repo",
        "study",
        "dest",
        "primary",
        "policies",
        "reversal",
        "validation",
        "final",
        "out",
    ):
        parser.add_argument(k, type=Path)
    args = vars(parser.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    fh.compact(args.pop("out"), run(**args))
