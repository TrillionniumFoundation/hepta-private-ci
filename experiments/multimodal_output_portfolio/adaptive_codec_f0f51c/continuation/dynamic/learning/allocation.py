"""Exact price-taking allocation at one budget; analytic derivative w.r.t. exponentiated loss."""

import itertools
import math
from dataclasses import dataclass
from fractions import Fraction as R

import curve
import freeze
import numpy as np
import pricing_check
import reservation as pr
from blend_rule import sample_weights

LIMIT = 73
RATES = tuple(math.exp(4 * k / 1024) for k in range(9))
TAU = 1 / 8
MODES = "ELZ"
SHAPE = (3, len(pr.MENU))


def mode_index(k):
    return MODES.index("Z" if k == "B" else k)


@dataclass(frozen=True)
class Cells:
    root: np.ndarray
    mix: np.ndarray
    mass: np.ndarray

    @classmethod
    def from_law(cls, law):
        w = sample_weights(law.actor)
        mix = (np.eye(4)[law.z] + TAU / 4) * w[:, None] / (1 + TAU)
        mass = np.zeros((4, 4))
        np.add.at(mass, law.b, mix)
        if np.any(mass <= 0) or not np.allclose(mix.sum(1), w, rtol=0, atol=1e-15):
            raise ValueError("wrong smoothing")
        return cls(law.b.copy(), mix, mass)

    def tables(self, moment):
        if moment.shape != (len(self.root), *SHAPE) or not np.all(
            (moment >= math.exp(-4) - 1e-12) & (moment <= 1)
        ):
            raise ValueError("exponential moment")
        result = []
        for b in pr.STATES:
            i = self.root == b
            row = (self.mix[i].T @ moment[i].reshape(i.sum(), -1)) / self.mass[
                b, :, None
            ]
            matrix = row.reshape(4, *SHAPE)
            result.append(
                pr.Market(
                    {k: matrix[:, mode_index(k)] for k in pr.MODES}, self.mass[b], RATES
                )
            )
        return result


def linear(m):
    leaves = pr.price_tree(m, "joint", m.weights, [w * m.fee for w in m.weights])
    best = None
    for c, (v, p) in sorted(leaves.items()):
        if c > LIMIT:
            break
        rows = [(R(v), ((p, R(1)),), R(0))]
        for d, (t, a) in leaves.items():
            if d > LIMIT and c < LIMIT:
                r = R(LIMIT - c, d - c)
                rows.append((v + r * (t - v), ((p, 1 - r), (a, r)), R(t - v, d - c)))
        candidate = max(rows, key=lambda x: x[0])
        if best is None or candidate[0] > best[0]:
            best = candidate
    value, choice, mu = best
    scale = m.mass * m.den * pr.DEN
    mu = max(mu, R(0)) / scale
    if value / scale != pricing_check.price(m, "joint", (R(0),) * 4, mu) + mu * LIMIT:
        raise ArithmeticError("linear dual mismatch")
    return choice, value / scale, mu, None


def active(f):
    pool = tuple(f.by_plan.values())
    for size in range(1, min(len(pool), 6) + 1):
        for subset in itertools.combinations(pool, size):
            for tight in (True, False):
                if tight and not min(a.cost for a in subset) < LIMIT < max(
                    a.cost for a in subset
                ):
                    continue
                s = f.basis(subset, tight)
                if s is not None and s.lo <= LIMIT <= s.hi:
                    return s
    raise ArithmeticError("budget uncovered")


def optimum(m):
    f = curve.Frontier(m, "joint")
    f.add(curve.ROOT)
    for _ in range(64):
        s = active(f)
        gap, plan = f.violation(s, R(LIMIT))
        if not gap:
            x, q, h, mu, nu = f.state(s, R(LIMIT))
            if pricing_check.price(m, "joint", q, mu) != nu:
                raise ArithmeticError("full-menu certificate")
            choice = tuple((a.plan, t) for a, t in zip(s.active, x, strict=True) if t)
            return choice, h, mu, freeze.deploy(f, s, R(LIMIT))
        if plan in f.by_plan:
            raise ArithmeticError("repeated improving column")
        f.add(plan)
    raise ArithmeticError("budget solve iteration limit")


