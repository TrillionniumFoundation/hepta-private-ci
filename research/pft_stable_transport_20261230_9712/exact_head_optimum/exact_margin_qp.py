"""Exact active-set dual for one fixed, full-row-rank margin problem.

This is finite convex optimization, not backpropagation. A successful result
includes exact primal feasibility, dual feasibility and equality of objectives.
Iteration/time limits return an incomplete result, never an optimality claim.
"""
from fractions import Fraction
from math import lcm
import time

F = Fraction


def exact(value):
    if not isinstance(value, (int, Fraction)):
        raise TypeError('only integers and exact fractions are accepted')
    return F(value)


def dot(a, b):
    if len(a) != len(b):
        raise ValueError('dot dimensions differ')
    return sum((x*y for x, y in zip(a, b)), F(0))


def matvec(a, x):
    return [dot(row, x) for row in a]


def solve_exact(a, b):
    """Fraction-free Bareiss elimination, followed by exact back substitution.

    Called only on positive-definite principal submatrices. Positive row
    denominator clearing preserves nonzero leading principal pivots.
    """
    n = len(b)
    if n == 0:
        return []
    if len(a) != n or any(len(row) != n for row in a):
        raise ValueError('square system required')
    rows = []
    for row, rhs in zip(a, b):
        vals = [exact(v) for v in row]+[exact(rhs)]
        scale = lcm(*(v.denominator for v in vals))
        rows.append([int(v*scale) for v in vals])
    previous = 1
    for k in range(n-1):
        pivot = rows[k][k]
        if pivot == 0:
            raise ArithmeticError('zero exact pivot')
        for i in range(k+1, n):
            for j in range(k+1, n+1):
                num = rows[i][j]*pivot-rows[i][k]*rows[k][j]
                value, remainder = divmod(num, previous)
                if remainder:
                    raise ArithmeticError('nonexact Bareiss division')
                rows[i][j] = value
            rows[i][k] = 0
        previous = pivot
    x = [F(0)]*n
    for i in range(n-1, -1, -1):
        if rows[i][i] == 0:
            raise ArithmeticError('singular exact system')
        x[i] = (F(rows[i][n])-dot(rows[i][i+1:n], x[i+1:]))/rows[i][i]
    if matvec(a, x) != b:
        raise ArithmeticError('exact solve residual is nonzero')
    return x


def positive_definite(a):
    """Exact LDL factorization; every diagonal pivot must be strictly positive."""
    n = len(a)
    if n == 0 or any(len(row) != n for row in a):
        raise ValueError('nonempty square Gram matrix required')
    if any(a[i][j] != a[j][i] for i in range(n) for j in range(n)):
        raise ValueError('Gram matrix must be exactly symmetric')
    lower = [[F(0)]*n for _ in range(n)]
    diagonal = []
    for i in range(n):
        d = a[i][i]-sum((lower[i][k]**2*diagonal[k] for k in range(i)), F(0))
        if d <= 0:
            raise ValueError('Gram matrix is not strictly positive definite')
        diagonal.append(d)
        lower[i][i] = F(1)
        for j in range(i+1, n):
            lower[j][i] = (a[j][i]-sum((lower[j][k]*lower[i][k]*diagonal[k]
                                      for k in range(i)), F(0)))/d
    if any(sum((lower[i][k]*diagonal[k]*lower[j][k] for k in range(n)), F(0))
           != a[i][j] for i in range(n) for j in range(n)):
        raise ArithmeticError('exact LDL reconstruction failed')
    return diagonal


def objective(g, c, alpha):
    return dot(c, alpha)-dot(alpha, matvec(g, alpha))/2


def verify_kkt(g, c, alpha):
    ga = matvec(g, alpha)
    slack = [v-r for v, r in zip(ga, c)]
    primal = dot(alpha, ga)/2
    dual = dot(c, alpha)-primal
    checks = {
        'nonnegative_dual': all(v >= 0 for v in alpha),
        'nonnegative_primal_slack': all(v >= 0 for v in slack),
        'exact_complementarity': all(a*s == 0 for a, s in zip(alpha, slack)),
        'exact_primal_dual_equality': primal == dual,
    }
    return {'checks': checks, 'passed': all(checks.values()),
            'slack': slack, 'primal': primal, 'dual': dual}


def solve_margin_dual(gram, rhs, max_solves=2048, time_budget=None):
    """Maximize c^T alpha-alpha^T G alpha/2, with alpha >= 0.

    G must be positive definite. The entering index is the smallest inactive
    index with strictly positive reduced gradient; no tolerance or clipping.
    Every rejected active component is removed at its exact zero crossing.
    """
    started = time.perf_counter()
    g = [[exact(v) for v in row] for row in gram]
    c = [exact(v) for v in rhs]
    if len(g) != len(c) or max_solves < 0:
        raise ValueError('invalid dimensions or solve cap')
    pivots = positive_definite(g)
    n = len(c)
    alpha = [F(0)]*n
    active, history = [], []
    solves = 0
    previous_value = F(0)

    def finish(status):
        return {'status': status, 'alpha': alpha.copy(), 'active': active.copy(),
                'working_set_solves': solves, 'history': history,
                'positive_ldl_pivots': pivots,
                'kkt': verify_kkt(g, c, alpha),
                'wall_seconds': time.perf_counter()-started}

    while True:
        reduced = [v-w for v, w in zip(c, matvec(g, alpha))]
        entering = next((i for i in range(n) if i not in active and reduced[i] > 0), None)
        if entering is None:
            result = finish('exact_optimum')
            if not result['kkt']['passed']:
                raise ArithmeticError('stopping condition did not establish KKT')
            return result
        active = sorted(active+[entering])
        removals = []
        while True:
            if solves >= max_solves:
                return finish('working_set_limit')
            if time_budget is not None and time.perf_counter()-started >= time_budget:
                return finish('time_limit')
            sub = [[g[i][j] for j in active] for i in active]
            solution = solve_exact(sub, [c[i] for i in active])
            solves += 1
            z = [F(0)]*n
            for i, value in zip(active, solution):
                z[i] = value
            blocked = [i for i in active if z[i] <= 0]
            if not blocked:
                alpha = z
                break
            fractions = [(alpha[i]/(alpha[i]-z[i]), i) for i in blocked
                         if alpha[i]-z[i] > 0]
            if not fractions:
                # A zero-valued optimum component can be removed directly.
                zero = [i for i in blocked if alpha[i] == z[i] == 0]
                if len(zero) != len(blocked):
                    raise ArithmeticError('invalid exact boundary step')
                active = [i for i in active if i not in zero]
                removals.append({'theta': F(0), 'indices': zero})
                continue
            theta = min(v for v, _ in fractions)
            if not 0 <= theta <= 1:
                raise ArithmeticError('boundary fraction outside [0,1]')
            alpha = [a+theta*(b-a) for a, b in zip(alpha, z)]
            if any(a < 0 for a in alpha):
                raise ArithmeticError('nonnegative dual path violated')
            zero = [i for i in active if alpha[i] == 0]
            if not zero:
                raise ArithmeticError('boundary step removed no active constraint')
            active = [i for i in active if i not in zero]
            removals.append({'theta': theta, 'indices': zero})
        value = objective(g, c, alpha)
        if value <= previous_value:
            raise ArithmeticError('completed outer step did not strictly improve dual')
        history.append({'entering': entering, 'active': active.copy(),
                        'removals': removals, 'dual': value})
        previous_value = value
