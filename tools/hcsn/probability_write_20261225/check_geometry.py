"""Independent active-face QP and HiGHS LP checks of the geometric core."""
import itertools
import json
import math
from pathlib import Path
import random
from time import perf_counter
import numpy as np
from scipy.optimize import linprog
import scipy
from polytope import RowWedge


def constraints(lo, hi, mass):
    n, k = len(lo), len(lo)//2
    eye = np.eye(n)
    rows, rhs = list(eye)+list(-eye), list(hi)+list(-np.asarray(lo))
    for j in range(k):
        row = np.zeros(n); row[j], row[k+j] = -1, 1
        rows.extend((row.copy(), row-2*eye[k+j]))
        rhs.extend((0., 0.))
    equality = np.r_[np.ones(k), np.zeros(k)][None, :]
    return np.asarray(rows), np.asarray(rhs), equality, np.array([mass])


def face_projection(y, lo, hi, mass):
    """Enumerate every independent active face; no water filling is reused."""
    a, b, e, f = constraints(lo, hi, mass)
    best, objective = None, math.inf
    for size in range(len(y)):
        for active in itertools.combinations(range(len(b)), size):
            c = np.concatenate((e, a[list(active)]), axis=0)
            rhs = np.concatenate((f, b[list(active)]))
            if np.linalg.matrix_rank(c) != len(c):
                continue
            dual = np.linalg.solve(c@c.T, c@y-rhs)
            z = y-c.T@dual
            if np.max(a@z-b) > 2e-10 or abs(float((e@z-f).item())) > 2e-10:
                continue
            value = float(np.sum((z-y)**2))
            if value < objective:
                best, objective = z, value
    if best is None:
        raise AssertionError("independent face enumeration found no point")
    return best


def run():
    start = perf_counter()
    rng = random.Random(2026122507)
    mass = 1/math.sqrt(2)
    cases = []
    # A clipped d target has an actual kink plateau: replacing y_d by clip(y_d)
    # in the objective produces the wrong a and is deliberately caught here.
    lo, hi = [0., 0., 0., -mass], [mass, mass, .2, mass]
    cases.append((lo, hi, [0., mass-.2, 10., 0.]))
    cases.append(([0., 0., -.2, -mass], [mass, mass, 0., mass], [0., mass-.2, -10., 0.]))
    cases.append(([0., 0., .2, -mass], [mass, mass, .3, mass], [-1., .2, -10., 0.]))
    cases.append(([0., 0., -.3, -mass], [mass, mass, -.2, mass], [-1., .2, 10., 0.]))
    cases.append(([.2, mass-.2, 0., 0.], [.2, mass-.2, 0., 0.], [4., -3., 10., -9.]))
    cases.append(([0., 0., -mass, -mass], [mass, mass, mass, mass], [1., 1., 0., 0.]))
    for case in range(48):
        a0 = mass*rng.uniform(.1, .9)
        a = [a0, mass-a0]
        witness = a+[rng.uniform(-x, x) for x in a]
        lo = [x-rng.uniform(.01, .5) for x in witness]
        hi = [x+rng.uniform(.01, .5) for x in witness]
        if case % 12 == 0:
            lo[2] = hi[2] = witness[2]
        y = [rng.uniform(-3., 3.) for _ in witness]
        cases.append((lo, hi, y))
    max_projection, max_oracle, max_feasibility = 0., 0., 0.
    plateau = None
    for index, (lo, hi, y) in enumerate(cases):
        domain = RowWedge(lo, hi, mass)
        z, vertex = np.array(domain.project(y)), np.array(domain.linear(y))
        ref = face_projection(np.array(y), lo, hi, mass)
        a, b, e, f = constraints(lo, hi, mass)
        lp = linprog(y, A_ub=a, b_ub=b, A_eq=e, b_eq=f, bounds=[(None, None)]*len(y), method="highs")
        if not lp.success:
            raise AssertionError(lp.message)
        max_projection = max(max_projection, float(np.max(np.abs(z-ref))))
        max_oracle = max(max_oracle, abs(float(np.dot(y, vertex))-lp.fun))
        max_feasibility = max(max_feasibility, domain.check(z), domain.check(vertex))
        if index == 0:
            plateau = z.tolist()
            assert np.max(np.abs(z-np.array([.2, mass-.2, .2, 0.]))) < 1e-12
        assert np.max(np.abs(np.array(domain.project(z))-z)) < 1e-11
    assert max_projection < 5e-10 and max_oracle < 5e-10
    # Larger rows use an independent LP variational certificate for projection:
    # min_w <z-y,w-z> >= 0 is necessary and sufficient for a convex projection.
    max_kkt_gap = 0.
    for _ in range(16):
        weights = [rng.uniform(.1, 1.) for _ in range(10)]
        a = [mass*w/sum(weights) for w in weights]
        a[-1] = mass-math.fsum(a[:-1])
        witness = a+[rng.uniform(-x, x) for x in a]
        lo = [x-rng.uniform(.01, .4) for x in witness]
        hi = [x+rng.uniform(.01, .4) for x in witness]
        y = np.array([rng.uniform(-3., 3.) for _ in witness])
        domain = RowWedge(lo, hi, mass)
        z, vertex = np.array(domain.project(y)), np.array(domain.linear(y))
        aa, b, e, f = constraints(lo, hi, mass)
        grad = z-y
        for cost, point, projection in ((grad, z, True), (y, vertex, False)):
            lp = linprog(cost, A_ub=aa, b_ub=b, A_eq=e, b_eq=f,
                         bounds=[(None, None)]*len(y), method="highs")
            assert lp.success
            error = abs(float(np.dot(cost, point))-lp.fun)
            if projection:
                max_kkt_gap = max(max_kkt_gap, error)
            else:
                max_oracle = max(max_oracle, error)
        max_feasibility = max(max_feasibility, domain.check(z), domain.check(vertex))
    assert max_kkt_gap < 5e-10 and max_oracle < 5e-10
    rejected = 0
    broad = RowWedge([0., -1e20], [1e20, 1e20], mass)
    assert broad.project([0., 0.]) == [mass, 0.]
    try:
        broad.check([0., 0.])
    except ArithmeticError:
        rejected += 1
    else:
        raise AssertionError('redundant box bounds weakened probability normalization')
    invalid = (
        ([-1., -1.], [1., -2.], mass),
        ([0., 2.], [mass, 3.], mass),
        ([0., -mass], [.1, mass], mass),
        ([0., -mass], [mass, mass], float("nan")),
    )
    for args in invalid:
        try:
            RowWedge(*args)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("empty or malformed domain accepted")
    return dict(cases=len(cases), ten_pair_kkt_cases=16, max_projection_kkt_gap=max_kkt_gap, rejected=rejected, max_projection_error=max_projection,
                max_linear_objective_error=max_oracle, max_feasibility_error=max_feasibility,
                plateau_projection=plateau, numpy=np.__version__, scipy=scipy.__version__,
                seconds=perf_counter()-start)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
