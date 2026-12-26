"""Exact price of relaxing a uniform no-regression requirement on normal operation."""

import argparse
import json
import os
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

import numpy as np
import torch
from exact import common, scale
from policy_tree import MENU, PRICE, bellman, enumerate_value, lookup
from select_rule import sha

import freeze_hedge as fh
from certified import Auditor, evaluate
from market_joint import ARMS, CAP, UNIT, Asset, decode

ZERO = F(0)


@dataclass(frozen=True)
class Direction:
    asset: Asset
    gain: F
    cost: F
    loss: F


class Differential:
    def __init__(self, aud, plan):
        self.aud = aud
        self.old = {a.root: a for a in plan}
        if len(plan) != 4 or any(k != UNIT or a.arm != "S" for a, k in plan.items()):
            raise ValueError("requires pure S at each root")
        poly, credit = aud.curve(plan)
        self.ref = tuple(v - r for v, r in zip(poly, aud.base, strict=True))
        if credit != F(CAP) or sum(self.ref) != 0 or max(self.ref[1:]) >= 0:
            raise ArithmeticError("not a strictly decreasing reference margin")
        self.loss = {}
        self.prices = {}
        for b, a in self.old.items():
            m = aud.mass[b]
            j, n = lookup(a.tree)
            normal = [row[k] for row, k in zip(aud.u["S"][b], j, strict=True)]
            early = [row[0] for row in aud.u["S"][b]]
            h = (
                sum(
                    w * (t - t * t - F(PRICE) * int(k))
                    for w, t, k in zip(m, normal, n, strict=True)
                )
                / aud.p[b]
            )
            h0 = sum(w * (t - t * t) for w, t in zip(m, early, strict=True)) / aud.p[b]
            self.prices[b] = (
                [w * (1 - 2 * h) * (1 - 2 * t) for w, t in zip(m, normal, strict=True)],
                [w * (1 - 2 * h) * F(PRICE) for w in m],
            )
            for arm in ARMS:
                loss = sum(
                    w * (1 - 2 * h0) * (1 - 2 * r) * (r - row[0])
                    for w, r, row in zip(m, early, aud.u[arm][b], strict=True)
                )
                if (arm == "S" and loss != 0) or (arm != "S" and loss <= 0):
                    raise ArithmeticError("supervision not unique at outage")
                self.loss[b, arm] = loss
        self.zero = {b: self.grade(a) for b, a in self.old.items()}

    def grade(self, a):
        i, n = lookup(a.tree)
        b = a.root
        p, bill = self.prices[b]
        u = self.aud.u[a.arm][b]
        return (
            sum(p[z] * u[z][i[z]] - bill[z] * int(n[z]) for z in range(4)),
            sum(m * MENU[j].cost for m, j in zip(self.aud.mass[b], i, strict=True)),
        )

    def priced(self, b, arm, mu):
        alpha, bill = self.prices[b]
        table = [
            [
                alpha[z] * v - mu * self.aud.mass[b][z] * MENU[j].cost
                for j, v in enumerate(row)
            ]
            for z, row in enumerate(self.aud.u[arm][b])
        ]
        d = common([v for row in table for v in row] + bill)
        tab = np.array([[scale(x, d) for x in row] for row in table], dtype=object)
        bit = np.array([scale(x, d) for x in bill], dtype=object)
        score, tree = bellman(tab, bit, "flex")
        a = Asset(b, arm, tree)
        value, cost = self.grade(a)
        if F(score, d) != value - mu * cost or score != enumerate_value(
            tab, bit, "flex"
        ):
            raise ArithmeticError("exact pricing")
        v, c = self.zero[b]
        return Direction(a, value - v, cost - c, self.loss[b, arm])


def vertex(rows):
    # Planar dual. The two axes are also boundary lines.
    planes = [(F(1), ZERO, ZERO), (ZERO, F(1), ZERO)] + [
        (x.cost, x.loss, x.gain) for x in rows
    ]
    candidates = []
    for (a, b, c), (u, v, w) in combinations(planes, 2):
        det = a * v - b * u
        if det:
            mu = (c * v - b * w) / det
            rho = (a * w - c * u) / det
            if (
                mu >= 0
                and rho >= 0
                and all(mu * x.cost + rho * x.loss >= x.gain for x in rows)
            ):
                candidates.append((rho, mu))
    if not candidates:
        raise ArithmeticError("no tangent bound")
    return min(candidates)


