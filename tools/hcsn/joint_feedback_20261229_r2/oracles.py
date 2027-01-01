"""Independent explicit-generator, positive-series and closed-form oracles."""

import mpmath as mp
import numpy as np
from scipy.linalg import expm


def explicit_generator(rates, eta):
    a, b, c, d = np.asarray(rates, dtype=float).ravel()
    x, y = np.exp(eta)
    q = np.array([
        [-1, a*x, c*y, 0],
        [.5, -.5-a, 0, d*y],
        [.5, 0, -.5-c, b*x],
        [0, .5, .5, -b-d],
    ])
    directions = np.zeros((6, 4, 4))
    for index, row, column, weight in (
        (0, 0, 1, x), (1, 2, 3, x), (2, 0, 2, y), (3, 1, 3, y)
    ):
        directions[index, row, column] = weight
        directions[index, column, column] = -1
    directions[4, 0, 1], directions[4, 2, 3] = a*x, b*x
    directions[5, 0, 2], directions[5, 1, 3] = c*y, d*y
    return q, directions


def uniformization_matrices(rates, duration, eta):
    """q=2 is constant; include powers n=0,...,1024, including derivatives."""
    q, dq = explicit_generator(rates, eta)
    b = q + 2*np.eye(4)
    term, derivative = np.eye(4), np.zeros((6, 4, 4))
    total, dtotal = term.copy(), derivative.copy()
    for n in range(1, 1025):
        previous = term
        term = (duration/n) * (b @ previous)
        derivative = (duration/n) * (b @ derivative + dq @ previous)
        total += term
        dtotal += derivative
    scale = np.exp(-2*duration)
    return scale*total, scale*dtotal


def _project(matrix, derivative, initial):
    p = np.asarray(initial, dtype=float)
    total = p.sum()
    p = p / total
    v = matrix @ p
    mass = v.sum()
    dv = np.column_stack([(derivative @ p).T,
                          (matrix - v[:, None]) / total])
    dm = dv.sum(axis=0)
    value = np.r_[np.log(mass), v/mass]
    jac = np.vstack([dm/mass, dv/mass-v[:, None]*dm/mass**2])
    return value, jac


def uniformization(rates, duration, eta, initial):
    matrix, derivative = uniformization_matrices(rates, duration, eta)
    q, _ = explicit_generator(rates, eta)
    derivative = np.concatenate([derivative, (q @ matrix)[None]], axis=0)
    return _project(matrix, derivative, initial)


def uniformization_sequence(segments, eta, initial):
    count = len(segments)
    product = np.eye(4)
    derivative = np.zeros((5*count+2, 4, 4))
    for k, (rates, duration) in enumerate(segments):
        matrix, local = uniformization_matrices(rates, duration, eta)
        q, _ = explicit_generator(rates, eta)
        derivative = matrix @ derivative
        derivative[5*k:5*k+4] += local[:4] @ product
        derivative[5*k+4] += q @ matrix @ product
        derivative[5*count:] += local[4:6] @ product
        product = matrix @ product
    return _project(product, derivative, initial)


