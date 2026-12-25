"""Finite rational laws and closed conditional polynomials; no external data."""
from fractions import Fraction as Q
from itertools import product

GRID = (Q(1, 4), Q(1, 2), Q(3, 4))
FEES = (Q(0), Q(1, 8), Q(1, 4))
REPLICAS = (2, 3, 4)
COUNTER_GRID = (Q(1, 3), Q(1, 2), Q(2, 3))
ZERO = (Q(0), Q(0))
PLAN = {
    "single_shared_cases": 81, "single_shared_atoms": 1512,
    "joint_cases": 27, "joint_atoms": 216,
    "prefix_counter_cases": 9, "prefix_counter_atoms": 18,
    "correlated_counter_cases": 9, "correlated_counter_atoms": 18,
    "target_counter_cases": 12, "target_counter_atoms": 72,
    "cost_counter_cases": 6, "cost_counter_atoms": 12,
    "budget_counter_cases": 1, "budget_counter_atoms": 1,
    "cases": 145, "atoms": 1849, "checks": 4018,
    "optimizer_updates": 0, "model_calls": 0, "dataset_reads": 0,
}


def add(*vs):
    return tuple(sum((v[k] for v in vs), Q(0)) for k in range(2))


def scale(a, v):
    return tuple(a * x for x in v)


def inner(x, y):
    """Fixed positive-definite M=((2,1),(1,3))."""
    return 2*x[0]*y[0] + x[0]*y[1] + x[1]*y[0] + 3*x[1]*y[1]


def mean(items):
    return add(*(scale(p, v) for p, v in items))


def variance(items):
    m = mean(items)
    return sum((p * inner(add(v, scale(-1, m)), add(v, scale(-1, m)))
                for p, v in items), Q(0))


def bern(p, bit):
    return p if bit else 1-p


def bern_score(p, bit):
    return Q(bit)/p - Q(1-bit)/(1-p)


def prefix(theta, z):
    return bern(theta, z), (bern_score(theta, z), Q(0))


def continuation(theta, phi, z, d):
    r = (1 + theta + phi*z)/4
    s = bern_score(r, d)
    return bern(r, d), (s/4, s*z/4)


def single(theta, phi, fee, z, d):
    cost = Q(3 + z + d)
    value = (1+theta)*z + (1+phi)*d + theta*z*d - fee*cost
    return value, (Q(z+z*d), Q(d)), cost


def joint(theta, phi, fee, z, ds):
    d1, d2 = ds
    cost = Q(5 + z + d1 + d2)
    value = (1+theta)*z + (1+phi)*d1*d2 + theta*z*(d1+d2) - fee*cost
    return value, (Q(z+z*(d1+d2)), Q(d1*d2)), cost


def closed_single(theta, phi, fee):
    """Different route: differentiate explicit conditional polynomial a+b*r."""
    m, dt, dp = [], [], []
    for z in (0, 1):
        r = (1+theta+phi*z)/4
        a = (1+theta)*z - fee*(3+z)
        b = 1+phi+theta*z-fee
        m.append(a+b*r)
        dt.append(z+z*r+b/4)
        dp.append(r+b*z/4)
    value = (1-theta)*m[0] + theta*m[1]
    grad = (m[1]-m[0]+(1-theta)*dt[0]+theta*dt[1],
            (1-theta)*dp[0]+theta*dp[1])
    return value, grad, (m[1]-m[0], Q(0))


def closed_joint(theta, phi, fee):
    """Different route: conditional joint reward polynomial in r, not scores."""
    m, dt, dp = [], [], []
    for z in (0, 1):
        r = (1+theta+phi*z)/4
        m.append((1+theta)*z+(1+phi)*r*r+2*theta*z*r-fee*(5+z+2*r))
        dt.append(z+(1+phi)*r/2+2*z*r+theta*z/2-fee/2)
        dp.append(r*r+(1+phi)*r*z/2+theta*z*z/2-fee*z/2)
    return ((1-theta)*m[0]+theta*m[1],
            (m[1]-m[0]+(1-theta)*dt[0]+theta*dt[1],
             (1-theta)*dp[0]+theta*dp[1]))


def conditional_moments(theta, phi, fee, b0):
    """Two outcomes per prefix, independent of n-replica atom enumeration."""
    means, within, centered, penalty = [], Q(0), Q(0), Q(0)
    for z in (0, 1):
        q, s0 = prefix(theta, z)
        rows = []
        for d in (0, 1):
            p, s = continuation(theta, phi, z, d)
            f, a, _ = single(theta, phi, fee, z, d)
            k = add(a, scale(f-b0, s0), scale(f, s))
            rows.append((p, f, s, k))
        m = sum((p*f for p, f, _, _ in rows), Q(0))
        vf = sum((p*(f-m)**2 for p, f, _, _ in rows), Q(0))
        b = sum((p*inner(s, s) for p, _, s, _ in rows), Q(0))
        nu = mean([(p, scale(f, s)) for p, f, s, _ in rows])
        ks = [(p, k) for p, _, _, k in rows]
        means.append((q, mean(ks)))
        within += q*variance(ks)
        centered += q*variance([(p, add(k, scale(-m, s))) for p, _, s, k in rows])
        penalty += q*(vf*b+inner(nu, nu))
    return variance(means), within, centered, penalty


def atoms(theta, phi, n):
    for z in (0, 1):
        q, s0 = prefix(theta, z)
        for ds in product((0, 1), repeat=n):
            p, scores = q, []
            for d in ds:
                pd, s = continuation(theta, phi, z, d)
                p *= pd
                scores.append(s)
            yield z, ds, p, s0, scores
