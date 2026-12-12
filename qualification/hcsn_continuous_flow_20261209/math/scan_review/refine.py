"""Refine unresolved fixed-head winner bounds, conditional on node error."""
import json
import argparse
from pathlib import Path
import review as r
import numpy as np


def run(inputs, stored, folder):
    X, _, _ = r.audit.load_data(inputs)
    check = r.audit.read(stored)
    assert r.audit.digest(folder/'bank.npz') == check['origin']['bank.npz']
    bank = np.load(folder/'bank.npz', allow_pickle=False)
    tab = bank['table']
    report = dict(review_sha256=r.audit.digest(stored), node_error_assumption=1e-9, by_model={})
    for seed in r.SEEDS:
        name = f'Flow_{seed}'
        row = check['arms'][name]
        W = bank[name+'_W']
        A = bank[name+'_score']
        cap = row['fixed_W_stability']['feature_eps']
        win = A.argmax(1)
        diff = abs(W[:, :, None]-W[:, None, :])
        margins = A[np.arange(len(A)), win, None]-A
        margins[np.arange(len(A)), win] = np.inf
        ids = np.flatnonzero(np.any(margins<=cap*diff.sum(0)[win], axis=1))
        assert len(ids)==len(A)-row['fixed_W_stability']['guaranteed']
        report['by_model'][name] = rec = []
        P = bank[f'{seed}_proto'].reshape(-1,8,2)
        for i in ids:
            d = np.cumsum(np.sum((X[i]-P)**2, axis=-1), axis=-1)/(2*r.TIME)
            j = np.minimum((4096*d).astype(int), 16383)
            t = 4096*d-j
            y, f = (tab[j]+t[...,None]*(tab[j+1]-tab[j]))[...,:2].transpose(2,0,1)
            dy = 1e-9+25*t*(1.-t)/(2*4096**2)
            df = 1e-9+13*t*(1.-t)/(2*4096**2)
            p, h, dp, dh = (np.zeros(140) for _ in range(4))
            for yr, fr, u, v in zip(y.T, f.T, dy.T, df.T):
                dp = v*(1-p)+(fr+v)*dp
                p = fr*(1.-p)
                dh = (1.-p)*dh+p*u+dp*(abs(yr-h)+u+dh)
                h = (1.-p)*h+p*yr
            residual = r.absmax(h@W+bank[name+'_b']-A[i])
            assert residual<1.e-12
            bound = dh@diff[:, win[i], :]
            lower = np.min(margins[i]-bound)-2.e-12
            assert lower>0., (name, i, lower)
            rec.append(dict(row=int(i), minimum_margin=float(margins[i].min()),
                            max_dh=float(dh.max()), max_pair_bound=float(bound.max()),
                            minimum_margin_after_bound=float(lower), score_residual=residual))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", type=Path)
    parser.add_argument("review", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    result = run(a.inputs, a.review, a.archive)
    with a.output.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)

