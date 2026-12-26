"""Reproduce the four-head Gaussian model in control.md. No media are used."""
from functools import lru_cache
import json
import math

import numpy as np
from scipy.integrate import quad_vec
from scipy.special import expit, ndtr

E = 0.4
K = np.array([1, -1, 2, -2])
C = K / math.sqrt(20)
G = E / math.sqrt(1 - E**2)
F0 = 0.5


def terminal_moment(x, tau):
    """Expectation of (1 - E*cos(X))**2 with X ~ N(x,tau)."""
    return (1 + E**2 / 2 - 2 * E * np.exp(-tau / 2) * np.cos(x)
            + E**2 / 2 * np.exp(-2 * tau) * np.cos(2 * x))


def ce(moment):
    return F0 - 0.5 * np.log(moment / (1 - E)**2)


def continuous(x, tau):
    return F0 * tau - np.log((1 - E * np.exp(-tau / 2) * np.cos(x)) / (1 - E))


def feedback(x, tau):
    b = E * np.exp(-tau / 2)
    return 0.25 + C * (b * np.sin(x) / (1 - b * np.cos(x)))[..., None]


@lru_cache(None)
def menu(m):
    """Keep the lowest quadratic cost for each signed exposure."""
    best = {}
    for i in range(m + 1):
        for j in range(m - i + 1):
            for k in range(m - i - j + 1):
                r = (i, j, k, m - i - j - k)
                u = i - j + 2 * (r[2] - r[3])
                score = sum(y*y for y in r)
                if u not in best or score < best[u][0]:
                    best[u] = score, r
    counts = np.array([best[u][1] for u in sorted(best)])
    a = counts / m
    return counts, a @ C, np.sum((a - 0.25)**2, axis=1)


def hold_gap(n, m):
    """Conservative CE bound, exact observations and dynamics."""
    kx = math.sqrt(0.5) * E / (1 - E)
    kt = kx / (2 * (1 - E))
    drift = 2 * (max(abs(C)) + G)
    r = (1/m + (kt + drift*kx)/(n*math.sqrt(3)) + kx/math.sqrt(2*n))**2
    return n / 2 * np.log1p(np.expm1(4 / n) * min(1, r / 2))


def solve_grid(n, m, size):
    """Backward Bellman on nearest phase nodes with a clipped Gaussian increment."""
    counts, exposure, penalty = menu(m)
    step = 2 * np.pi / size
    angles = step * np.arange(size)
    val = (1 - E * np.cos(angles))**2
    # Under the exponential tilt the transition mean is -2 a'C / n.
    loc = -2 * exposure[:, None] / n
    # Clip at 10 standard deviations by extending the two outermost bins.
    radius = math.ceil((abs(loc).max() + 10 / math.sqrt(n)) / step)
    mids = (np.arange(-radius, radius) + 0.5) * step
    weights = np.diff(ndtr((mids - loc) * math.sqrt(n)), axis=1, prepend=0., append=1.)
    kernel = np.zeros((len(counts), size))
    index = np.arange(-radius, radius + 1) % size
    for k, row in enumerate(weights):
        kernel[k] = np.bincount(index, weights=row, minlength=size)
    assert np.min(kernel) >= 0 and np.max(abs(kernel.sum(axis=1) - 1)) < 1e-13
    # Circular cross-correlation with positive kernel. Compare against direct sums.
    kernel *= np.exp(2 * penalty[:, None] / n)
    freq = np.fft.rfft(kernel).conj()
    for k in range(n):
        cand = np.fft.irfft(freq * np.fft.rfft(val), n=size)
        if k == 0:
            assert np.max(abs(cand[:, 7] - kernel @ np.roll(val, -7))) < 1e-12
        val = cand.min(axis=0)
    assert np.min(val) > 0
    value = ce(val[0])
    # The terminal utility is G-Lipschitz and all Bellman iterates preserve
    # its oscillation. The clipped tail has mass at most 2*Phi(-10).
    approx = n * (G * step / 2 + math.expm1(2 * G * np.pi) * ndtr(-10))
    assert ce(terminal_moment(0, 1)) - approx <= value <= continuous(0, 1) + approx
    assert continuous(0, 1) - value <= hold_gap(n, m) + approx
    return dict(steps=n, blocks=m, nodes=size, actions=math.comb(m+3, 3),
                classes=len(exposure), initial=counts[cand[:, 0].argmin()].tolist(),
                ce=float(value), grid_bound=float(approx), hold_bound=float(hold_gap(n, m)))


def envelope(plus, minus):
    """Integral of the lower envelope, with the two-probe posterior weight."""
    # Keep the smallest intercept first on tied slopes.
    stack = []
    for slope, intercept in sorted(zip(minus.tolist(), plus.tolist()), key=lambda p: (-p[0], p[1])):
        if stack and stack[-1][1] == slope:
            continue
        while stack:
            t, b, a = stack[-1]
            crossing = (intercept - a) / (b - slope)
            if crossing > t:
                break
            stack.pop()
        stack.append((crossing if stack else -np.inf, slope, intercept))
    result = 0.
    for i, (left, b, a) in enumerate(stack):
        right = min(1., stack[i+1][0]) if i+1 < len(stack) else 1.
        left = max(left, 0.)
        if left < right:
            result += 0.7*a*(right**0.75 - left**0.75) + 0.3*b*(right**1.75 - left**1.75)
    return result


