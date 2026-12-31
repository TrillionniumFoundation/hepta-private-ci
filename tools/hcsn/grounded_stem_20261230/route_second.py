"""Independently project both batches through the original He–Xiong kernel."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import fsum
from pathlib import Path

from route_shift import HERE, SOURCE, require
from route_robust import Q, DREF
from route_robust_field import DUAL_EDIT, Window as Rational
from route_compact_field import Window as Compact, OPERATOR
from route_extend import (NAMES, SEED, TOL, compare, cost, errors, evaluate, mean_values,
                          projector, source_hx)

SEAL = '388824f28694cba2f5591b4aa7177259132c757c'
PROTOCOL = '8180af436724336a4e3561a940ff030883657031'
MODELS = NAMES+['xonly', 'compact']


def row(forward, u, stress=False):
    p = evaluate(forward(u), False)
    x, d = p['upper']['x'], p['upper']['d']
    models = p['models']
    inside = abs(Fraction(d)-Fraction(DREF)) < Fraction(Q)
    for name, w in [('xonly', Rational(DUAL_EDIT, True, False)), ('compact', Compact())]:
        z = w.predict(x, d)
        y = mean_values(z['value'])
        models.append(dict(name=name, a=z['a'], mu=z['mu'], value=y,
                           loss=cost(y, p['target']), distortion=cost(y, models[0]['value'])))
    if not inside:
        require(all(models[4][k] == models[5][k] for k in ('a', 'mu', 'value')), 'exterior')
    for result in models:
        v = result['value']
        result['pairDistortion'] = cost(v, models[2]['value'])
        if stress:
            result['fixed'] = cost(v, [.43, .16])
            result['fixedPass'] = [abs(a-b) <= 1.e-10 for a, b in zip(v, [.43, .16])]
    return dict(u=u, x=x, d=d, insideSupport=inside, group=p['group'],
                target=p['target'], models=models)


def summary(rows):
    def moments(seq, key):
        vals = [r[key] for r in seq]
        return dict(mean=fsum(vals)/len(vals), max=max(vals)) if vals else None

    out = []
    for i, name in enumerate(MODELS):
        values = [line['models'][i] for line in rows]
        diff = [line['models'][5]['loss']-line['models'][i]['loss'] for line in rows]
        wins = sum(v < -TOL for v in diff)
        losses = sum(v > TOL for v in diff)
        n = len(rows)
        out.append(dict(name=name, count=n, rejections=0, loss=moments(values, 'loss'),
                        validLoss=moments(values, 'loss'),
                        distortion=moments(values, 'distortion'),
                        pairDistortion=moments(values, 'pairDistortion'),
                        compactComparison=dict(wins=wins, losses=losses, unresolved=n-wins-losses)))
    return out


def panel(forward, seal, shift):
    us = [-1+(i+(b+shift)/256)/8 for i, b in enumerate(bytes.fromhex(seal)[:16])]
    rows = [row(forward, u) for u in us]
    summaries = dict(all=summary(rows))
    for key in ('inside', 'left', 'right'):
        summaries[key] = summary([r for r in rows if r['group'] == key])
    s = summaries['all']
    deltas = [s[5]['loss']['mean']-s[i]['loss']['mean'] for i in (2, 3, 4)]
    return dict(seal=seal, rows=rows, summaries=summaries, deltas=deltas,
                support=sum(r['insideSupport'] for r in rows))


def verify(saved, source, hx):
    require(saved['schema'] == 'hepta.hcsn.compact-panel.v1' and
            saved['protocol'] == PROTOCOL and saved['operator'] == OPERATOR and
            saved['source'] == SOURCE and saved['tol'] == TOL, 'header')
    forward = projector(hx)
    prior = []
    for v in [source['baseline_before']]+source['controls_before']:
        p = forward(v['input'])
        e = errors(p, v)
        require(max(map(abs, e)) <= 1.e-10, 'old projection')
        prior.append(dict(u=v['input'], errors=e))
    compare(saved['prior'], prior)
    old = panel(forward, SEED, .5)
    fresh = panel(forward, SEAL, .25)
    require(len({r['u'] for r in old['rows']+fresh['rows']+prior}) == 37 and
            all(Fraction(r['u']).denominator == 8192 for r in fresh['rows']), 'disjoint')
    pressure = [row(forward, .2+e, True) for e in (-1.e-3, -1.e-7, 1.e-7, 1.e-3)]
    for key, result in [('fresh', fresh), ('old', old), ('pressure', pressure)]:
        compare(saved[key], result)
    group = fresh['summaries']['all']
    gate = group[5]['rejections'] == 0 and all(d < -TOL for d in fresh['deltas'][:2])
    require(gate == saved['pass'], 'panel gate')
    return dict(verified=True, full_HX=True, panel_pass=gate,
                fresh_vs_pair=group[2]['compactComparison'], deltas=fresh['deltas'],
                support_counts=[old['support'], fresh['support']],
                pressure_inside=sum(r['insideSupport'] for r in pressure),
                fixed_hits=sum(all(t['models'][5]['fixedPass']) for t in pressure),
                curve_worse_than_pair=sum(t['models'][5]['loss'] >
                                          t['models'][2]['loss']+TOL for t in pressure))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', type=Path, default=HERE/'route_second.json')
    parser.add_argument('--source', type=Path,
                        default=HERE.parent/'window_task_edit_20261230_r3/RESULTS.json')
    parser.add_argument('--hx', type=Path, default=HERE.parent/
                        'calibrated_operator_r11_20261031/numerics/kernel.py')
    args = parser.parse_args()
    raw = args.source.read_bytes()
    require(sha256(raw).hexdigest() == SOURCE, 'source digest')
    print(json.dumps(verify(json.loads(args.check.read_text(encoding='utf-8-sig')),
                            json.loads(raw), source_hx(args.hx))))
