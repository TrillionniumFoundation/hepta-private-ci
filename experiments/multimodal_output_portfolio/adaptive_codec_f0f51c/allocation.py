"""Small exact rational solver and independent certificate for a local Hamiltonian.

Maximize d'w - w'Qw/2 over w>=0, sum w=1, cost'w<=budget. For research
and cross-checks of the small output allocator, never in a token-level loop.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations


def rational(x):
    if type(x) not in (int, F):
        raise ValueError("provide integer or Fraction, no implicit float conversion")
    return F(x)


def dot(a, b):
    return sum((x * y for x, y in zip(a, b, strict=True)), start=F(0))


def solve_linear(rows, targets):
    n = len(rows)
    a = [list(r) + [x] for r, x in zip(rows, targets, strict=True)]
    for i in range(n):
        k = next((j for j in range(i, n) if a[j][i]), None)
        if k is None:
            raise ArithmeticError("dependent equations")
        a[i], a[k] = a[k], a[i]
        scale = a[i][i]
        a[i] = [v / scale for v in a[i]]
        for j in range(n):
            if j != i and a[j][i]:
                factor = a[j][i]
                a[j] = [v - factor * t for v, t in zip(a[j], a[i], strict=True)]
    return tuple(row[-1] for row in a)


def problem(d, Q, c, budget):
    n = len(d)
    if not 2 <= n <= 8 or len(c) != n or len(Q) != n or any(len(row) != n for row in Q):
        raise ValueError("expected 2 to 8 coordinates")
    d = tuple(map(rational, d))
    c = tuple(map(rational, c))
    b = rational(budget)
    A = tuple(tuple(map(rational, row)) for row in Q)
    if min(c) < 0 or min(c) > b or A != tuple(zip(*A, strict=True)):
        raise ValueError("negative price, infeasibility or asymmetric curvature")
    # Strict positive definiteness by exact Schur complements.
    lower = A
    for _ in range(n):
        pivot = lower[0][0]
        if pivot <= 0:
            raise ValueError("non-positive curvature bound")
        lower = tuple(
            tuple(
                t - r[0] * u / pivot for t, u in zip(r[1:], lower[0][1:], strict=True)
            )
            for r in lower[1:]
        )
    return d, A, c, b


@dataclass(frozen=True)
class Allocation:
    weights: tuple
    objective: F
    expenditure: F
    budget_price: F
    mass_price: F


def feasible_vertices(c, b):
    """Vertices of a simplex clipped by one halfspace."""
    n = len(c)
    for i, ci in enumerate(c):
        if ci > b:
            continue
        unit = [F(0)] * n
        unit[i] = F(1)
        yield tuple(unit)
        if ci == b:
            continue
        for j, cj in enumerate(c):
            if cj > b:
                s = (b - ci) / (cj - ci)
                pair = [F(0)] * n
                pair[i], pair[j] = 1 - s, s
                yield tuple(pair)


def check(d, Q, c, budget, certificate):
    """Check first-order optimality at all extreme points, separately from KKT."""
    d, Q, c, b = problem(d, Q, c, budget)
    w = tuple(map(rational, certificate.weights))
    if len(d) != len(w) or min(w) < 0 or sum(w) != 1 or dot(c, w) > b:
        raise ValueError("infeasible certificate")
    qw = tuple(dot(q, w) for q in Q)
    g = tuple(x - y for x, y in zip(d, qw, strict=True))
    violation = max(dot(g, v) - dot(g, w) for v in feasible_vertices(c, b))
    if violation != 0:
        raise ValueError("first-order violation")
    if rational(certificate.objective) != dot(d, w) - dot(w, qw) / 2 or rational(
        certificate.expenditure
    ) != dot(c, w):
        raise ValueError("wrong receipt value")
    price = rational(certificate.budget_price)
    mass = rational(certificate.mass_price)
    slack = tuple(mass + price * ci - x for ci, x in zip(c, g, strict=True))
    if (
        price < 0
        or price * (b - dot(c, w)) != 0
        or min(slack) < 0
        or dot(w, slack) != 0
    ):
        raise ValueError("invalid shadow price")
    return True


def allocate(d, Q, c, budget):
    d, Q, c, b = problem(d, Q, c, budget)
    n = len(c)
    for width in range(n, 0, -1):
        for support in combinations(range(n), width):
            cost = [c[i] for i in support]
            if min(cost) > b:
                continue
            for tight in (False, True):
                if tight and not min(cost) < b < max(cost):
                    continue
                equalities = [[F(1)] * width] + ([cost] if tight else [])
                rhs = [d[i] for i in support] + [F(1)] + ([b] if tight else [])
                rows = [
                    [Q[i][j] for j in support] + [row[k] for row in equalities]
                    for k, i in enumerate(support)
                ]
                rows.extend(row + [F(0)] * len(equalities) for row in equalities)
                sol = solve_linear(rows, rhs)
                if min(sol[:width]) <= 0:
                    continue
                w = [F(0)] * n
                for i, v in zip(support, sol[:width], strict=True):
                    w[i] = v
                w = tuple(w)
                paid = dot(c, w)
                if paid > b:
                    continue
                grad = [d[i] - dot(Q[i], w) for i in range(n)]
                price = sol[-1] if tight else F(0)
                mass = sol[width]
                # A constant-cost face can need a price for inactive coordinates.
                if not tight and paid == b and all(ci == b for ci in cost):
                    price = max(
                        [F(0)]
                        + [(grad[i] - mass) / (c[i] - b) for i in range(n) if c[i] > b]
                    )
                    mass -= price * b
                if price < 0 or any(grad[i] > mass + price * c[i] for i in range(n)):
                    continue
                result = Allocation(
                    w, (dot(d, w) + dot(grad, w)) / 2, paid, price, mass
                )
                check(d, Q, c, b, result)
                return result
    raise ArithmeticError("no optimality certificate")


def hamiltonian(p, hessian, M, noise, base, linear, curvature, eta):
    """Coordinates of M and noise are indexed first by control, then by state."""
    if rational(eta) < 0:
        raise ValueError("negative risk")
    m, n = len(p), len(linear)
    if (
        len(M) != n
        or len(noise) != n
        or len(base) != m
        or len(hessian) != m
        or any(len(row) != m for row in (*M, *noise, *hessian))
        or not m
        or not len(base[0])
        or any(len(row) != len(base[0]) for mat in (base, *noise) for row in mat)
        or len(curvature) != n
        or any(len(row) != n for row in curvature)
    ):
        raise ValueError("mismatched coefficients")
    for rows in (M, hessian, base, curvature, *noise, (p, linear)):
        for row in rows:
            for v in row:
                rational(v)
    K = [[hessian[i][j] - eta * p[i] * p[j] for j in range(m)] for i in range(m)]
    if any(K[i][j] != K[j][i] for j in range(m) for i in range(m)):
        raise ValueError("non-symmetric Hessian")

    def cov(X, Y):
        return sum(K[a][b] * dot(X[a], Y[b]) for a in range(m) for b in range(m))

    d = [linear[i] + dot(M[i], p) + cov(noise[i], base) for i in range(n)]
    Q = [
        [curvature[i][j] - cov(noise[i], noise[j]) for j in range(n)] for i in range(n)
    ]
    return d, Q
