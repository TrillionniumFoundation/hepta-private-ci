"""Backward Euler and unrestricted Markov policy improvement, with deterministic waiting."""
from dataclasses import dataclass
from hashlib import sha256
import json
from math import exp
from pathlib import Path
import sys
import time

import numpy as np
from scipy.linalg import solve_banded

from .model import CHANNELS, ETA, D, PROBES, constants, slow_band, wall

HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Plan:
    name: str
    periods: float
    speed: float = 0.

    def reset(self, index, steps, k):
        if self.speed == 0.:
            return .20 if index < steps else .50
        return .30+self.speed*min(index, steps)*D/k

    @property
    def variation(self):
        if self.speed == 0.:
            return .30*exp(-D*self.periods)
        return self.speed*(1-exp(-D*self.periods))


PLANS = [Plan('jump_'+str(n), n) for n in (.05, 1, 5, 10)]
PLANS += [Plan('up', 5, .02), Plan('down', 5, -.02), Plan('slow', 5, .0001)]


class Grid:
    def __init__(self, channel, n):
        self.obj = channel
        self.k = n//20
        self.dt = D/self.k
        self.grid = np.linspace(-3., 1., n+1)
        self.dx = 4./n
        self.h = channel.h(self.grid)
        self.cache = {}

    def at(self, v, x):
        return np.interp(x, self.grid, v)

    def solve(self, a, stop, *, future=None, immediate=None, fixed=False):
        steady = future is None
        lam = (1. if steady else self.dt)/self.dx**2
        diagonal = (1. if steady else 1.+self.dt)+2*lam
        rhs = self.h if steady else future+self.dt*self.h
        if fixed:
            stop = self.grid <= wall(a)
        for _ in range(len(self.grid)+2):
            op = np.zeros((3, len(stop)))
            op[1] = np.where(stop, 1., diagonal)
            op[0, 1:] = np.where(stop[:-1], 0., -lam)
            op[2, :-1] = np.where(stop[1:], 0., -lam)
            # Neumann boundaries at both ends of the truncated interval.
            op[0, 1] *= 2
            op[2, -2] *= 2
            if steady:
                B = np.c_[np.where(stop, self.obj.fee, rhs), ETA*stop]
                y, z = solve_banded((1, 1), op, B).T
                factor = self.at(z, a)
                if not (0 <= factor < 1):
                    raise ArithmeticError('stationary renewal not contractive')
                value = y+z*self.at(y, a)/(1-factor)
                immediate = self.obj.fee+ETA*self.at(value, a)
            else:
                value = solve_banded((1, 1), op, np.where(stop, immediate, rhs))
            neighbors = np.empty_like(value)
            neighbors[1:-1] = value[2:]+value[:-2]
            neighbors[0], neighbors[-1] = 2*value[1], 2*value[-2]
            cont = (rhs+lam*neighbors)/diagonal
            new = stop if fixed else immediate < cont
            if fixed or np.array_equal(new, stop):
                residual = np.abs(value-np.where(new, immediate, cont)).max()
                return value, new, float(residual)
            stop = new
        raise ArithmeticError('policy iteration did not converge')

    def stationary(self, a, fixed):
        key = (a, fixed)
        if key not in self.cache:
            self.cache[key] = self.solve(a, np.ones(len(self.grid), bool), fixed=fixed)
        return self.cache[key]

    def schedule(self, plan, clock, fixed):
        steps = int(round(self.k*plan.periods))
        reset = lambda j: plan.reset(j, steps, self.k)
        tail, old, residual = self.stationary(reset(steps), fixed)
        # Ring holds enough active value functions to access j+1 and j+k.
        buffer = [tail]*(self.k+1)
        pre_stop_count = 0
        for j in range(steps-1, -1, -1):
            z = reset(j if clock == 'trigger' else j+self.k)
            right = buffer[(j+self.k) % len(buffer)]
            cost = self.obj.fee+ETA*self.at(right, z)
            ahead = buffer[(j+1) % len(buffer)]
            value, old, error = self.solve(reset(j), old, future=ahead, immediate=cost, fixed=fixed)
            residual = max(residual, error)
            pre_stop_count += int(old.any())
            buffer[j % len(buffer)] = value
        count = int(old.sum())
        contiguous = bool(np.all(old[:count]) and not np.any(old[count:]))
        midpoint = float(self.grid[count-1]+self.dx/2) if count else None
        return self.at(value, PROBES), residual, pre_stop_count, contiguous, midpoint

    def trial(self, plan, clock, short):
        initial = plan.reset(0, int(self.k*plan.periods), self.k)
        steady, _, sr = self.stationary(initial, False)
        optimal, opt_err, stop_count, contiguous, midpoint = self.schedule(plan, clock, False)
        tracked, track_err, _, _, _ = self.schedule(plan, clock, True)
        residual = max(opt_err, track_err, sr)
        benefit = self.at(steady, PROBES)-optimal
        regret = tracked-optimal
        low, high = constants(clock)
        limits = sorted([low*plan.variation, high*plan.variation])
        ceiling = (high-low)*abs(plan.variation)
        excess = max(limits[0]-benefit.min(), benefit.max()-limits[1],
                     -regret.min(), regret.max()-ceiling, 0.)
        ok = bool(contiguous and residual < 1e-8)
        finest = self.k == 80
        if finest:
            ok &= bool(excess < 2e-5)
            if plan.speed == 0.:
                ok &= bool(benefit.min() > 0.)
        extra = {}
        if plan.periods == .05:
            expected, margin = short
            error = float(abs(optimal-expected).max())
            extra = dict(exact=expected.tolist(), error=error,
                         stop_steps=stop_count, immediate_disadvantage_bound=margin)
            if clock == 'trigger':
                ok &= stop_count == 0
            if finest:
                ok &= error < .001
        if plan.name == 'slow':
            width, bound = slow_band(clock, plan.speed)
            shift = None if midpoint is None else abs(midpoint-wall(initial))
            extra = dict(width=width, quadratic_bound=bound, measured_shift=shift)
            if finest:
                ok &= bool(shift is not None and shift <= width+2*self.dx and
                           regret.max() <= bound+2e-5)
        return dict(plan=plan.name, channel=self.obj.label, clock=clock, n=self.k*20,
                    substeps=self.k, wall=midpoint, wall_frozen=wall(initial),
                    contiguous=contiguous, residual=residual, optimal=optimal.tolist(),
                    benefit=benefit.tolist(), regret=regret.tolist(), limits=limits,
                    ceiling=ceiling, violation=float(excess), extra=extra, passed=ok)


def run():
    pin = HERE/'MANIFEST.json'
    for name, digest in json.loads(pin.read_text())['sources'].items():
        if sha256((HERE.parent/name).read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    rows = []
    for channel in CHANNELS:
        exact = {clock: channel.short_switch(clock) for clock in ('trigger', 'release')}
        for n in (400, 800, 1600):
            grid = Grid(channel, n)
            for plan in PLANS:
                for clock in exact:
                    rows.append(grid.trial(plan, clock, exact[clock]))
    return dict(manifest=sha256(pin.read_bytes()).hexdigest(), d=D, eta=ETA,
                probes=PROBES.tolist(), rows=rows, passed=all(r['passed'] for r in rows))


if __name__ == '__main__':
    start = time.perf_counter()
    target = HERE/(sys.argv[1] if len(sys.argv) > 1 else 'RESULT.json')
    if target.parent != HERE:
        raise ValueError('local output only')
    result = run()
    result['seconds'] = time.perf_counter()-start
    with target.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(result['passed'], len(result['rows']), result['seconds'])
    if not result['passed']:
        raise SystemExit(1)