def separate(d):
    rows = []
    for it in range(100):
        rho, mu = vertex(rows)
        active = []
        for b in range(4):
            for arm in ARMS:
                alt = d.priced(b, arm, mu)
                if alt.gain > rho * alt.loss + mu * alt.cost:
                    if alt in rows:
                        raise ArithmeticError("repeated cut")
                    rows.append(alt)
                elif alt.gain == rho * alt.loss + mu * alt.cost:
                    active.append(alt)
        if (rho, mu) == vertex(rows):
            active.extend(r for r in rows if r.gain == rho * r.loss + mu * r.cost)
            return rho, mu, it + 1, active
    raise ArithmeticError("no supporting prices")


def witness(rho, mu, active):
    for x in active:
        if x.loss > 0 and (x.cost == 0 or (not mu and x.cost < 0)):
            return [(x, F(1))]
    for a, b in combinations(active, 2):
        if a.cost * b.cost < 0 and a.loss + b.loss > 0:
            z = abs(a.cost) + abs(b.cost)
            return [(a, abs(b.cost) / z), (b, abs(a.cost) / z)]
    if rho == 0:
        return []
    raise ArithmeticError("no marginal witness")


def certificate(aud, plan):
    d = Differential(aud, plan)
    rho, mu, iterations, active = separate(d)
    changes = witness(rho, mu, active)
    result = {
        "gain": float(d.ref[0]),
        "mu": float(mu),
        "rho": float(rho),
        "price_exact": list(map(str, (rho, mu))),
        "loss_by_root": {
            arm: [float(d.loss[b, arm]) for b in range(4)] for arm in ARMS
        },
        "iterations": iterations,
        "reference_gap": list(map(float, d.ref)),
        "witness": [
            [x.asset.root, x.asset.arm, x.asset.tree.record(), str(w)]
            for x, w in changes
        ],
    }
    if not changes:
        return result
    gain, loss, cost = [
        sum(getattr(x, k) * w for x, w in changes) for k in ("gain", "loss", "cost")
    ]
    if loss <= 0 or cost > 0 or mu * cost != 0 or gain != rho * loss:
        raise ArithmeticError("invalid primal direction")
    path = []
    for step in (0, 1, 2, 4, 8, 16, 24):
        delta = F(1, 1 << step)
        trial = plan.copy()
        for x, w in changes:
            trial[d.old[x.asset.root]] -= w * UNIT * delta
            trial[x.asset] = trial.get(x.asset, 0) + w * UNIT * delta
        if min(trial.values()) < 0:
            raise ArithmeticError("negative share")
        poly, spent = aud.curve(trial)
        c = [t - v for t, v in zip(poly, aud.base, strict=True)]
        eps = -evaluate(c, F(1))
        increment = c[0] - d.ref[0]
        if (
            eps < delta * loss
            or increment > delta * gain
            or spent > F(CAP)
            or increment > rho * eps
        ):
            raise ArithmeticError("concavity")
        path.append(
            {
                "step": float(delta),
                "strict_decrease": max(c[1:]) < 0,
                "endpoint_loss": float(eps),
                "ordinary_increment": float(increment),
                "ratio": float(increment / eps),
            }
        )
    if not path[-1]["strict_decrease"] or abs(path[-1]["ratio"] - float(rho)) > 1e-5:
        raise ArithmeticError("small-step check")
    result["path"] = path
    return result


def run(repo, study, dest, primary, folder, new, policies):
    lock = json.loads(policies.read_bytes())
    law, checks, _ = fh.bind(study, repo, dest, primary, folder, new)
    fh.verify(dest, folder, checks, law, lock, primary, new)
    result = {"lock": sha(policies), "code": sha(Path(__file__)), "models": {}}
    for model, item in lock["models"].items():
        book, _ = fh.assemble(dest, folder, checks, law, model)
        plans = item["plans"]
        sn = decode(plans["SN"]["lottery"], "SN")
        row = certificate(Auditor(book), sn)
        result["models"][model] = row
        print(model, row["gain"], row["rho"], row["mu"], row["iterations"], flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "primary", "folder", "new", "policies", "out"):
        parser.add_argument(k, type=Path)
    args = vars(parser.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    fh.compact(args.pop("out"), run(**args))
