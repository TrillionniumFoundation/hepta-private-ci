"""Interval and unrestricted discrete checks of a single schedule splitting the two actions."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import mpmath as mp
import numpy as np

from .audit import Grid
from .model import CHANNELS, ETA

HERE = Path(__file__).resolve().parent


def certificate():
    iv = mp.iv
    iv.dps = 35
    f = iv.mpf
    exp, log = iv.exp, iv.log
    half, T = f('.5'), f('.053')
    eta = f('1.5')/(exp(half)+half/exp(1))
    center = iv.mpc('1.94', '7.43')
    z = iv.mpc(f(['1.92', '1.96']), f(['7.41', '7.45']))
    gain = 1-eta/exp(1)
    rad = f('.02')
    remainder = eta*exp(center.real+rad)*rad**2/2
    margin = rad*abs(gain-eta*exp(center))-abs(1+gain*center-eta*exp(center))-remainder
    root_ok = bool(margin > 0 and (abs(center)+rad)*(abs(center+1)+rad) < 62)
    def y(x):
        return -log((exp(1-x)+exp(x-1))/2)
    beta = y(half)-1
    initial = y(f('.2'))
    rows = []
    for C, eps in [(f('.25'), f('0')), (f('2'), f('.008'))]:
        def terms(t):
            main = exp(t/2)
            extra = eps*exp(z*t)
            return C-main+extra.real, -half*main+(z*extra).real
        u, uy = terms(beta)
        M = u+uy
        immediate = C*(1-eta)+eta*(terms(initial)[0]+uy*exp(beta-initial))
        critical = -log(1-(immediate-M)/(C-M))
        slack = C-immediate-(immediate-M)/(exp(T)-1)
        wait = immediate-M-(C-M)*(1-exp(-T))
        if len(rows) == 0:
            lower = None
            ok = bool(critical > f('.056') and wait > f('.002'))
        else:
            lower = slack-f('1.565')*exp(y(-10)/2)-2*immediate/400
            ok = bool(critical < f('.052') and lower > f('.01'))
        rows.append(dict(post_stop=str(M), trigger_now=str(immediate), critical=str(critical),
                         wait_advantage=str(wait), stop_slack=str(lower), passed=ok))
    return dict(rouche_margin=str(margin), rows=rows,
                passed=bool(root_ok and all(row['passed'] for row in rows)))


def check(channel, n):
    ticks = n//16
    g = Grid(channel, n)
    g.grid = np.linspace(-31., 1., n+1)
    g.dx = 32./n
    g.h = channel.h(g.grid)
    g.dt = .053/ticks
    M = channel.fee+ETA*channel.frozen(.2, .5)
    post = channel.frozen(-30., .5)
    crit = -np.log(1-(M-post)/(channel.C-post))
    value = channel.frozen(g.grid, .5)
    left, mid = np.searchsorted(g.grid, [-30., 0.])
    stop = np.zeros(len(value), bool)
    peak = 0.
    active_steps = 0
    for _ in range(ticks):
        value, stop, error = g.solve(.2, stop, future=value, immediate=M)
        peak = max(peak, error)
        active_steps += int(stop.any())
    boundary = None
    if stop.any():
        boundary = float(g.grid[np.where(stop)[0][-1]]+g.dx/2)
    ok = active_steps == 0 if channel.eps == 0 else stop[left] and not stop[mid]
    return dict(channel=channel.label, n=n, ticks=ticks, critical=float(crit),
                stop_steps=active_steps, rightmost=boundary, stop_left=bool(stop[left]),
                stop_zero=bool(stop[mid]), wait_gains=[float(M-value[v]) for v in (left, mid)],
                residual=peak, passed=bool(ok and peak < 1e-8))


def run():
    pin = HERE/'SPLIT_MANIFEST.json'
    for name, digest in json.loads(pin.read_text())['sources'].items():
        if sha256((HERE.parent/name).read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    cert = certificate()
    rows = [check(ch, n) for ch in CHANNELS for n in (1600, 3200, 6400)]
    return dict(manifest=sha256(pin.read_bytes()).hexdigest(), certificate=cert,
                rows=rows, passed=bool(cert['passed'] and all(a['passed'] for a in rows)))


if __name__ == '__main__':
    start = time.perf_counter()
    target = HERE/(sys.argv[1] if len(sys.argv) > 1 else 'SPLIT_RESULT.json')
    if target.parent != HERE:
        raise ValueError('local output only')
    result = run()
    result['seconds'] = time.perf_counter()-start
    with target.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(result['passed'], len(result['rows']), result['seconds'])
    if not result['passed']:
        raise SystemExit(1)

