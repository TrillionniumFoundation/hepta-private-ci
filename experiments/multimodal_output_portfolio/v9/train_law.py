"""Differentiate the optimized constrained value of a finite sensor model.

All true latent world probabilities are known here. Neither deployed traces
nor private weights are used. The trained generator can only trade one
head's accuracy for another's at a fixed total.
"""

import json
from itertools import permutations, product

import numpy as np

from law_control import BITS, COST, ETA, Model, allowed, law, losses, solve

CAP = .03
INITIAL = (88, 91, 86, 89)
PAIR = tuple(permutations(range(4), 2))


def evaluate(accuracy):
    return solve(Model(accuracy=accuracy), True, CAP, tol=2.e-11)


def mask(tree, r):
    m = 0
    while tree:
        j, left, right = tree
        m |= 1 << j
        tree = right if r >> j & 1 else left
    return m


def derivative(accuracy, result):
    """Envelope formula, holding the optimizing mixture and price fixed."""
    a = np.asarray(accuracy)
    mismatched = (BITS[:, None] != BITS[None, :])
    channel = np.where(mismatched, 1 - a, a).prod(axis=-1)
    score = np.where(mismatched, -1. / (1 - a), 1. / a)
    # Ordered dimensions are preference, target, potential observation, head.
    mass = law()[:, :, None] * channel[None]
    loss = losses()
    p = np.zeros(16)
    dm = np.zeros(4)
    dp = np.zeros((16, 4))
    for item in result["mixture"]:
        w = item["weight"]
        for r in range(16):
            m = mask(item["policy"], r)
            y = r & m
            v = w * mass[:, :, r]
            p[y] += v.sum()
            likelihood = v[:, :, None] * score[None, :, r] * BITS[m]
            dp[y] += likelihood.sum(axis=(0, 1))
            moment = np.exp(ETA * (loss[y] + .025 * (BITS[m] @ COST)))
            dm += (moment[:, :, None] * likelihood).sum(axis=(0, 1))
    dh = 2 * (p - law().sum(axis=0)) @ dp
    return dm + result["price"] * dh, dm


def check(a, result, delta=1.e-5):
    grad, naive = derivative(a, result)
    # Re-optimize the deterministic trees and their weights at both points.
    fd, error = [], []
    for e in np.eye(4):
        left = evaluate(a - delta * e)
        right = evaluate(a + delta * e)
        fd.append((right["moment"] - left["moment"]) / (2 * delta))
        error.append(max(right["moment"] - right["lower"],
                         left["moment"] - left["lower"]) / (2 * delta))
    return dict(analytic=grad.tolist(), finite_difference=fd,
                price_omitted=naive.tolist(), delta=delta,
                max_abs_error=float(np.max(np.abs(grad - fd))),
                max_solver_error=float(max(error)),
                max_error_if_price_omitted=float(np.max(np.abs(naive - fd))))


def global_grid(incumbent):
    """Sweep all fixed generators with a common set of supporting planes."""
    grid = np.array([a for a in product(range(80, 97), repeat=4) if sum(a) == 354])
    a = grid / 100
    prior, loss = law(), losses()
    target = prior.sum(axis=0)
    terminal, children = {}, {}
    for m in range(15, -1, -1):
        if BITS[m] @ COST > 4:
            continue
        for y in range(16):
            if y & ~m:
                continue
            chan = np.where(BITS[y] == BITS, a[:, None, :], 1 - a[:, None, :])
            likelihood = np.where(BITS[m], chan, 1.).prod(axis=-1)
            mass = prior[None, :, :] * likelihood[:, None, :]
            exp_loss = np.exp(ETA * (loss[y] + .025 * (BITS[m] @ COST)))
            terminal[m, y] = ((mass * exp_loss).sum(axis=(1, 2)), mass.sum(axis=(1, 2)))
            children[m, y] = [(m | (1 << j), y | (1 << j)) for j in allowed(m, 5)]
    cuts = []
    lower = np.zeros(len(grid))
    proposal = incumbent
    for _ in range(128):
        result, key = proposal["solution"], proposal["accuracy_pct"]
        if not result["feasible"]:
            raise ArithmeticError("grid cut at infeasible generator needs a separation price")
        if result["moment"] < incumbent["solution"]["moment"]:
            incumbent = proposal
        idx = int(np.flatnonzero((grid == key).all(axis=1))[0])
        # Recover the actual joint law of this mixture from prefix masses.
        p = np.zeros(16)

        def visit(tree, m, y, w):
            if not tree:
                p[y] += terminal[m, y][1][idx] * w
                return
            j, zero, one = tree
            visit(zero, m | 1 << j, y, w)
            visit(one, m | 1 << j, y | 1 << j, w)
        for part in result["mixture"]:
            visit(part["policy"], 0, 0, part["weight"])
        d = p - target
        price = result["price"]
        values = {}
        for (m, y), (moment, prob) in terminal.items():
            value = moment + prob * 2 * price * d[y]
            values[m, y] = value
            for k, r in children[m, y]:
                np.minimum(value, values[k, y] + values[k, r], out=value)
        bound = values[0, 0] - price * (d @ d + CAP + 2 * d @ target)
        lower = np.maximum(lower, bound)
        upper = incumbent["solution"]["moment"]
        cuts.append(dict(accuracy_pct=key, price=price, direction=d.tolist(),
                         unresolved=int(np.sum(lower < upper - 1.e-9))))
        if lower.min() >= upper - 1.e-9:
            return dict(generators=len(grid), cuts=cuts, lower=float(lower.min()),
                        best=incumbent)
        i = int(np.argmin(lower))
        proposal = dict(accuracy_pct=grid[i].tolist(), solution=evaluate(a[i]))
    raise ArithmeticError("grid gap unresolved")


def train():
    key = INITIAL
    a = np.array(key) / 100
    result = evaluate(a)
    checks = check(a, result)
    accepted = []
    for _ in range(128):
        accepted.append(dict(accuracy_pct=key, solution=result))
        grad, _ = derivative(a, result)
        for i, j in sorted(PAIR, key=lambda pair: grad[pair[0]] - grad[pair[1]]):
            if key[i] >= 96 or key[j] <= 80:
                continue
            neighbor = list(key)
            neighbor[i] += 1
            neighbor[j] -= 1
            proposed = np.array(neighbor) / 100
            trial = evaluate(proposed)
            if trial["feasible"] and trial["moment"] < result["lower"] - 1.e-9:
                a, key, result = proposed, tuple(neighbor), trial
                break
        else:
            return dict(synthetic=True, cap=CAP, initial_gradient=checks,
                        steps=accepted, final_gradient=check(a, result),
                        grid=global_grid(accepted[-1]))
    raise ArithmeticError("iteration limit")


if __name__ == "__main__":
    print(json.dumps(train(), indent=2, allow_nan=False))
