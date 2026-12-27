"""Conditional output-law control on a finite four-head process.

This deterministic NumPy experiment uses a synthetic, known law. It does not
read or change model weights. Cost and terminal observations are included on
all branches. Run with python3 law_control.py to print the complete results.
"""

import json
import math

import numpy as np

BITS = (np.arange(16)[:, None] >> np.arange(4)) & 1
COST = (1, 2, 1, 2)
RESERVE = 1
ETA = 40 * math.log1p(.03)
# Bit positions, least significant first, mean text, audio, image and video.
FREQUENCIES = np.array([[.82, .16, .76, .18], [.20, .84, .22, .73]])
ACCURACY = np.array([.88, .91, .86, .89])
WEIGHT = np.array([[1.2, .8, 1.2, .8], [.8, 1.2, .8, 1.2]])


def law():
    """Joint mass of the hidden preference and four target bits."""
    prob = np.where(BITS[None, :, :], FREQUENCIES[:, None, :],
                    1 - FREQUENCIES[:, None, :])
    return np.array([.55, .45])[:, None] * prob.prod(axis=-1)


def losses():
    """Shape [delivered word, preference, target word]."""
    wrong = (BITS[:, None, :] != BITS[None, :, :]).astype(float)
    any_error = wrong.max(axis=-1)
    discord = (wrong[..., 0] != wrong[..., 2]).astype(float)
    discord += wrong[..., 1] != wrong[..., 3]
    return (.45 * any_error + .15 * discord)[:, None, :] + (
        np.einsum("oyk,zk->ozy", wrong, WEIGHT) / 4
    )


def cost(mask):
    return int(BITS[mask] @ COST)


def allowed(mask, budget):
    return [j for j in range(4)
            if not (mask >> j & 1) and cost(mask) + COST[j] + RESERVE <= budget]


# A deterministic strategy is STOP, or (head, branch if 0, branch if 1).
STOP = ()


class Model:
    def __init__(self, budget=5, fee=.025, accuracy=ACCURACY):
        self.budget, self.fee = budget, fee
        if not isinstance(budget, int) or budget < RESERVE or not (
            np.isfinite(fee) and 0 <= fee <= 10
        ):
            raise ValueError("invalid budget or price")
        self.accuracy = np.array(accuracy, dtype=float)
        if self.accuracy.shape != (4,) or not (
            (0 <= self.accuracy) & (self.accuracy <= 1)
        ).all():
            raise ValueError("invalid observation channel")
        mass, loss = law(), losses()
        self.target = mass.sum(axis=0)
        self.stop = {}
        self.children = {}
        for m in range(15, -1, -1):  # children precede parents
            if cost(m) + RESERVE > budget:
                continue
            for y in range(16):
                if y & ~m:
                    continue
                cond = np.where(BITS[y] == BITS, self.accuracy, 1 - self.accuracy)
                joint = mass * np.where(BITS[m], cond, 1).prod(axis=-1)
                prob = joint.sum()
                # Unnormalized prefix contributions avoid division by zero.
                v = np.zeros(20)
                v[0] = (joint * np.exp(ETA * (loss[y] + fee * cost(m)))).sum()
                v[1 + y] = prob
                v[17] = prob * cost(m)
                v[18] = joint[:, np.arange(16) != y].sum()
                v[19] = prob * (cost(m) + RESERVE < budget)
                self.stop[m, y] = v
                self.children[m, y] = [(j, (m | 1 << j, y), (m | 1 << j, y | 1 << j))
                                       for j in allowed(m, budget)]
        self.fixed = {}
        for m in range(16):
            if cost(m) + RESERVE <= budget:
                self.fixed[m] = sum(v for (u, _), v in self.stop.items() if u == m)

    def oracle(self, grad, feedback):
        if not feedback:
            k = min(self.fixed, key=lambda m: self.fixed[m] @ grad)
            return k, self.fixed[k]
        values = {}
        for state, v in self.stop.items():
            best = v @ grad
            policy, result = STOP, v
            for head, zero, one in self.children[state]:
                lval, lp, lv = values[zero]
                rval, rp, rv = values[one]
                if lval + rval < best:
                    best, policy, result = lval + rval, (head, lp, rp), lv + rv
            values[state] = best, policy, result
        return values[0, 0][1:]

    def squared_mmd(self, v):
        d = v[1:17] - self.target
        return float(d @ d)


def gradient(model, v, penalty, moment=1.):
    g = np.zeros_like(v)
    g[0] = moment
    g[1:17] = 2 * penalty * (v[1:17] - model.target)
    return g


