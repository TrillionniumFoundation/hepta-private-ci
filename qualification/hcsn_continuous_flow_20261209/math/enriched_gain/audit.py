"""Independent saved-data checks using Decimal. No model or optimizer imports."""
import argparse
from decimal import Decimal as D, getcontext
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import math

getcontext().prec = 80
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DIGEST = 'a6009ebe90c4d1f0ad216924efb98db118776062c49b8f6b5db84480622b34c9'
MANIFEST = 'aa72612cdb7573a021f7a5a7351ba7a9fe6d7b4ccbca596ab8115facdc15f271'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
dot = lambda x, y: sum(i*j for i, j in zip(x, y, strict=True))
mul = lambda A, b: [dot(row, b) for row in A]
transpose = lambda A: list(zip(*A))
lin = lambda x, c, y: [i+c*j for i, j in zip(x, y, strict=True)]
inf = lambda x: max(map(abs, x))
records = {}


def bound(key, value, limit=1e-9):
    error = abs(float(value))
    if not math.isfinite(error) or error > limit:
        raise ArithmeticError((key, error, limit))
    records[key] = max(error, records.get(key, 0.))


def linear_solve(A, b):
    rows = [[*r, y] for r, y in zip(A, b)]
    for j in range(len(b)):
        k = max(range(j, len(b)), key=lambda k: abs(rows[k][j]))
        rows[j], rows[k] = rows[k], rows[j]
        rows[j] = [x/rows[j][j] for x in rows[j]]
        for i in range(len(b)):
            if i != j:
                rows[i] = lin(rows[i], -rows[i][j], rows[j])
    return [row[-1] for row in rows]


def theoretical_basis(pair, arm):
    t = D(pair[0])
    sig, nu = D('.23'), D('.03355')
    gap = 1+t/2
    def transform(k):
        beta = D('1.5')*k
        q = sig**2*beta**2/2-nu*beta
        assert q > 0
        return (-(nu+(nu**2+2*q*sig**2).sqrt())*gap/sig**2).exp()
    if arm == 'base':
        extra = []
    elif arm == 'repeat':
        extra = [t]*5
    elif arm == 'fp_raw':
        extra = [transform(k) for k in range(1, 6)]
    else:
        a, b = D('-2.25').exp(), D('-.75').exp()
        v = 2*(transform(1)-a)/(b-a)-1 if arm == 'fp_cheb' else t
        extra = [v, 2*v**2-1, 4*v**3-3*v, 8*v**4-8*v**2+1, 16*v**5-20*v**3+5*v]
    return [*map(D, pair), *extra, D(1)]


def check_fit(data, arm, ridge, row, omit):
    ids = [i for i in range(6) if i != omit]
    assert row['train'] == ids and row['held'] == omit and row['passed']
    H = [list(map(D, data['H'][arm][i])) for i in ids]
    B = [list(map(D, data['B'][i])) for i in ids]
    y = [D(data['y'][i]) for i in ids]
    w, u = list(map(D, row['w'])), list(map(D, row['u']))
    e = D(1)/16
    assert min(u) >= e and sum(map(Fraction, row['u'])) <= Fraction(15, 16)
    r = lin(lin(mul(H, w), 1, mul(B, u)), -1, y)
    norms = dot(w,w)+dot(u,u)
    bound('design_residual_reporting', inf(r)-D(row['design_max']), 1e-11)
    if ridge is None:
        bound('equality_constraint', inf(r), 2e-10)
        gram = [[dot(h, v) for v in H] for h in H]
        multiplier = linear_solve(gram, [-v for v in mul(H,w)])
        gw = lin(w, 1, mul(transpose(H), multiplier))
        gu = lin(u, 1, mul(transpose(B), multiplier))
        objective = norms/2
    else:
        gw = lin(mul(transpose(H), r), D(ridge), w)
        gu = lin(mul(transpose(B), r), D(ridge), u)
        objective = (dot(r,r)+D(ridge)*norms)/2
    vertices = [(e,e), (1-2*e,e), (e,1-2*e)]
    bound('stationarity_inf', inf(gw))
    bound('gain_first_order_violation', max(D(0), max(dot(gu,lin(u,-1,v)) for v in vertices)))
    bound('objective_reporting', objective-D(row['objective']), 1e-11)
    assert D(row['q_materialized']) <= D(row['qsafe']) < 1
    assert [p['i'] for p in row['predictions']] == (ids if omit is None else [omit])
    for p in row['predictions']:
        assert p['passed'] and 0 <= p['residual'] <= 2e-12 and 0 <= p['ref_residual'] <= 1e-55
        for key in ['K','B']:
            bound('reported_absolute_error', abs(p[key]-p[key+'_target'])-p[key+'_error'], 1e-12)
            bound('rounded_root_discrepancy', abs(p[key]-p[key+'_ref'])/(1+abs(p[key+'_ref'])), 3e-9)


