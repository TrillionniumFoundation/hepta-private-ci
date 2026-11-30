"""Conditional bridge propagation, spatial refinement, and within-frame time conditioning."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.special import ndtr

H = .25
SIGMA, NU, RHO = .23, .2, .25
C = RHO * SIGMA - NU
IDIO = SIGMA * np.sqrt(1 - RHO**2)
VAR = C*C + IDIO*IDIO
DRIFT = .08 - .02 - .015 + (NU**2 - SIGMA**2)/2
RESET = .25
BASE = np.array([.04, .12, RESET, .45, .8])
CONTROLS = np.linspace(-2, 2, 65)


def nodes(dx):
    return np.unique(np.round(np.r_[np.arange(dx/2, 4.5, dx), RESET], 10))


def kernel(x, z):
    edges = np.r_[0., (x[1:] + x[:-1])/2, np.inf]
    m = x[:, None] + DRIFT*H + C*np.sqrt(H)*z
    rate = 2*x[:, None]/(VAR*H)
    sd = IDIO*np.sqrt(H)
    def intervals(mean):
        l = (edges[None, :-1] - mean)/sd
        u = (edges[None, 1:] - mean)/sd
        return np.where(l >= 0, ndtr(-l) - ndtr(-u), ndtr(u) - ndtr(l))
    reflected = np.exp(-rate*m + .5*(rate*sd)**2)
    k = np.zeros((len(x)+1, len(x)+1))
    k[:-1, :-1] = intervals(m) - reflected*intervals(m-rate*sd**2)
    k[:-1, -1:] = ndtr(-m/sd) + reflected*ndtr((m-rate*sd**2)/sd)
    k[-1, np.flatnonzero(x == RESET)[0]] = 1.
    assert k.min() > -1e-12 and np.max(abs(k.sum(axis=1)-1)) < 2e-12
    return k


def interpolation(z):
    loc = (z + 2)*16
    i = np.clip(np.floor(loc).astype(int), 0, 63)
    return i, loc-i


def run_grid(x, zs, interpolate=False):
    mass = np.zeros(len(x)+1)
    mass[np.flatnonzero(x == RESET)[0]] = 1.
    events, top, above = [], [], []
    for z in zs:
        if interpolate:
            i, w = interpolation(z)
            k = (1-w)*kernel(x, CONTROLS[i]) + w*kernel(x, CONTROLS[i+1])
        else:
            k = kernel(x, z)
        mass = mass @ k
        events.append(float(mass[-1]))
        top.append(float(mass[-2]))
        above.append(float(mass[:-1][x > .625].sum()))
    return dict(by_frame=events, cumulative=sum(events), resets=sum(events[:-1]),
                terminal_pending=events[-1], top_node=top, mass_nodes_above_0625=above)


def advance(x, z, dt, rng):
    # Condition on the observed wall endpoint. Given both endpoints, residual bridges
    # of the two drivers contribute their full relative variance to intra-frame crossing.
    y = x + DRIFT*dt + C*np.sqrt(dt)*z + IDIO*np.sqrt(dt)*rng.standard_normal(len(x))
    p = np.exp(-2*x*np.maximum(y, 0)/(VAR*dt))
    return y, (rng.random(len(x)) < p)


def mc_batch(zs, mode, n, rng):
    x = np.full(n, RESET)
    held = np.zeros(n, bool)
    event, tail, far = [], [], []
    for z in zs:
        if mode == 'full':
            y, cross = advance(x, z, H, rng)
        else:
            # Z1+Z2=sqrt(2)*Z; the orthogonal fluctuation is N(0,1).
            noise = rng.standard_normal(n) if mode == 'hidden_midpoint' else 0.
            z1, z2 = (z+noise)/np.sqrt(2), (z-noise)/np.sqrt(2)
            mid, hit1 = advance(x, z1, H/2, rng)
            y, hit2 = advance(np.maximum(mid, 0), z2, H/2, rng)
            cross = hit1 | hit2
        fired = ~held & cross
        # Both currently held and newly absorbed slots contain the reset placeholder;
        # the held flag alone decides which samples may fire on the next frame.
        x = np.where(held | fired, RESET, y)
        held = fired
        event.append(held.mean())
        tail.append(((~held) & (x > .625)).mean())
        far.append(((~held) & (x > 4.5)).mean())
    return np.array([event, tail, far])


def replicate(zs, mode, seed, n=8192, batches=16):
    raw = np.stack([mc_batch(zs, mode, n, np.random.default_rng(s))
                    for s in np.random.SeedSequence(seed).spawn(batches)])
    fire, tail, far = raw[:, 0], raw[:, 1], raw[:, 2]
    def avg(a): return np.mean(a, axis=0).tolist()
    def se(a): return (np.std(a, axis=0, ddof=1)/np.sqrt(batches)).tolist()
    return dict(by_frame=avg(fire), by_frame_se=se(fire), cumulative=avg(fire.sum(1)),
                cumulative_se=se(fire.sum(1)), resets=avg(fire[:, :-1].sum(1)),
                resets_se=se(fire[:, :-1].sum(1)), tail_above_0625=avg(tail),
                terminal_far_above_45=avg(far[:, -1]), max_far_above_45=float(far.mean(0).max()))


def uniform_tail_bounds(level, frames=16):
    # Union bound over the last reset. For each possible age the no-hit constraint
    # can be dropped and the unabsorbed endpoint is a Gaussian. Control -2 gives
    # the largest attainable mean since C<0. Bounds below concern the continuum.
    age = np.arange(1, frames+1)
    mean = RESET + age*(DRIFT*H + 2*abs(C)*np.sqrt(H))
    sd = IDIO*np.sqrt(H*age)
    tail = ndtr((mean-level)/sd)
    exp_tail = np.exp(mean + .5*sd**2)*ndtr((mean+sd**2-level)/sd)
    return dict(level=level, terminal_active_tail=float(tail.sum()),
                some_frame_active_tail=float(np.dot(frames+1-age, tail)),
                terminal_active_exp_margin_tail=float(exp_tail.sum()))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--table', type=Path, required=True)
    args = p.parse_args()
    bank = json.loads(args.table.read_text())
    compat = max(float(np.abs(kernel(BASE, z)-np.asarray(k)).max())
                 for z, k in zip(CONTROLS, bank['table']))
    assert compat < 1e-12
    controls = dict(zero=np.zeros(16), down=-2*np.ones(16), up=2*np.ones(16),
                    down_up=np.repeat([-2., 2.], 8), up_down=np.repeat([2., -2.], 8),
                    alternating=np.tile([-1.5, 1.5], 8),
                    offgrid=np.random.default_rng(81306).uniform(-2, 2, 16))
    grids = dict(five=BASE, expanded=np.r_[BASE, np.arange(1.15, 4.5, .35)],
                 dx100=nodes(.1), dx050=nodes(.05), dx025=nodes(.025))
    records = {}
    for j, (name, zs) in enumerate(controls.items()):
        g = {label: run_grid(x, zs) for label, x in grids.items()}
        g['five_linear'] = run_grid(BASE, zs, True)
        mc = {m: replicate(zs, m, 8130600+100*j+i) for i, m in
              enumerate(('full', 'hidden_midpoint', 'pinned_midpoint'))}
        records[name] = dict(z=zs.tolist(), grid=g, mc=mc)
    out = dict(pinned_table_error=compat, simulations_per_arm=131072,
               independent_batches=16, step=H, grids={k:v.tolist() for k,v in grids.items()},
               tail_bounds=[uniform_tail_bounds(l) for l in (4.4, 4.45, 4.475, 4.5)],
               cases=records)
    args.output.write_text(json.dumps(out, separators=(',', ':'), allow_nan=False)+'\n')
    for k,v in records.items():
        print(k, [(j,round(v['grid'][j]['cumulative'],5)) for j in grids],
              [(j,round(w['cumulative'],5),round(w['cumulative_se'],5)) for j,w in v['mc'].items()])


if __name__ == '__main__':
    main()