def fit(model, feedback, penalty, moment=1., tol=1e-11):
    """Fully corrective conditional gradient on a simplex of complete policies."""
    p, first = model.oracle(np.eye(20)[0], feedback)
    policies, rows, w = [p], first[None, :], np.ones(1)
    for calls in range(1, 1025):
        v = w @ rows
        g = gradient(model, v, penalty, moment)
        new, row = model.oracle(g, feedback)
        gap = max(0., (v - row) @ g)
        if gap <= tol:
            return v, gap, dict(zip(policies, w, strict=True)), calls
        if new in policies:
            raise ArithmeticError("corrective solve stalled")
        rows = np.vstack((rows, row))
        policies.append(new)
        w = np.append(w, 0.)
        # Solve on the affine hull and move to its minimizer or the first face.
        for _ in range(len(w) + 1):
            x = rows[:, 1:17] - model.target
            direction = x[1:] - x[0]
            rhs = -(direction @ x[0]) - moment * (rows[1:, 0] - rows[0, 0]) / (2 * penalty)
            y = np.linalg.lstsq(direction @ direction.T, rhs, rcond=1e-13)[0]
            target = np.r_[1 - y.sum(), y]
            # On an affine dependency the moment may vary at fixed output law.
            residual = rhs - (direction @ direction.T) @ y
            if np.linalg.norm(residual) > 1e-11:
                delta = np.r_[-residual.sum(), residual]
                step = np.min(-w[delta < 0] / delta[delta < 0])
                w += step * delta
            elif np.min(target) >= -1e-13:
                w = np.maximum(target, 0)
                w /= w.sum()
                break
            else:
                neg = target < 0
                step = np.min(w[neg] / (w[neg] - target[neg]))
                w += step * (target - w)
            keep = w > 1e-13
            policies = [p for k, p in zip(keep, policies, strict=True) if k]
            rows, w = rows[keep], w[keep]
            w /= w.sum()
    raise ArithmeticError("conditional gradient limit")


def solve(model, feedback, cap=None, tol=2e-10):
    """Minimize exponential moment subject to a squared MMD ceiling.

    A nonnegative price turns the problem into an unconstrained convex
    quadratic over the reachable laws. Price search only proposes points.
    The reported bounds use feasible mixtures and a tangent, even if the
    inner oracle is approximate. Inconclusive boundary cases fail explicitly.
    """
    if cap is not None and (not np.isfinite(cap) or cap < 0):
        raise ValueError("invalid cap")
    calls = 0

    def candidate(penalty, moment=1.):
        nonlocal calls
        v, gap, w, n = fit(model, feedback, penalty, moment)
        calls += n
        h = model.squared_mmd(v)
        lower = moment * v[0] + penalty * (h - (cap or 0) * moment) - gap
        return v, h, lower, w

    v, h, lower, w = candidate(0.)
    lo, hi = 0., 0.
    if cap is not None and h > cap:
        best, hmin, bound, mix = candidate(1., 0.)
        if bound > cap + tol:
            return dict(feasible=False, mmd2_lower=float(bound), mmd2_upper=hmin,
                        mixture=encode(mix), oracle_calls=calls)
        if hmin >= cap:
            raise ArithmeticError("feasibility unresolved")
        hi = 1.
        for _ in range(60):
            v, h, _, w = candidate(hi)
            if h < cap:
                break
            lo, hi = hi, 2 * hi
        else:
            raise ArithmeticError("failed to bracket price")
        for _ in range(100):
            mid = .5 * (lo + hi)
            x, hx, _, wx = candidate(mid)
            if hx < cap - 5e-14:
                hi, v, h, w = mid, x, hx, wx
            else:
                lo = mid
            grad = gradient(model, v, hi)
            _, row = model.oracle(grad, feedback)
            calls += 1
            lower = v[0] + hi * (h - cap) - max(0, grad @ (v - row))
            if v[0] - lower <= tol:
                break
        else:
            raise ArithmeticError("moment gap unresolved")
    return dict(feasible=True, price=hi, mmd2=h, moment=float(v[0]),
                lower=float(lower), loss_ce=math.log(v[0]) / ETA,
                expected_work=float(v[17]), joint_error=float(v[18]),
                slack_probability=float(v[19]), mixture=encode(w),
                oracle_calls=calls)


def encode(mixture):
    return [{"policy": p, "weight": float(w)} for p, w in mixture.items() if w > 0]


def run():
    model = Model()
    cases = {}
    for mode in ("fixed", "adaptive"):
        for cap in (None, .046, .03, .01):
            cases[f"{mode}/{cap}"] = solve(model, mode == "adaptive", cap)
    # At uninformative accuracy, STOP dominates every pure nonempty schedule
    # on the unconstrained loss. A calibration constraint changes the problem.
    for test, name in [(Model(accuracy=[.5] * 4), "no_signal"),
                       (Model(fee=.125), "expensive")]:
        for mode in ("fixed", "adaptive"):
            cases[f"{mode}/{name}"] = solve(test, mode == "adaptive")
    return dict(synthetic=True, budget=model.budget, reserve=RESERVE,
                unit_price=model.fee, head_costs=COST, eta=ETA, results=cases)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
