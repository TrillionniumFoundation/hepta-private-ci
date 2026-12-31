"""Rebuild both layers using the frozen full financial kernel and SciPy."""
import argparse
from hashlib import sha256
import json
from math import exp, fsum, log, tanh
from pathlib import Path
from struct import unpack
from types import ModuleType

from route_shift import HERE, SOURCE, UNIT, model, number, require
from route_pair_field import PRIOR_EDIT, Window
from route_robust_field import DUAL_EDIT, Window as Compensated

SEED = '2bfbb4068c46f23629c73a22b2a0e1d7d780bdcd'
PROTOCOL = 'c05d62e444d330b4b966cc85e95240096a0b023a'
FINANCIAL = '1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6'
NETWORK = '7abc3efaac89f36c60213bca7476bba758da236fd7b7f0e56c5957ed8772150f'
NAMES = ['original', 'shift', 'pair', 'robust']
TOL = 1.e-12
_, _, _, DREF, XREF, _, _, _ = unpack('<8d', DUAL_EDIT)


def source_hx(path):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == FINANCIAL, 'frozen financial kernel required')
    hx = ModuleType('frozen_full_hx')
    hx.__file__ = str(path)
    exec(compile(raw, str(path), 'exec'), hx.__dict__)
    return hx


def mean_values(mid):
    return [(lo+hi)/(2*UNIT) for lo, hi in mid]


def physical(x, d):
    return mean_values(model(*map(number, [x, .85, d, .8, .2, 1.2])))


def projector(hx):
    refs = float(hx.evaluate(hx.BASE.copy(), .3, coordinate='log_distance')[0][0])

    def layer(u, shift):
        asset = refs*exp(shift)*exp(.08*tanh(u))
        result, _ = hx.evaluate(hx.BASE.copy(), asset, coordinate='asset', mode='float64')
        b, e, hit, risk, _ = map(float, result)
        require(asset > b > 0 and e >= 0 and 0 <= hit <= 1 and 0 <= risk <= 1, 'kernel')
        call = e/(e+b)
        return dict(asset=asset, boundary=b, x=log(asset/b), d=(call-risk)/2-.1,
                    equity=e, call=call, hit=hit, risk=risk)

    def forward(u):
        lo = layer(u, .45)
        m, j = physical(lo['x'], lo['d'])
        signal = .6*u+(.4*m+.25*j+.2*lo['x'])-.35
        return dict(u=u, lower=lo, upper=layer(signal, .50), M=m, J=j, signal=signal)

    return forward


def errors(p, r):
    lower, upper = r['contexts']
    return [p['lower']['x']-lower['parameters'][0], p['lower']['d']-lower['parameters'][2],
            p['M']-lower['renewal']['outputs']['m'], p['J']-lower['renewal']['outputs']['j'],
            p['upper']['x']-upper['parameters'][0], p['upper']['d']-upper['parameters'][2]]


def cost(a, b):
    return fsum((x-y)**2 for x, y in zip(a, b))/2


def evaluate(p, center):
    x, d, u = p['upper']['x'], p['upper']['d'], p['u']
    target = [.43, .16] if center else [.43+.1*(u-.2), .16+.05*(u-.2)]
    orig = physical(x, d)
    results = []
    for name in NAMES:
        if name == 'original':
            a, mu, value = .85, d, orig
        elif name == 'robust':
            y = Compensated().predict(x, d)
            a, mu, value = y['a'], y['mu'], mean_values(y['value'])
        else:
            w = Window(PRIOR_EDIT, 'constant') if name == 'shift' else Window()
            a = unpack('<4d', w.field)[0]
            y = w.predict(x, d)
            mu, value = y['mu'], mean_values(y['value'])
        row = dict(name=name, a=a, mu=mu, value=value, loss=cost(value, target),
                   distortion=cost(value, orig))
        if center:
            row['pass'] = [abs(q-y) <= 1.e-10 for q, y in zip(value, target)]
        results.append(row)
    group = 'center' if center else 'left' if u < -.6 else 'right' if u > .8 else 'inside'
    p.update(models=results, target=target, group=group)
    if center:
        v = [x-XREF, d-DREF]
        p.update(offset=v, inBox=max(map(abs, v)) <= 1.e-8)
    return p