def choose_second(m, x, calibration_pairs, *, plug_in=False):
    """Count policy. Pairs contain standardized phase and head-3 quality increments."""
    if type(m) is not int or m <= 0 or m % 4:
        raise ValueError('M must be positive and divisible by four')
    pairs = np.asarray(calibration_pairs, dtype=float)
    if pairs.shape != (2, 2) or not np.isfinite(pairs).all() or not math.isfinite(x):
        raise ValueError('expected finite phase and two pairs')
    log_odds = 2 * E / (1-E**2) * (pairs[:, 0] @ pairs[:, 1])
    if not math.isfinite(log_odds):
        raise ValueError('log odds overflow')
    p = float(log_odds >= 0) if plug_in else expit(log_odds)
    counts, exposure, penalty = menu(m)
    moments = np.exp(penalty) * (p * terminal_moment(x - exposure, .5)
                                 + (1 - p) * terminal_moment(x + exposure, .5))
    return counts[moments.argmin()].copy()


def check_policy():
    # Under + and - calibration, exchange the chosen exposure. At zero
    # log odds the robust answer is to keep all four counts equal.
    for m in (4, 8, 16, 32):
        for x in np.linspace(-np.pi, np.pi, 41):
            assert np.all(choose_second(m, x, np.zeros((2, 2))) == m//4)
            a = choose_second(m, x, [[1, 2], [2, 3]])
            b = choose_second(m, x, [[1, -2], [2, -3]])
            assert a.sum() == b.sum() == m and min(a.min(), b.min()) >= 0
            assert a @ K == -b @ K
    assert np.all(choose_second(4, 1.2, [[1, .2], [1, .2]]) == 1)
    assert np.any(choose_second(4, 1.2, [[1, .2], [1, .2]], plug_in=True) != 1)
    assert np.any(choose_second(4, 1.2, [[1, 4], [1, 4]]) != 1)


def calibration(m):
    """First interval equal, second interval any legal counts, signed worlds."""
    _, exposure, penalty = menu(m)

    def moments(x):
        normal = np.sum(np.exp(-(x + 2 * np.pi * np.arange(-3, 4))**2)) / math.sqrt(np.pi)
        good = np.exp(penalty) * terminal_moment(x - exposure, .5)
        bad = np.exp(penalty) * terminal_moment(x + exposure, .5)
        j = good.argmin()
        base = terminal_moment(x, .5)
        # One-block transfer from fourth to third head.
        cost = math.exp(2/m**2)
        shift = 4 / (math.sqrt(20) * m)
        gain = base - cost * terminal_moment(x - shift, .5)
        loss = cost * terminal_moment(x + shift, .5) - base
        active = 0 < gain < loss
        gate = 0.4 * gain * (gain/loss)**0.75 if active else 0.
        return 2 * normal * np.array([base, good[j], bad[j], .7*good[j] + .3*bad[j],
                                       envelope(good, bad), base - gate,
                                       base - (.7*gain - .3*loss if active else 0.)])

    vals, err = quad_vec(moments, 0, np.pi, epsabs=1e-10, epsrel=1e-10,
                         points=np.linspace(0, np.pi, 129), limit=5000)
    assert abs(vals[0] - terminal_moment(0, 1)) < 1e-10
    assert vals[1] <= vals[4] <= vals[5] < vals[0]
    assert abs(envelope(np.array([1.]), np.array([1.])) - 1.) < 1e-14
    keys = ('equal', 'known', 'opposite', 'plug_in', 'posterior', 'one_transfer_gate', 'one_transfer_plug_in')
    return dict(blocks=m, ce=dict(zip(keys, map(float, ce(vals)))),
                quad_error_estimate=float(err))


def check_pde():
    x = np.linspace(-np.pi, np.pi, 513)
    h = 1e-4
    worst = 0.
    for tau in np.linspace(.001, .999, 11):
        a = feedback(x, tau)
        assert a.min() > .05 and np.max(abs(a.sum(axis=1) - 1)) < 1e-12
        dx = (continuous(x+h, tau) - continuous(x-h, tau)) / (2*h)
        dxx = (continuous(x+h, tau) - 2*continuous(x, tau) + continuous(x-h, tau)) / h**2
        dtau = (continuous(x, tau+h) - continuous(x, tau-h)) / (2*h)
        risk = (a*a).sum(axis=1) + .25 + 2*(a @ C)*dx + dx**2
        worst = max(worst, abs(dtau - (1 + .5*dxx - risk)).max())
    assert worst < 1e-6
    return float(worst)


def main():
    check_policy()
    grid = [solve_grid(n, m, 8192) for n in (1, 2, 4, 16, 64) for m in (4, 8, 16, 32)]
    grid.extend(solve_grid(2, m, 65536) for m in (4, 8))
    cal = [calibration(m) for m in (4, 8, 16, 32)]
    for row, ref in zip(grid[-2:], cal):
        assert row['initial'] == [row['blocks']//4]*4
        assert abs(row['ce'] - ref['ce']['known']) < 1e-7
    assert cal[0]['ce']['plug_in'] < cal[0]['ce']['equal']
    assert hold_gap(64, 32) < continuous(0, 1) - ce(terminal_moment(0, 1))
    print(json.dumps(dict(continuous_ce=float(continuous(0, 1)), open_loop_ce=float(ce(terminal_moment(0, 1))),
                          max_fd_residual=check_pde(), grid=grid, calibration=cal),
                     indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