def main(args):
    assert __debug__ and sha(args.result) == DIGEST
    manifest = HERE/'SOURCE_MANIFEST.json'
    assert sha(manifest) == MANIFEST
    for source, digest in json.loads(manifest.read_bytes())['sources'].items():
        assert sha(ROOT/source) == digest
    ro = json.loads((ROOT/'hx_direct_gain_edit/ROSTER.json').read_bytes())
    r = json.loads(args.result.read_bytes())
    arms = ['base','repeat','fp_raw','fp_cheb','poly_cheb']
    expected = [(name, arm, lam) for name in ['ordered','mixed'] for arm in arms
                for lam in [.01,.25]+([None] if arm == 'fp_cheb' else [])]
    assert r['passed'] and r['manifest'] == MANIFEST and len(r['results']) == len(expected)
    summary = []
    for a, (name, arm, lam) in zip(r['results'], expected):
        assert (name, arm, lam) == (a['data'], a['arm'], a['ridge']) and a['passed']
        data = r['designs'][name]
        pairs = ro['controller_data_sets'][int(name == 'mixed')]['features']
        for pair, saved in zip(pairs, data['H'][arm], strict=True):
            bound('feature_definition', inf(lin(theoretical_basis(pair,arm), -1, map(D,saved))), 1e-12)
        for fold, omit in zip(a['folds'], [None,*range(6)], strict=True):
            check_fit(data, arm, lam, fold, omit)
        pre = a['folds'][0]
        for kind, folds in [('full', [pre]), ('loo', a['folds'][1:])]:
            values = [p for f in folds for p in f['predictions']]
            assert len(values) == 6
            costs = [D(x['K_error']) for x in values]
            actual = dict(max_K=max(costs),mae_K=sum(costs)/6,rms_K=(dot(costs,costs)/6).sqrt(),
                          max_fraction=max(costs)/D(r['window']),max_B=max(D(x['B_error']) for x in values))
            for k, val in actual.items():
                bound('summary_reconstruction', val-D(a[kind][k]), 1e-13)
        summary.append(dict(data=name, arm=arm, ridge=lam, rank=pre['rank'], cond=pre['cond_retained'],
                            full=a['full'], loo=a['loo']))
    payload = dict(passed=True, result_sha256=DIGEST, manifest_sha256=MANIFEST, auditor_sha256=sha(Path(__file__)),
                   checks='35 sources, independent feature definitions, 154 training-only KKT checks and 264 rounded root records with all full and LOO summaries. No physical re-solve.',
                   max_discrepancies=records, actual_ops=r['actual_ops'], oracle_ops=r['reference_ops'], seconds=r['seconds'],
                   summary=summary)
    with args.out.open('x') as f:
        json.dump(payload,f,indent=2)
        f.write('\n')
    print(sha(args.out), records)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser()
    parser.add_argument('--result',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    main(parser.parse_args())