def high_precision(rates, duration, eta, initial):
    """80-digit exponential, with 8x8 block exponentials for six directions."""
    with mp.workdps(80):
        a, b, c, d = [mp.mpf(float(v)) for v in np.ravel(rates)]
        x, y = [mp.exp(mp.mpf(float(v))) for v in eta]
        t = mp.mpf(float(duration))
        q = mp.matrix([
            [-1, a*x, c*y, 0],
            [mp.mpf('.5'), -mp.mpf('.5')-a, 0, d*y],
            [mp.mpf('.5'), 0, -mp.mpf('.5')-c, b*x],
            [0, mp.mpf('.5'), mp.mpf('.5'), -b-d],
        ])
        directions = [mp.zeros(4) for _ in range(6)]
        for index, row, column, weight in (
            (0, 0, 1, x), (1, 2, 3, x), (2, 0, 2, y), (3, 1, 3, y)
        ):
            directions[index][row, column] = weight
            directions[index][column, column] = -1
        directions[4][0, 1], directions[4][2, 3] = a*x, b*x
        directions[5][0, 2], directions[5][1, 3] = c*y, d*y
        matrix = mp.expm(q*t)
        dm = []
        for direction in directions:
            block = mp.zeros(8)
            for row in range(4):
                for col in range(4):
                    block[row, col] = q[row, col]*t
                    block[row+4, col+4] = q[row, col]*t
                    block[row, col+4] = direction[row, col]*t
            transform = mp.expm(block)
            dm.append(mp.matrix([[transform[r, c+4] for c in range(4)]
                                 for r in range(4)]))
        dm.append(q * matrix)
        p = mp.matrix([mp.mpf(float(v)) for v in initial])
        total = sum(p)
        p /= total
        v = matrix * p
        mass = sum(v)
        dv = [direction * p for direction in dm]
        dv.extend([(matrix[:, i]-v)/total for i in range(4)])
        value = np.array([float(mp.log(mass))] + [float(v[i]/mass)
                                                for i in range(4)])
        jac = np.array([[float(sum(col)/mass) for col in dv]] + [
            [float(col[r]/mass-v[r]*sum(col)/mass**2) for col in dv]
            for r in range(4)
        ])
        return value, jac


def physical_moments(rates, duration, initial):
    """Independent exact closure in the binary moment basis (m0,m1,z,n0,n1,1)."""
    h = np.asarray(rates)
    a, c = h[:, 0]
    beta, delta = h[:, 1] - h[:, 0]
    operator = np.array([
        [-.5-a, 0, -beta, 0, 0, .5],
        [0, -.5-c, -delta, 0, 0, .5],
        [.5, .5, -1-h[0, 1]-h[1, 1], 0, 0, 0],
        [a, 0, beta, 0, 0, 0],
        [0, c, delta, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
    ])
    p = np.asarray(initial)
    start = [p[1]+p[3], p[2]+p[3], p[3], 0, 0, 1]
    return (expm(operator*duration) @ start)[:5]


def single_cell_closed(hazard, duration, eta, ready, recovery=.5):
    delta = np.expm1(eta)
    s = hazard + recovery
    d = np.sqrt(s*s+4*hazard*recovery*delta)
    lam = 2*hazard*recovery*delta/(d+s)
    q = (hazard*delta*ready-lam)/d
    w = -np.expm1(-d*duration)
    mass_factor = 1+q*w
    log_mgf = lam*duration + np.log1p(q*w)
    ready_tilt = (ready*np.exp(-d*duration)+(recovery+ready*lam)*w/d)
    return log_mgf, ready_tilt/mass_factor


def uncoupled_closed(rates, duration, eta, initial):
    p = np.asarray(initial)
    a0, a1 = p[1]+p[3], p[2]+p[3]
    l0, b0 = single_cell_closed(rates[0][0], duration, eta[0], a0)
    l1, b1 = single_cell_closed(rates[1][0], duration, eta[1], a1)
    return np.array([l0+l1, (1-b0)*(1-b1), b0*(1-b1), (1-b0)*b1, b0*b1])


def feedback_closed(duration, eta):
    effective_eta = np.logaddexp(*eta)-np.log(2)
    log_mgf, ready = single_cell_closed(2, duration, effective_eta, 1)
    mark = np.exp(eta) / np.exp(eta).sum()
    value = np.array([log_mgf, 0, (1-ready)*mark[1],
                      (1-ready)*mark[0], ready])
    decay = np.exp(-2.5*duration)
    z, m = .2+.8*decay, .6+.4*decay
    counts = .2*duration+.32*(-np.expm1(-2.5*duration))
    return value, np.array([m, m, z, counts, counts])


def incorrect_mean_closure(duration):
    """Deliberately wrong independence closure, with its own exact ODE solution."""
    u = .25*np.exp(-1.5*duration)
    m = (.5+u)/(1-u)
    count = .25*duration-.5*np.log((1-u)/.75)-m+1
    return m, count
