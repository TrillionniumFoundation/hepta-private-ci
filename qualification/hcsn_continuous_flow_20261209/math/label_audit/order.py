"""Compare equilibrium classes by a closed scalar crossing, without fitted roots as input."""
import argparse, json, math
from pathlib import Path

import numpy as np
from scipy.special import expit

from audit import HERE, ROOT, LB, DIGEST, require, raw_data
from hx_exact_reference import Parameters, equity

INITIAL = '3e1fe2fd5e9a80f9bdbc3dd95172396659a04312785f3c4775271b8976cf8483'
GUARD = 1e-11
I, J = np.triu_indices(10, 1)


def constants(info, x):
    source = json.loads((ROOT/'hx_cost_boundary/cases.json').read_text())
    roster = json.loads((ROOT/'hx_direct_gain_edit/ROSTER.json').read_text())
    cfg = next(z for z in source['configurations'] if z['name'] == 'baseline')
    lo, hi = roster['frozen_cost_cell']['cost_threshold_interval']
    p = Parameters(**dict(source['base_parameters'], maturity=cfg['maturity'], liquidity=cfg['liquidity'],
                          r=3/32, delta=5/64, sigma=.25, recovery=.1))
    b, D, d = (info[k] for k in ['b', 'D', 'd'])
    g, e = p.gamma, p.eta
    T = math.exp(-p.r*cfg['delay']-g*cfg['reset_gap'])
    sE, sN = [4*roster['q_max']/(d*info[k]) for k in ('N_max', 'M_N')]
    grid, inverse = np.unique(x, return_inverse=True)
    E = np.array([equity(v, p, b) for v in grid])[inverse]
    h = np.exp(-g*x)
    terms = [(1, -(1+g)*b/g), (e, -(e+g)*D/g), (1+g, T*b/g), (e+g, T*e*D/g)]
    def risk(c):
        return -sN*h*np.exp(g*c)/(1-T*np.exp(g*c))
    def crossing(row, da, du, a, ue, un):
        t = da/(du*sN*h[row])
        c = np.log(t/(1+T*t))/g
        require(np.all((lo-1e-13 <= c) & (c <= hi+1e-13)), 'crossing domain')
        v = sum(k*math.exp(z*hi)*np.expm1(z*(c-hi)) for z,k in terms)/d
        correction = (b*np.expm1((1+g)*c)+e*D*np.expm1((e+g)*c))/g
        B_E = sE*(E[row]+h[row]*correction)
        return expit(a+ue*B_E-un*da/du)-v
    return risk(hi), risk(lo), crossing


def compare(a, u, calculator):
    require(np.all(u[0] == u[0, 0]), 'shared E gain required')
    require(np.all(u >= 0) and np.max(u.sum(axis=0)) <= 15/16+1e-12, 'gain domain')
    r0, r1, crossing = calculator
    da = a[:, I]-a[:, J]
    du = u[1,I]-u[1,J]
    left, right = da+r0[:,None]*du, da+r1[:,None]*du
    hit = np.sign(left)*np.sign(right) < 0
    comparison = np.sign(left+right).astype(np.int8)
    endpoint_margin = np.minimum(abs(left), abs(right))
    flag = endpoint_margin <= GUARD
    row, col = np.nonzero(hit)
    info = dict(endpoint_min=float(endpoint_margin.min()), interior=len(row), shared_N=bool(np.all(du == 0.)))
    if len(row):
        z = crossing(row, da[row,col], du[col], a[row,J[col]], u[0,0], u[1,J[col]])
        flag[row,col] |= abs(z) <= GUARD
        comparison[row,col] = np.sign(du[col])*np.sign(z)
        info['crossing_residual_min'] = float(abs(z).min())
    indices = np.zeros((10,10), dtype=np.int32)
    indices[I,J] = np.arange(len(I))
    best = np.zeros(len(a), dtype=int)
    R = np.arange(len(a))
    used = guarded = 0
    for new in range(1,10):
        pos = indices[best, new]
        used += int(hit[R,pos].sum())
        guarded += int(flag[R,pos].sum())
        best = np.where(comparison[R,pos] < 0, new, best)
    info.update(pairs=comparison.size, rows=len(a), flagged=int(flag.sum()), matches=len(a)*9,
                interior_matches=used, flagged_matches=guarded)
    return comparison, best, flag, info


def run(folder):
    audit = HERE/'AUDIT.json'
    require(DIGEST(audit) == INITIAL, 'first score audit')
    prior = json.loads(audit.read_text())
    source = LB/'saved.npz'
    require(DIGEST(source) == prior['evidence']['label_boundary/saved.npz'], 'array identity')
    for f, expected in prior['reference'].items():
        require(DIGEST(ROOT/f) == expected, f)
    x = .03+.001*raw_data(folder)[0][:,0]
    calculator = constants(prior['physics'], x)
    results, decisions = {}, {}
    with np.load(source, allow_pickle=False) as ar:
        names, a, u = ar['names'].tolist(), ar['a'], ar['u']
        for i, name in enumerate(names):
            if name.endswith(('_FY', '_QP')):
                decisions[i] = compare(a[i], u[i], calculator)
        require(len(decisions) == 8, 'roster')
        saved = ar['v']
    for i, (s, best, flag, stats) in decisions.items():
        v = saved[i]
        reference = np.sign(v[:,I]-v[:,J])
        bad = s != reference
        top = np.argmax(v, axis=1)
        matrix = np.zeros((len(v), 10, 10), dtype=np.int8)
        matrix[:,I,J] = s
        matrix[:,J,I] = -s
        all_top = np.argmax((matrix < 0).sum(axis=2) == 0, axis=1)
        stats.update(saved_ties=int((reference == 0).sum()), comparison_ties=int((s == 0).sum()),
                     mismatches=int(bad.sum()), unflagged_mismatches=int((bad & ~flag).sum()),
                     tournament_top_mismatches=int((best != top).sum()),
                     all_pairs_top_mismatches=int((all_top != top).sum()))
        stats['exceptions'] = [[int(j), int(I[k]), int(J[k]), int(s[j,k]), int(reference[j,k]),
                                bool(flag[j,k])] for j,k in zip(*np.nonzero(bad | flag))]
        results[names[i]] = stats
    counts = ('pairs','rows','matches','interior','interior_matches','flagged','flagged_matches',
              'saved_ties','comparison_ties','mismatches','unflagged_mismatches',
              'tournament_top_mismatches','all_pairs_top_mismatches')
    total = {k: sum(r[k] for r in results.values()) for k in counts}
    return dict(schema='hepta.label-readout.order.v1', first_audit=INITIAL,
                pins={f:DIGEST(HERE/f) for f in ['ORDER_PROTOCOL.md','order.py','audit.py']},
                guard=GUARD, totals=total, models=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('data_dir', type=Path)
    parser.add_argument('--out', type=Path, default=HERE/'ORDER.json')
    args = parser.parse_args()
    with args.out.open('x') as fp:
        obj = run(args.data_dir)
        json.dump(obj, fp, sort_keys=True, allow_nan=False, separators=(',',':'))
        fp.write('\n')
    print(obj['totals'])
