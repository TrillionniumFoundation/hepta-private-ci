"""Synthetic score paths only. No roster, labels, protocol calls, or rewards."""
from hashlib import sha256
from math import lcm, log
import json
import numpy as np
from plan import B, Q, SLOTS, LEVEL, PEOPLE, scenarios

REPS = 4096
CHUNK = 32
MODELS = {'flow_0', 'flow_1', 'block_1', 'flow_4', 'block_4', 'flow_8', 'block_8',
          'entry_A', 'eighth', 'discord_10', 'discord_20', 'discord_50', 'discord_100',
          'discord_net05', 'wide_50', 'wide_100', 'wide_125', 'null'}


def accumulate(units, den, start, previous):
    """Batch of ordered integer scores divided by den. One column per path."""
    count = np.arange(start, start+len(units), dtype='int64')[:, None]
    grid = np.array([1 << (int(k)+1).bit_length() for k in count[:, 0]], dtype='int64')[:, None]
    total = np.empty((len(units)+1, len(previous)), dtype='int64')
    total[0] = previous
    total[1:] = units
    np.cumsum(total, axis=0, out=total)
    idx = (grid*total[:-1]) // (2*den*np.maximum(1, count))
    stake = np.minimum(grid//2, np.maximum(0, idx)) / grid
    return total[-1].copy(), np.log1p(stake*(units/den)).sum(axis=0)


def run(model, common=False):
    if common:
        assert model.label == 'block_1'
        # One shared uniform quantile for all four outcomes in each block.
        law = {-4: 8, -1: 2, 0: 40, 1: 48, 4: 2}
        dist = {(Q(y, 4)-model.fee)/B: Q(mass, 100) for y, mass in law.items()}
        assert sum(x*p for x, p in dist.items()) == model.mean/B
    else:
        dist = model.proxy()
    keys = sorted(dist)
    den = lcm(*(x.denominator for x in keys))
    span = lcm(*(p.denominator for p in dist.values()))
    assert den <= 10_000 and span <= 2**31
    scores = np.array([int(s*den) for s in keys], dtype='int64')
    cdf = np.cumsum([int(dist[s]*span) for s in keys], dtype='int64')
    name = 'coupled' if common else model.label
    seed = sha256(('R15/prospective/1/'+name).encode()).digest()
    gen = np.random.Generator(np.random.PCG64(int.from_bytes(seed, 'big')))
    fixed = np.log1p(scores[:, None] / den * 2.**(-np.arange(1, 8)))
    counts = np.zeros((len(scores), REPS), dtype='int64')
    prev = np.zeros(REPS, dtype='int64')
    adaptive = np.zeros(REPS)
    observation = []
    i = 0
    nodes = {x//len(model.strata) for x in PEOPLE} | {SLOTS}
    if model.label == 'block_1':
        nodes.add(730)
    if model.label == 'flow_1':
        nodes.add(3038)
    for n in sorted(nodes):
        while i < n:
            size = min(n-i, CHUNK)
            draw = gen.integers(0, span, size=(size, REPS), dtype='int64')
            code = np.searchsorted(cdf, draw, side='right')
            for j in range(len(scores)):
                counts[j] += (code == j).sum(axis=0)
            prev, step = accumulate(scores[code], den, i, prev)
            adaptive += step
            i += size
        assert np.all(prev == scores @ counts)
        log_fixed = np.logaddexp.reduce(fixed.T @ counts, axis=0)
        log_full = np.logaddexp(log_fixed, adaptive)
        cut = log(8*LEVEL)
        assert min(np.min(abs(z-cut)) for z in (log_full, log_fixed)) > 1e-8
        hit = int((log_full >= cut).sum())
        floor = int((log_fixed >= cut).sum())
        assert floor <= hit
        observation.append([n, hit, floor])
    return observation


def main():
    series = {m.label: run(m) for m in scenarios() if m.label in MODELS}
    series['coupled'] = run(next(m for m in scenarios() if m.label == 'block_1'), common=True)
    return dict(columns=['clusters', 'hits', 'fixed_seven_suffice'], replicas=REPS,
                series=series)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    print(json.dumps(main(), sort_keys=True, separators=(',', ':')))
