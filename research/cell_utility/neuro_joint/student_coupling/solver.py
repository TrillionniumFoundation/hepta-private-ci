"""Private mixtures of permission-gated trees with arbitrary response dependence."""
from fractions import Fraction as F
from functools import cache
from itertools import product

import numpy as np
from scipy.optimize import linprog

from ..student_leaf import solver as s

check = s.c.check
TOL = 1e-9
PRECISION = 1_000_000
MASS = 1_000_000_000
GOALS = range(4)


def lp(c, **kw):
    res = linprog(c, method="highs", options={
        "dual_feasibility_tolerance": TOL,
        "primal_feasibility_tolerance": TOL,
    }, **kw)
    if not res.success:
        raise ArithmeticError(res.message)
    return res


@cache
def scenarios(d):
    check(d in (1, 2, 3))
    return tuple(product(range(3), repeat=d))


@cache
def marginals(d):
    z = scenarios(d)
    A = ((1,) * len(z),) + tuple(tuple(int(seq[j] == letter) for seq in z)
                                   for j in range(d) for letter in (1, 2))
    b = (F(1),) + s.FIRST[1:] * d
    return A, b


@cache
def rows(d):
    return tuple((tuple(i for i, seq in enumerate(scenarios(d)) if seq[j] == letter), marginal)
                 for j in range(d) for letter, marginal in enumerate(s.FIRST))


def cover(d, y):
    """Smallest total mass whose prescribed marginals dominate a nonnegative measure."""
    check(len(y) == len(scenarios(d)) and min(y) >= 0)
    return max(sum(y[i] for i in indices) / marginal for indices, marginal in rows(d))


def dot(a, b):
    return sum((x * y for x, y in zip(a, b, strict=True) if x and y), F(0))


def verify_risk(d, w, q, prices):
    A, b = marginals(d)
    check(len(q) == len(w) == len(A[0]) and min(q) >= 0)
    check(len(prices) == len(b) and all(dot(a, q) == t for a, t in zip(A, b, strict=True)))
    check(all(dot(col, prices) >= cost for col, cost in zip(zip(*A), w, strict=True)))
    # Exact witness and majorant agree to the required resolution.
    lo, hi = dot(q, w), dot(b, prices)
    check(0 <= lo <= hi <= 1 and hi - lo <= F(1, 10**8))
    return lo, hi


@cache
def worst(d, w):
    """Recover an exact primal witness and a conservative dual bound on exposure."""
    A, b = marginals(d)
    sol = lp(-np.asarray(w, dtype=float), A_eq=A, b_eq=[float(t) for t in b])
    # Marginal polytope vertices use subdeterminants of a 7-row 0/1 matrix.
    q = tuple(F(float(n)).limit_denominator(10_000) for n in sol.x)
    raw = tuple(F(round(-float(v) * 10**12), 10**12) for v in sol.eqlin.marginals)
    correction = max(cost - dot(col, raw) for cost, col in zip(w, zip(*A), strict=True))
    prices = (raw[0] + correction, *raw[1:])
    if dot(prices, b) > 1:
        prices = (F(1),) + (F(0),) * (len(b) - 1)
    lo, hi = verify_risk(d, w, q, prices)
    return lo, hi, q, prices


def terminal(tree, g, seq):
    for symbol in seq:
        if not tree.mask:
            break
        if symbol == 2:
            return s.REFUSE
        truth = int(bool(tree.mask & (1 << g)))
        tree = tree.children[truth ^ symbol]
    check(not tree.mask)
    return tree.action


@cache
def risks(tree, labels, d):
    def event(g, seq):
        action = terminal(tree, g, seq)
        return int(action in s.c.env.WRITES and labels[g] != action)
    return tuple(tuple(event(g, seq) for seq in scenarios(d)) for g in GOALS)


@cache
def utility(tree, labels, prior):
    return sum(n * s.audit(tree, i, y, "independent")["net"]
               for i, (y, n) in enumerate(zip(labels, prior, strict=True))) / sum(prior)


def mixture_risk(mix, labels, d, g):
    return tuple(sum((w for t, w in mix.items() if risks(t, labels, d)[g][z]), F(0))
                 for z in range(3**d))


