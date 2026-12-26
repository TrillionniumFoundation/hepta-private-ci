"""Exploratory fixed-policy revaluation. Rights always reset each hour.
Compare hourly and daily utility boundaries, raw or pre-clipped payment.
"""
from pathlib import Path
import sys
from itertools import combinations
import json
import numpy as np
from sweep import (G,SCENARIOS,fit,forward,softmax,crossings,action,load,settle)
from joint import anchors
from mixtures import saddle


def values(plans,pay):
    x = np.frombuffer(b''.join(plans), dtype=np.int8).reshape(-1,120)
    modes = {k:[] for k in ['hour','hour_clip','day','day_clip']}
    for lag,fee in SCENARIOS:
        actual = np.where(x==0,0.,x*pay[:,lag,0]-pay[:,lag,1]-fee)
        assert np.isfinite(actual).all()
        cash = actual.reshape(len(x),3,40).sum(-1)
        for name,out in modes.items():
            block = 4 if name.startswith('hour') else 40
            y = actual.reshape(len(x),3,-1,block)
            if name.endswith('clip'):
                y = np.clip(y,-4,4)
            v = 0.
            for t in reversed(range(block)):
                v = np.clip(y[...,t]+G*v,-4,4)
            out.append(np.stack([cash,v.sum(-1)],axis=-1))
    return {k:np.stack(v,axis=1) for k,v in modes.items()}


def stage(m,probs,block):
    ids,endpoints,pay = anchors(m,probs,block)
    bad = ~np.isfinite(pay).all(axis=(1,2))
    plans = {}
    for left,right in combinations(endpoints,2):
        a,b = endpoints[left],endpoints[right]
        cuts = crossings(a,b)
        x = action(ids,a,b,cuts)
        for j in np.flatnonzero(~np.any(x[:,bad],axis=1)):
            plans.setdefault(x[j].tobytes(),(left,right,cuts[j]))
    data = values(plans,pay)
    x = np.frombuffer(b''.join(plans),dtype=np.int8).reshape(-1,120)
    np.testing.assert_allclose(data['hour'],settle(x,pay)[:,:,:,:2],atol=1.e-11,rtol=0)
    methods = {}
    deterministic = {}
    out = dict(complete=len(plans))
    for k,a in data.items():
        both = a.sum(2)
        valid = (both>0).all((1,2))
        deterministic[k] = valid
        mins = a[:,:,:,1].sum(2).min(1)
        cash = a[:,:,:,0].sum(2).min(1)
        best = None
        if valid.any():
            i = max(np.flatnonzero(valid),key=lambda j:(mins[j],cash[j]))
            best = list(plans.values())[i]
        methods[k] = best
        def bounds(mat):
            z = saddle(mat.reshape(len(mat),-1))
            return {u:z[u] for u in ['verified_lower','verified_upper','lower','upper']}
        out[k] = {'cash_and_ndu':int(valid.sum()), 'all_days':int((a>0).all((1,2,3)).sum()),
                  'positive_ndu':int((mins>0).sum()),'worst_cash_of_best':None if not best else cash[i],
                  'worst_utility_of_best':None if not best else mins[i],
                  'joint_margin':bounds(both),'day_margin':bounds(a)}
    out['pass_all_four'] = int(np.logical_and.reduce(list(deterministic.values())).sum())
    out['sign_flip_counts_vs_hour'] = {k:int(np.sum((a[:,:,:,1].sum(2)>0)!=(data['hour'][:,:,:,1].sum(2)>0)))
                                       for k,a in data.items()}
    return out,methods


def main(path,out):
    m = load(path)
    prior,models = fit(m)
    probs = {k:softmax(forward(m,x),axis=1) for k,(x,_) in models.items()}
    probs['prior'] = np.broadcast_to(prior,m['z'].shape)
    c, policies = stage(m,probs,1)
    ids, ep, pay = anchors(m,probs,2)
    f = {}
    for k,policy in policies.items():
        if policy is None:
            f[k] = 'WAIT'
            continue
        a,b,mix = policy
        acts = action(ids,ep[a],ep[b],[mix])[0]
        n = int(abs(acts).sum())
        worst = []
        for lag,fee in SCENARIOS:
            length = 4 if k.startswith('hour') else 40
            x = np.where(acts==0,0.,acts*pay[:,lag,0]-pay[:,lag,1]-fee).reshape(-1,length)
            lo,hi = 0.,0.
            for t in reversed(range(length)):
                y = x[:,t]
                if k.endswith('clip'):
                    y = np.clip(y,-4,4)
                    lo = np.clip(np.nan_to_num(y,nan=-4.)+G*lo,-4,4)
                    hi = np.clip(np.nan_to_num(y,nan=4.)+G*hi,-4,4)
                else:
                    lo = np.nan_to_num(np.clip(y+G*lo,-4,4),nan=-4.)
                    hi = np.nan_to_num(np.clip(y+G*hi,-4,4),nan=4.)
            worst.append([np.isnan(x).sum(),np.nansum(x),lo.sum(),hi.sum()])
        z = np.array(worst)
        f[k] = dict(left=a,right=b,mix=str(mix),trades=n,nominal=z[5].tolist(),
            passes=int(((z[:,0]==0)&(z[:,1]>0)&(z[:,2]>0)).sum()))
    oracle,_ = stage(m,probs,2)
    out.write_text(json.dumps(dict(C=c,F=f,F_oracle=oracle),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