def fixed(m, choice):
    weights = [R(w, m.mass) for w in m.weights]
    feature = [(t, *m.features(p, 1)) for p, t in choice]
    cost = sum(t * pr.valid("joint", p) for p, t in choice)
    if cost > LIMIT or sum(t for _, t in choice) != 1 or min(t for _, t in choice) < 0:
        raise ArithmeticError("fixed lottery")
    h = R(0)
    for z, w in enumerate(weights):
        q = sum(t * v[z] for t, v, _ in feature) / (m.den * pr.DEN)
        fee = sum(t * b[z] for t, _, b in feature) / (pr.BIT * pr.DEN)
        h += w * (q * (1 - q) - fee)
    return choice, h, R(0), None


def coefficients(choice):
    """Expected paid multiplier for each possible hidden cell, mode and delivered item."""
    w = np.zeros((4, *SHAPE))
    bill = np.zeros(4)
    exposure = np.zeros_like(w)
    for plan, mass in choice:
        i = mode_index(plan[0])
        for z in pr.STATES:
            for leaf in pr.trace(plan, z):
                u = float(mass * leaf.prob / pr.DEN)
                k = pr.MENU[leaf.j].cost + 2 * leaf.failed
                w[z, i, leaf.j] += u * RATES[k]
                bill[z] += u * leaf.bits / pr.BIT
                exposure[z, i, leaf.j] += u
    if np.max(abs(exposure.sum((1, 2)) - 1)) > 2e-15:
        raise ArithmeticError("probability")
    return w, bill, exposure


def adjoint(cells, moment, rule="P", chosen=None, markets=None):
    if rule not in ("P", "D", "O", "X"):
        raise ValueError("rule")
    if markets is None:
        markets = cells.tables(moment)
    if len(markets) != 4:
        raise ValueError("market count")
    chi = float(rule != "D")
    jac = np.zeros_like(moment)
    total = 0.0
    roots = []
    records = []
    for b, m in enumerate(markets):
        if rule == "P":
            result = optimum(m)
        elif rule == "D":
            result = linear(m)
        elif rule == "O":
            result = fixed(m, ((curve.ROOT, R(1)),))
        else:
            result = fixed(m, chosen[b])
        choice, h, mu, installed = result
        weights, bill, prob = coefficients(choice)
        rows = cells.root == b
        mass = cells.mass[b]
        mix = cells.mix[rows]
        local = moment[rows].reshape(rows.sum(), -1)
        avg = (mix.T @ local) / mass[:, None]
        q = (1 - (weights.reshape(4, -1) * avg).sum(1)) / 4
        computed = (mass / mass.sum()) @ (q - chi * q * q - bill)
        if abs(computed - float(h)) > 3e-14:
            raise ArithmeticError(("pricing and survival", b, computed, h))
        total += mass.sum() * float(h - chi * h * h)
        factor = (1 - 2 * chi * float(h)) * (1 - 2 * chi * q)
        jac[rows] = (-0.25 * (mix * factor) @ weights.reshape(4, -1)).reshape(
            -1, *SHAPE
        )
        roots.append(choice)
        records.append(
            {
                "policy": [[p, str(t)] for p, t in choice],
                "value": float(h),
                "price": float(mu),
                "reserved": float(sum(t * pr.valid("joint", p) for p, t in choice)),
                "success": float((mass / mass.sum()) @ prob[:, :, 1:].sum((1, 2))),
                "installed": installed,
            }
        )
    if np.any(jac > 0) or (jac.sum((1, 2)) >= 0).any() or not np.isfinite(jac).all():
        raise ArithmeticError("negative moment sensitivities")
    return total, jac, roots, records
