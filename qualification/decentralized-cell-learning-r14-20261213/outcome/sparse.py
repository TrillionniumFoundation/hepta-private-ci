"""Fixed archived cases. Randomness only in coverage, logging and order, not in new users."""
import json
import numpy as np
from replay import D, ARMS, combine, row, value
from collections import defaultdict

N = 4096
# 4 trials x 256 cost units x lcm(1,...,5) for account-weighted tasks.
UNIT = 61440


def stats(v):
    return dict(mean=float(np.mean(v)), q05=float(np.quantile(v, .05)),
                median=float(np.median(v)), q95=float(np.quantile(v, .95)),
                positive=float((v>0).mean()))


def build():
    data = json.loads((D/'panel.json').read_text())['tasks']
    groups = defaultdict(list)
    for t in data.values():
        if t['group']:
            groups[t['group']].append(t)
    pool = list(groups.values())
    domains = np.array([int(ts[0]['domain']=='retail') for ts in pool])
    # Equal group weights. For the sparse arm reveal one uniform task and one
    # uniform trial per group (conditional expectation is the group mean).
    exact = [[value(p)*UNIT for p in combine([row(t) for t in ts])] for ts in pool]
    assert all(z.denominator == 1 for ts in exact for z in ts)
    means = np.array(exact,dtype=np.int64)
    rng = np.random.default_rng(414136)
    reveal = np.empty((N,len(pool),4))
    for i, ts in enumerate(pool):
        a = np.array([[[(r-min(n,64)/256) for r,n in t['results'][k]] for k in ARMS] for t in ts])
        reveal[:,i,:] = a[rng.integers(len(ts),size=N),:,rng.integers(4,size=N)]
    order = rng.random((N,len(pool))).argsort(axis=1)
    logging = rng.integers(4,size=order.shape)
    return domains, means, np.rint(reveal*UNIT).astype(np.int64), order, logging


def evaluate(mode, shrink, data):
    domains, means, reveal, order, logging = data
    idx = np.arange(N)
    counts = np.zeros((N,2,4),dtype=np.int64)
    sums = np.zeros_like(counts)
    results = []
    for j, g in enumerate(order.T):
        d = domains[g]
        ns = counts.sum(axis=1)
        us = sums.sum(axis=1)
        if mode == 'full':
            prior = us / np.maximum(ns,1)
        else:
            prior = (us + UNIT) / (ns + 2)
        n = counts[idx,d]
        if shrink:
            # Shrink domain scores toward pooled, equivalent to shrink prior
            # in the corresponding quadratic objective.
            local = (sums[idx,d]*(ns+2) + shrink*(us+UNIT))/((n+shrink)*(ns+2))
        elif mode == 'full':
            local = np.where(n>0, sums[idx,d]/np.maximum(n,1),prior)
        else:
            local = (sums[idx,d]+UNIT)/(n+2)
        p = prior.argmax(axis=1)
        c = local.argmax(axis=1)
        if j >= 16:
            results.append(np.stack((means[g,p],means[g,c],means[g].max(1),means[g].mean(1)),axis=1))
        if mode == 'full':
            counts[idx,d] += 1
            sums[idx,d] += means[g]
        elif mode == 'one_trial_all':
            counts[idx,d] += 1
            sums[idx,d] += reveal[idx,g]
        else:
            a = logging[:,j]
            counts[idx,d,a] += 1
            sums[idx,d,a] += reveal[idx,g,a]
    m = np.stack(results)
    delta = (m[:,:,1] - m[:,:,0])/UNIT
    u = m.mean(axis=0)/UNIT
    return dict(parent=float(u[:,0].mean()), candidate=float(u[:,1].mean()),
                uniform=float(u[:,3].mean()), group_oracle=float(u[:,2].mean()),
                difference=stats(delta.mean(axis=0)), blocks=[float(v.mean()) for v in np.array_split(delta,4)])


def scaling(data):
    # Hold the final 23 groups out in every arm. Spend exactly 64 draws under
    # different levels of user diversity. One teacher response per draw.
    domains, means, reveal, order, logging = data
    groups = defaultdict(list)
    for t in json.loads((D/'panel.json').read_text())['tasks'].values():
        if t['group']:
            groups[t['group']].append(t)
    rng = np.random.default_rng(731)
    ii = np.arange(N)
    test = order[:,64:]
    result = {}
    fixed = means[test].mean(axis=1)/UNIT
    result['uniform'] = float(fixed.mean())
    result['best_fixed_in_hindsight'] = float(fixed.mean(axis=0).max())
    max_tasks = max(map(len,groups.values()))
    tbl = np.zeros((len(groups),max_tasks,4,4))
    for g,ts in enumerate(groups.values()):
        for j,t in enumerate(ts):
            for a,k in enumerate(ARMS):
                tbl[g,j,a] = [r-min(64,n)/256 for r,n in t['results'][k]]
    lens = np.array(list(map(len,groups.values())))
    draws = rng.random((N,64))
    rep = rng.integers(4,size=(N,64))
    for k in [4,8,16,32,64]:
        g = order[:,np.arange(64)%k]
        a = logging[:,:64]
        y = tbl[g,(draws*lens[g]).astype(int),a,rep]
        n = np.zeros((N,2,4))
        x = np.zeros_like(n)
        np.add.at(n,(ii[:,None],domains[g],a),1)
        np.add.at(x,(ii[:,None],domains[g],a),y)
        pooled = ((x.sum(1)+1)/(n.sum(1)+2)).argmax(1)
        local = ((x+1)/(n+2)).argmax(2)
        pu = fixed[ii,pooled]
        values = means[test,local[ii[:,None],domains[test]]]
        cu = values.mean(axis=1)/UNIT
        delta = (values-means[test,pooled[:,None]]).sum(axis=1)/(UNIT*test.shape[1])
        result[k] = dict(pooled=float(pu.mean()),domain=float(cu.mean()),difference=stats(delta))
    return result


if __name__ == '__main__':
    data = build()
    o = {mode+'_'+str(k):evaluate(mode,k,data) for mode,k in
         [('full',0),('one_trial_all',0),('single',0),('single',2),('single',8)]}
    o['fixed64'] = scaling(data)
    o['reorders'] = N
    print(json.dumps(o,indent=2))
