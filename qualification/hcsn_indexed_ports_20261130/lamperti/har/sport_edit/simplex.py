"""Compile ordinary linear scores into a reversible event actuator with a regular simplex."""
import argparse
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.linalg import solve
from sklearn.covariance import oas
from sport import PriceTable, Wire, distances, packet, moments


def linear_discriminant(x,y):
    means=np.stack([x[y==c].mean(0) for c in range(19)])
    centered=x-means[y]
    cov,shrink=oas(centered,assume_centered=True)
    slopes=solve(cov,means.T,assume_a='pos')
    b=-.5*np.sum(means.T*slopes,axis=0)
    return np.vstack([slopes,b]),shrink


def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);ap.add_argument('prices',type=Path)
    a=ap.parse_args();root=a.root
    d=np.load(root/'panels.npz');x=d['X'];y=d['y'];subjects=d['subject']
    wire=Wire(PriceTable(a.prices.read_bytes()),True)
    q,_=np.linalg.qr(np.random.default_rng(81306).normal(size=(72,19)),mode='reduced')
    H=np.eye(19)-np.ones((19,19))/19
    C=H@q.T
    assert np.max(abs(C@C.T-H))<2e-15
    rows={};individual={}
    for f in range(4):
        mask=np.isin(subjects,[2*f+1,2*f+2]);yt=y[~mask];ye=y[mask]
        mu,sd=moments(x[~mask]);A=np.c_[np.clip((x-mu)/sd,-6,6),np.ones(len(x))]
        atr,ate=A[~mask],A[mask]
        original=np.load(root/f'weights_{f}.npz')['raw']
        t=perf_counter();L,shrink=linear_discriminant(atr[:,:-1],yt);lda_fit=perf_counter()-t
        for kind,U in [('ridge',original),('oas',L)]:
            t=perf_counter()
            W=U@C
            bound=np.max(6*np.abs(W[:-1]).sum(0)+abs(W[-1]))
            alpha=4/bound;W=W*alpha
            codebook=packet(wire,C)
            scale=np.maximum(np.std(codebook,0),.02)
            comp_s=perf_counter()-t
            t=perf_counter();ref=ate@U;orig_s=perf_counter()-t
            t=perf_counter();terms=packet(wire,ate@W);forward_s=perf_counter()-t
            t=perf_counter();dist,its=wire.inverse(terms.reshape(-1,18,4))
            raw=np.log((dist-.04)/(.76-dist)).reshape(-1,72)
            recovered=raw@C.T/alpha
            inverse_s=perf_counter()-t
            delta=recovered-(ref-ref.mean(1,keepdims=True))
            gap=float(np.max(np.ptp(delta,axis=1)))
            assert gap<1e-7
            assert np.array_equal(recovered.argmax(1),ref.argmax(1))
            closest=distances(terms,codebook,scale).argmin(1)
            rawpred=ref.argmax(1)
            if kind=='ridge':
                assert np.array_equal(rawpred,np.load(root/f'predictions_{f}.npz')['raw'])
            rows[f'{kind}_{f}']=dict(accuracy=float(np.mean(rawpred==ye)),packet_distance_accuracy=float(np.mean(closest==ye)),
                                      alpha=float(alpha),oas_shrink=float(shrink) if kind=='oas' else None,
                                      max_score_pair_difference=gap,max_input_logit=float(abs(ate@W).max()),disagreements=0,
                                      fit_lda_seconds=lda_fit if kind=='oas' else 0.,compile_seconds=comp_s,plain_infer_seconds=orig_s,
                                      financial_forward_seconds=forward_s,financial_inverse_readout_seconds=inverse_s,inverse_iterations=its)
            for s in np.unique(subjects[mask]):
                b=subjects[mask]==s
                individual[f'{kind}_{s}']=float(np.mean(rawpred[b]==ye[b]))
    out={'folds':rows,'individual':individual,'summary':{}}
    for kind in ('ridge','oas'):
        g=[rows[f'{kind}_{f}'] for f in range(4)]
        out['summary'][kind]={k:float(np.mean([r[k] for r in g])) for k in ('accuracy','packet_distance_accuracy','fit_lda_seconds','compile_seconds','plain_infer_seconds','financial_forward_seconds','financial_inverse_readout_seconds')}
        out['summary'][kind].update(max_score_pair_difference=max(r['max_score_pair_difference'] for r in g),held_disagreements=sum(r['disagreements'] for r in g))
    (root/'simplex.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
