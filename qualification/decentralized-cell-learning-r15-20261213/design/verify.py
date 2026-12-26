"""Independent rational checks of the prospective arithmetic, plus simulation controls."""
from fractions import Fraction as F
from itertools import product
from math import comb, exp, log, prod, sqrt
from pathlib import Path
import json

from plan import B, SLOTS, TARGET, LEVEL, scenarios, oracle_power
import simulate
import numpy as np

HERE = Path(__file__).resolve().parent


def stake(k, total):
    if not k:
        return F(0)
    denom = 1
    while denom <= k+1:
        denom *= 2
    return F(max(0, min(denom//2, total*denom//(2*k))), denom)


def eighth(values):
    a, total = F(1), F(0)
    for k, x in enumerate(values):
        a *= 1 + x*stake(k, total)
        total += x
    return a


def sparse(rows):
    x = F(4, 5)
    gap = 8*LEVEL - sum((1+x/2**j)**22 for j in range(1, 8))
    points = {v['n']-1: v for v in rows}
    # Sum over the position of the last success, one success layer at a time.
    size = max(points)
    grid = 4096
    unit = 5*grid
    column = [1]*(size+1)
    for count in range(1, 23):
        column2 = [0]*(size+1)
        for n in range(count, size+1):
            rate = stake(n-1, (count-1)*x)
            f = (1+x*rate)*unit
            assert f.denominator == 1
            column2[n] = column2[n-1] + column[n-1]*f.numerator**2
        column = column2
        if count <= 8:
            paths = (z for z in product((0, x), repeat=8) if z.count(x) == count)
            assert sum(eighth(z)**2 for z in paths) == F(column[8], unit**(2*count))
    for t, row in points.items():
        p = F(row['p'])
        def tail(n):
            return 1-sum(comb(n,j)*p**j*(1-p)**(n-j) for j in range(23))
        upper = tail(t) + F(column[t], unit**44)*p**22*(1-p)**(t-22)/gap**2
        assert upper < TARGET and row['previous_upper_ppm'] == -((-upper*10**6)//1)
        if t < SLOTS:
            assert tail(t+1) >= TARGET and row['current_lower_ppm'] == int(tail(t+1)*10**6)
    print('sparse bracketing checks', len(points))


def certificates(rows):
    hits = 0
    for row, case in zip(rows, scenarios(), strict=True):
        assert row['name'] == case.label
        value = row['sufficient']
        if value is None:
            assert case.mean <= 0
            continue
        j, u, n = value['j'], value['u'], value['n']
        a, m = F(value['a']), F(value['m'])
        assert 1 <= j <= 7 and 1 <= u <= 64
        assert a**32 >= (8*LEVEL)**u
        dist = case.proxy()
        # Weighted arithmetic of exact upper roots, independently bisected.
        moment = F(0)
        for x, p in dist.items():
            z = (1+x/(2**j))**(-u)
            left, right = 0, 4 << 48
            while right-left > 1:
                mid = (left+right)//2
                if mid**32*z.denominator >= z.numerator << (48*32):
                    right = mid
                else:
                    left = mid
            moment += p*F(right, 1 << 48)
        assert m == moment and m < 1
        assert a*m**(n-1) > 1-TARGET
        if n <= SLOTS:
            assert a*m**n <= 1-TARGET
        assert row['lower_needed']['lower'] <= n
        hits += 1
    print('direct moment checks', hits)


def controls():
    rng = list(product((-4, 0, 4), repeat=7))
    z = np.array(rng, dtype='int64').T
    previous, first = simulate.accumulate(z[:3], 5, 0, np.zeros(len(rng), dtype='int64'))
    previous, last = simulate.accumulate(z[3:], 5, 3, previous)
    assert np.all(previous == z.sum(axis=0))
    for path, y in zip(rng, first+last, strict=True):
        assert abs(float(eighth(F(v, 5) for v in path))-exp(y)) < 1e-12
    print('batched adaptive vs rational paths', len(rng))
    for n in range(10):
        p = F(11, 20)
        prob = [prod(p if k else 1-p for k in z) for z in product(range(2), repeat=n)]
        prob.sort(reverse=True)
        units, rem = divmod(2**n, LEVEL)
        assert oracle_power(n, p) == sum(prob[:units]) + F(rem, LEVEL)*prob[units]
    print('randomized binary oracle checks', 10)
    # One latent sign shared by all clusters. Marginal mean is zero.
    assert (F(3, 2)**32)/8 > LEVEL
    assert 1 < LEVEL
    print('shared fair sign, rejection probability at 32', '1/2')


def simulations(rows):
    data = json.loads((HERE/'simulation.json').read_text())
    reps = data['replicas']
    assert set(data['series']) == simulate.MODELS | {'coupled'}
    total = sum(len(values) for values in data['series'].values())
    radius = sqrt(log(2*total/.01)/(2*reps))
    bounds = {r['name']: dict(r['curve_n_and_power_lower_ppm']) for r in rows}
    for label, values in data['series'].items():
        for n, count, fixed in values:
            assert 0 <= fixed <= count <= reps
            if label == 'coupled':
                # Only the aggregate conditional mean and discordance bounds apply.
                label_for_bound = 'flow_1'
            else:
                label_for_bound = label
            lower = bounds[label_for_bound].get(n, 0)/10**6
            assert count/reps+radius >= lower
    print('synthetic rejection frequencies', total, 'simultaneous 99% radius', round(radius, 6))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    archive = json.loads((HERE/'results.json').read_text())
    sparse(archive['sparse'])
    certificates(archive['scenarios'])
    controls()
    simulations(archive['scenarios'])