def summary(rows):
    out = []
    for i, name in enumerate(NAMES):
        n = len(rows)
        values = [r['models'][i] for r in rows]
        change = [r['models'][3]['loss']-r['models'][i]['loss'] for r in rows]
        wins = sum(x < -TOL for x in change)
        losses = sum(x > TOL for x in change)
        c = dict(wins=wins, losses=losses, unresolved=n-wins-losses)
        line = dict(name=name, count=n, rejections=0, robustComparison=c)
        for key in ('loss', 'distortion'):
            a = [v[key] for v in values]
            line[key] = line['valid'+key.title()] = dict(mean=fsum(a)/n, max=max(a))
        out.append(line)
    return out


def compare(ref, other, label='summary'):
    if isinstance(other, dict):
        require(ref.keys() == other.keys(), label)
        for key, v in other.items():
            compare(ref[key], v, key)
    elif isinstance(other, list):
        require(len(ref) == len(other), label)
        for u, v in zip(ref, other):
            compare(u, v, label)
    elif type(other) is float:
        bound = 1.e-9 if label in ('asset', 'boundary', 'equity') else TOL
        require(abs(ref-other) <= bound, (label, ref, other))
    else:
        require(other == ref, (label, ref, other))


def verify(saved, source, hx):
    require(saved['schema'] == 'hepta.hcsn.compensation-panel.v1' and saved['seal'] == SEED
            and saved['protocol'] == PROTOCOL and saved['source'] == SOURCE and saved['tol'] == TOL
            and saved['financial'] == FINANCIAL and saved['network'] == NETWORK
            and saved['base'] == hx.BASE.tolist(), 'header')
    forward = projector(hx)
    prior = []
    for v in [source['baseline_before']]+source['controls_before']:
        p = forward(v['input'])
        diff = errors(p, v)
        require(max(map(abs, diff)) <= 1.e-10, 'historical projection')
        prior.append(dict(u=v['input'], errors=diff))
    compare(saved['prior'], prior)
    inputs = [-1+(i+(b+.5)/256)/8 for i, b in enumerate(bytes.fromhex(SEED)[:16])]
    require(not set(inputs).intersection(k['u'] for k in prior), 'collision')
    rows = [evaluate(forward(t), False) for t in inputs]
    pressure = [evaluate(forward(.2+e), True) for e in (-1.e-7, 0., 1.e-7)]
    compare(saved['rows'], rows)
    compare(saved['pressure'], pressure)
    stats = dict(all=summary(rows))
    for group in ('left', 'inside', 'right'):
        stats[group] = summary([r for r in rows if r['group'] == group])
    compare(saved['summaries'], stats)
    pair, robust = stats['all'][2:]
    delta = robust['loss']['mean']-pair['loss']['mean']
    gate = robust['rejections'] == 0 and delta < -TOL
    require(abs(saved['delta']-delta) <= TOL and saved['pass'] == gate, 'panel decision')
    return dict(verified=True, full_HX=True, inputs=len(rows), prior=len(prior),
                delta=delta, robust_vs_pair=pair['robustComparison'],
                robust_center_passes=sum(all(t['models'][3]['pass']) for t in pressure),
                panel_pass=gate)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', type=Path, default=HERE/'route_extend.json')
    parser.add_argument('--source', type=Path,
                        default=HERE.parent/'window_task_edit_20261230_r3/RESULTS.json')
    parser.add_argument('--hx', type=Path, default=HERE.parent/
                        'calibrated_operator_r11_20261031/numerics/kernel.py')
    args = parser.parse_args()
    raw = args.source.read_bytes()
    require(sha256(raw).hexdigest() == SOURCE, 'source digest')
    result = verify(json.loads(args.check.read_text(encoding='utf-8-sig')), json.loads(raw),
                    source_hx(args.hx))
    print(json.dumps(result))
