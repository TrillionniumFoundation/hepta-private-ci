"""Independent LP check. scipy/HiGHS numbers are diagnostics, not certificates."""
from collections import Counter
from fractions import Fraction
import json
from random import Random

import numpy as np
from scipy.optimize import linprog

from mixture_bound import Law, bound


def surfaces(rows):
    grid = sorted(set(x for r in rows for x, n in r.bins))
    table = []
    for row in rows:
        ticks, freq = np.array(row.bins).T
        pr = freq/freq.sum()
        reward = -ticks/10
        means = pr@reward - row.calls/(100*sum(freq))
        cuts = np.array(grid)/10
        table.append(means - cuts/4 - 5*(np.maximum(0, -cuts[:,None]-reward)@pr))
    return np.stack(table)


def solve_lp(old, new):
    a, b = surfaces(old), surfaces(new)
    m = len(old)
    equality = np.array([[1.]*m+[0.]])
    feasible = [(0,1)]*m + [(None,None)]
    # For a fixed old supporting line, the new epigraph has one half-space per cut.
    result = []
    for base in a.T:
        matrix = np.column_stack((b.T-base, -np.ones(b.shape[1])))
        lp = linprog([0.]*m+[1.], A_ub=matrix, b_ub=np.zeros(b.shape[1]),
                     A_eq=equality, b_eq=[1.], bounds=feasible, method='highs')
        if not lp.success:
            raise ArithmeticError(lp.message)
        result.append(lp.fun)
    return min(result), len(result)


def check(groups):
    d = 0.
    calls = reversals = pairs = n = 0
    for old, new in groups:
        record = bound(old, new)
        value, k = solve_lp(old, new)
        delta = Fraction(record["worst"])
        d = max(d, abs(float(delta)-value))
        if d > 1e-8:
            raise ArithmeticError("LP comparison")
        pairs += delta < Fraction(record["endpoint"])
        reversals += delta < 0 <= Fraction(record["endpoint"])
        calls += k
        n += 1
    return dict(comparisons=n, linear_programs=calls, strict_interior=pairs,
                endpoint_false_accepts=reversals, errors_over_1e_8=0)


def example(seed=251226):
    prng = Random(seed)
    def draw(size):
        loss = prng.choices(range(-8,2), k=size)
        for _ in range(prng.randrange(size//10+1)):
            loss[prng.randrange(size)] = prng.randrange(2,14)
        return Law(tuple(sorted(Counter(loss).items())), prng.randint(size, 7*size))
    for m in (2, 3, 5, 13, 32):
        for _ in range(20):
            sizes = [prng.randint(8, 112) for i in range(m)]
            yield [[draw(n) for n in sizes] for k in range(2)]


if __name__ == "__main__":
    print(json.dumps(check(example()), sort_keys=True, indent=2))
