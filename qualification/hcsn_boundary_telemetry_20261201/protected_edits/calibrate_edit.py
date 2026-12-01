"""Uniform finite-population upper bound on old decisions changed by an edit."""
import argparse
from itertools import combinations
import json
import sys
from pathlib import Path
import numpy as np
from scipy.stats import hypergeom
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

from decision_edit import qp
from edit_sensitivity import Bank, CHANGED, inverse_hit, ridge, split, target_matrix

SEEDS = (20107,22531,24181,28051,29717)
EPS = (.01,.02,.05,.10)
DELTA_ONE = .05 / len(EPS)


def order_index(n_total, n_cal, budget, delta):
    # P{the kth calibration item lies beyond global rank budget+k}.
    k = np.arange(1,n_cal+1)
    tail = hypergeom.cdf(k-1,n_total,budget+k,n_cal)
    allowed = k[tail <= delta]
    return int(allowed[-1]) if len(allowed) else 0


def interior(q):
    return min(1.,max(0.,q)*(1.-1e-10))


def decision_radius(before, increments):
    best = before.argmax(axis=1)
    i = np.arange(len(best))
    gap = before[i,best,None]-before
    closing = increments - increments[i,best,None]
    crossing = np.full(gap.shape,np.inf)
    select = closing>0.
    crossing[select] = gap[select]/closing[select]
    return np.min(crossing,axis=1)


def check_small():
    run = 0
    for rank in (np.arange(19,dtype=float)+.1, np.array([.1]*4+[.3]*5+[.7]*10)):
        n, count, budget = len(rank), 8, 5
        k = order_index(n,count,budget,.20)
        assert k>0
        fail = 0
        for ii in combinations(range(n),count):
            ids = np.array(ii)
            rest = np.ones(n,dtype=bool)
            rest[ids] = False
            t = np.sort(rank[ids])[k-1]
            fail += np.sum(rank[rest]<t)>budget
            run += 1
        import math
        frac = fail/math.comb(n,count)
        assert frac<=.2+1e-12
        if len(np.unique(rank))==n:
            assert abs(hypergeom.cdf(k-1,n,budget+k,count)-frac)<1e-10
    return run


def run(seed, ds, prices):
    x,y = ds.data/16.,ds.target
    rng = np.random.default_rng(seed)
    p,e,all_anchor_ids,t = split(y,rng)
    anchors = all_anchor_ids[:128]
    bank = Bank(prices,rng,x[p])
    w = ridge(bank.keys(x[p]),inverse_hit(target_matrix(y[p])),1.)
    ke = bank.keys(x[e])
    ka = bank.keys(x[anchors])
    target = inverse_hit(target_matrix(11-y[e])[:,CHANGED]) - ke @ w[:,CHANGED]
    delta, diagnostic = qp(ke,target,ka,ka @ w)
    # The candidate is fully determined before opening the calibration partition.
    unused = (~np.isin(y,CHANGED)) & ~np.isin(np.arange(len(y)),np.r_[p,anchors])
    ids = np.random.default_rng(np.random.SeedSequence([seed,44563])).permutation(np.flatnonzero(unused))
    n_cal = 224
    assert len(ids)==752 and len(ids[n_cal:])==528
    k = bank.keys(x[ids[:n_cal]])
    frozen_old = k @ w
    step = np.zeros_like(frozen_old)
    step[:,CHANGED] = k @ delta
    radius = np.sort(decision_radius(frozen_old,step))
    assert not np.isnan(radius).any()

    schedule = [('original',0.,None,None),('full',1.,None,None)]
    for epsilon in EPS:
        cap = int(epsilon*(len(ids)-n_cal))
        idx = order_index(len(ids),n_cal,cap,DELTA_ONE)
        scalar = interior(radius[idx-1]) if idx else 0.
        schedule.append(('controlled',scalar,epsilon,idx))
        naive_index = max(1, int(n_cal*epsilon))
        schedule.append(('calibration_percentile',interior(radius[naive_index-1]),epsilon,naive_index))
    # All scales are fixed before opening either set of test features/labels.
    ko = bank.keys(x[ids[n_cal:]])
    target_ids = t[np.isin(y[t],CHANGED)]
    kt = bank.keys(x[target_ids])
    original = (ko @ w).argmax(1)
    records = []
    for rule,scalar,eps,idx in schedule:
        wt = w.copy()
        wt[:,CHANGED] += scalar*delta
        held = (ko @ wt).argmax(axis=1)
        actual = int(np.count_nonzero(held!=original))
        actual_cal = int(np.count_nonzero((k @ wt).argmax(1)!=frozen_old.argmax(1)))
        if rule=='controlled':
            assert actual_cal <= max(0,idx-1)
        records.append(dict(rule=rule, epsilon=eps, order=idx, scale=float(scalar),
                            actual_calibration_flips=actual_cal,actual_test_flips=actual,
                            actual_test_disagreement=actual/len(held),
                            changed_test_accuracy=float(((kt @ wt).argmax(1)==11-y[target_ids]).mean()),
                            old_test_accuracy=float((held==y[ids[n_cal:]]).mean())))
    return dict(seed=seed,total_pool=len(ids),calibration=n_cal,old_test=len(held),
                changed_test=len(target_ids),qp=diagnostic,rows=records)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--price-dir',type=Path,default=Path(__file__).resolve().parents[2]/'hcsn_stopped_voltage_20261201'/'deep-native-direct')
    p.add_argument('--output',type=Path,default=Path('calibration_results.json'))
    args = p.parse_args()
    sys.path.insert(0,str(args.price_dir.resolve()))
    from native_graph import prices
    ds = load_digits()
    cases = check_small()
    with threadpool_limits(limits=1):
        results=[run(seed,ds,prices) for seed in SEEDS]
    args.output.write_text(json.dumps(dict(seeds=SEEDS,delta_per_target=DELTA_ONE,
                         exhaustive_cases=cases,results=results),indent=2,allow_nan=False)+'\n')
    print(f'Completed {len(results)} calibrated edits and {cases} enumerated rank verifications.')