class Price:
    """Integer DP for net reward minus a per-intent, per-sequence mistake price."""

    def __init__(self, labels, prior, d):
        check(len(prior) == len(labels) == 4 and min(prior) >= 1 and sum(prior) == 6)
        self.labels, self.prior, self.d = labels, prior, d
        self.actions = (s.REFUSE, *sorted(set(labels)))
        self.scale = 10 * sum(prior) * 20**d * PRECISION
        self.width = 4 * len(scenarios(d))
        self.write = np.array([[int(a in s.c.env.WRITES and a != y)
                                for a in self.actions] for y in labels], dtype=np.int64)
        rewards = np.array([[s.reward(a, y) for a in self.actions] for y in labels], dtype=np.int64)
        self.levels = []
        # Histories at depth j are ordered by parent, question index and answer.
        prefix = np.zeros((1, 4), dtype=np.int64)
        units = np.array([prior], dtype=np.int64)
        errors = np.array([[s.wrong(m, a, g) for g in GOALS]
                           for m in s.c.MASKS for a in (0, 1)], dtype=np.int64)
        for j in range(d + 1):
            weight = units * 20**(d - j)
            stop = (weight @ rewards) * PRECISION
            cost = weight.sum(1) * (11 * PRECISION // 10)
            self.levels.append((prefix, stop, cost))
            if j < d:
                prefix = (3 * prefix[:, None, :] + errors).reshape(-1, 4)
                units = (units[:, None, :] * (17 - 16 * errors)).reshape(-1, 4)

    def maximize(self, prices, no_write=False):
        check(len(prices) == self.width and min(prices) >= 0
              and all(type(v) is int for v in prices) and sum(prices) < 2**58)
        amounts = np.array(prices, dtype=np.int64)
        decisions = [None] * (self.d + 1)
        best = None
        for j in range(self.d, -1, -1):
            prefix, stop, cost = self.levels[j]
            mass = amounts.reshape(4, 3**j, -1).sum(axis=2)
            choices = stop - mass[np.arange(4), prefix] @ self.write
            if no_write:
                choices[:, self.write.any(axis=0)] = -(2**60)
            if best is not None:
                ask = best.reshape(len(prefix), len(s.c.MASKS), 2).sum(axis=2) - cost[:, None]
                choices = np.column_stack((choices, ask))
            decisions[j] = choices.argmax(axis=1)
            best = choices[np.arange(len(prefix)), decisions[j]]

        def decode(j, index):
            option = int(decisions[j][index])
            if option < len(self.actions):
                return s.Node(self.actions[option])
            mask = option - len(self.actions)
            offset = 2 * (len(s.c.MASKS) * index + mask)
            return s.question(s.c.MASKS[mask], decode(j + 1, offset), decode(j + 1, offset + 1))

        tree = decode(0, 0)
        value = F(int(best[0]), self.scale)
        w = sum(risks(tree, self.labels, self.d), ())
        check(value == utility(tree, self.labels, self.prior) - dot(w, prices) / self.scale)
        return value, tree

    def upper(self, prices):
        h, tree = self.maximize(prices)
        width = 3**self.d
        mu = [cover(self.d, prices[i*width:(i+1)*width]) / self.scale for i in GOALS]
        return h + s.LIMIT * sum(mu), tree


def normalize(trees, weights):
    mass = [max(0, round(float(w) * MASS)) for w in weights]
    total = sum(mass)
    check(abs(total - MASS) <= 1000)
    return {t: F(n, total) for t, n in zip(trees, mass, strict=True) if n}


def trim(mix, labels, d, safe):
    check(sum(mix.values()) == 1 and min(mix.values()) > 0)
    check(not any(sum(risks(safe, labels, d), ())))
    risk = max(worst(d, mixture_risk(mix, labels, d, g))[1] for g in GOALS)
    if risk <= s.LIMIT:
        return mix
    alpha = s.LIMIT / risk
    out = {t: x * alpha for t, x in mix.items()}
    out[safe] = out.get(safe, F(0)) + 1 - alpha
    return out


def solve(pricing):
    """Restricted dual LP. Its inequality multipliers give candidate tree weights."""
    labels, prior, d = pricing.labels, pricing.prior, pricing.d
    safe_score, safe = pricing.maximize([0] * pricing.width, no_write=True)
    open_tree, open_score = s.optimize(labels, prior, d, "open")
    check(pricing.maximize([0] * pricing.width)[0] == open_score)
    A, b = marginals(d)
    eq = np.column_stack((np.zeros((4*len(A), 1)), -np.kron(np.eye(4), np.array(b, float)[:, None]),
                          np.kron(np.eye(4), A)))
    objective = [1.] + [float(s.LIMIT)] * 4 + [0.] * pricing.width
    trees = list(dict.fromkeys((safe, open_tree)))
    rhs, constraints = [], []
    for _ in range(1000):
        for t in trees[len(rhs):]:
            rhs.append(-float(utility(t, labels, prior)))
            constraints.append([-1, 0, 0, 0, 0, *[-i for i in sum(risks(t, labels, d), ())]])
        res = lp(objective, A_ub=constraints, b_ub=rhs, A_eq=eq, b_eq=np.zeros(len(eq)),
                 bounds=[(None, None)] + [(0, None)] * (len(objective) - 1))
        prices = [max(0, round(float(y) * pricing.scale)) for y in res.x[5:]]
        upper, tree = pricing.upper(prices)
        if float(upper) <= res.fun + 5e-9 or tree in trees:
            mix = normalize(trees, -res.ineqlin.marginals)
            return trim(mix, labels, d, safe), prices, len(trees), safe, open_tree
        trees.append(tree)
    raise ArithmeticError("column budget exhausted")
