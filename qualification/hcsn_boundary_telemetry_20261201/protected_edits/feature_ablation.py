"""Pair identical frozen directions with native credit prices and two generic feature banks."""
import argparse
import json
import sys
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.special import expit
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

from decision_edit import qp, verify_margin
from edit_sensitivity import Bank, CHANGED, inverse_hit, ridge, split, target_matrix

SEEDS = (30113,32531,34061,36073,38201,40013,41617)


def quadratic_exp(m, grad=False):
    b = np.exp(-4*m)
    return (m*m,b,2*m,-4*b) if grad else (m*m,b)


def softplus_logistic(m, grad=False):
    a = np.logaddexp(0.,4*m)
    b = expit(-4*m)
    return (a,b,4*expit(4*m),-4*b*(1-b)) if grad else (a,b)


def fit_case(seed, ds, prices):
    x,y = ds.data/16.,ds.target
    rng = np.random.default_rng(seed)
    p,e,all_anchors,t = split(y,rng)
    start = perf_counter()
    bank = Bank(prices,rng,x[p])
    w = ridge(bank.keys(x[p]),inverse_hit(target_matrix(y[p])),1.)
    parent_seconds = perf_counter()-start
    start = perf_counter()
    ke = bank.keys(x[e])
    ka = bank.keys(x[all_anchors[:128]])
    zo = ka @ w
    r = inverse_hit(target_matrix(11-y[e])[:,CHANGED])-ke@w[:,CHANGED]
    d,diagnostic = qp(ke,r,ka,zo)
    wt = w.copy()
    wt[:,CHANGED] += d
    fit_seconds = perf_counter()-start
    anchor_ratio = verify_margin(zo,ka@wt)
    assert anchor_ratio>.5-1e-7 and diagnostic['relative_duality_gap']<1e-3
    kt = bank.keys(x[t])
    pred0 = (kt@w).argmax(1)
    pred1 = (kt@wt).argmax(1)
    mask = np.isin(y[t],CHANGED)
    return dict(seed=seed,parent_all=float((pred0==y[t]).mean()),
                parent_old=float((pred0[~mask]==y[t][~mask]).mean()),
                edited_accuracy=float((pred1[mask]==11-y[t][mask]).mean()),
                old_accuracy=float((pred1[~mask]==y[t][~mask]).mean()),
                old_retained=float((pred0[~mask]==pred1[~mask]).mean()),
                min_anchor_gap_fraction=anchor_ratio,rank=int(np.linalg.matrix_rank(ka)),
                parent_s=parent_seconds,edit_s=fit_seconds,total_s=parent_seconds+fit_seconds,
                qp=diagnostic)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--price-dir',type=Path,default=Path(__file__).resolve().parents[2]/'hcsn_stopped_voltage_20261201'/'deep-native-direct')
    p.add_argument('--output',type=Path,default=Path('feature_results.json'))
    args=p.parse_args()
    sys.path.insert(0,str(args.price_dir.resolve()))
    from native_graph import prices
    ds=load_digits()
    features={'native':prices,'quadratic_exp':quadratic_exp,'softplus_logistic':softplus_logistic}
    rows=[]
    with threadpool_limits(limits=1):
        for i,seed in enumerate(SEEDS):
            order=np.roll(list(features),i%3)
            for name in order:
                rows.append(dict(feature=name,**fit_case(seed,ds,features[name])))
    args.output.write_text(json.dumps(dict(seeds=SEEDS,records=rows),indent=2,allow_nan=False)+'\n')
    print(f'Completed {len(rows)} paired feature-bank fits.')
