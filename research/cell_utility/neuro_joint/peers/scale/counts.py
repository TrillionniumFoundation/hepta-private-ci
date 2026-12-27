from collections import Counter
from math import comb

import numpy as np

from hia_online.check import require


def encode(dataset):
    r = {}
    panels = []
    for batch in dataset:
        episodes = []
        for keys,y in batch:
            ids = [r.setdefault(v[2],len(r)+8) for v in keys]
            c = np.array([u[0] for u in keys],dtype=int)
            require(len(y)>0 and len(c)==len(y) and np.isin(y,[0,1]).all(),"task")
            episodes.append((c,np.asarray(ids),y))
        panels.append(episodes)
    return panels,len(r)+8


def sum_rows(records,m):
    c,r,y = map(np.concatenate,zip(*records,strict=True))
    idx = np.r_[c,r]
    hits = np.bincount(idx[np.r_[y,y]==1],minlength=m)
    return np.stack([np.bincount(idx,minlength=m),hits],axis=1)


def predict(counts,c,r):
    coarse = (counts[:,c,1]+2)/(counts[:,c,0]+4)
    return (counts[:,r,1]+4*coarse)/(counts[:,r,0]+4)


def independent(train,tests):
    totals,success = Counter(),Counter()
    for c,r,y in train:
        for i,j,b in zip(c,r,y,strict=True):
            for k in (i,j):
                totals[k] += 1
                success[k] += int(b)
    result = []
    for c,r,y in tests:
        for i,j in zip(c,r,strict=True):
            p = (success[i]+2)/(totals[i]+4)
            result.append((success[j]+4*p)/(totals[j]+4))
    return np.array(result)


def membership(n):
    masks = np.arange(1<<n)[:,None]
    return (masks>>np.arange(n))&1


def assess(prob,y,cuts):
    hits = ((prob>.5+1e-12)&(y==1))|((prob<.5-1e-12)&(y==0))
    counts = np.diff(np.r_[cuts,len(y)])
    metrics = [np.add.reduceat(a,cuts,axis=1)/counts for a in ((prob-y)**2,hits)]
    return np.stack(metrics,axis=2)


def additions(table,inc):
    # Cost reduction is positive. Each size has equal total weight in a random ordering.
    n = inc.shape[1]
    sizes = inc.sum(axis=1)
    require(len(table)==len(sizes)==1<<n,"roster")
    changes = np.zeros((n,3),dtype=int)
    shapley = np.zeros(n)
    for j in range(n):
        left = np.flatnonzero(inc[:,j]==0)
        d = table[left]-table[left+(1<<j)]
        for k in range(n):
            v = d[sizes[left]==k]
            require(len(v)==comb(n-1,k),"missing subsets")
            shapley[j] += v.mean()/n
            good,bad = int((v>1e-12).sum()),int((v< -1e-12).sum())
            changes[k] += (good,len(v)-good-bad,bad)
    require(abs(shapley.sum()-(table[0]-table[-1]))<=1e-12,"coalition budget")
    return changes,shapley


def trial(panels,m,i,types,match=False,shift=0,full=True):
    n = len(types)
    peers = [j for j in range(n) if j!=i]
    assignments = [[t for t in range(48) if (t+shift)%n==k] for k in range(n)]
    training = [[panels[t][j] for t in assignments[i if match else j]] for j in [i]+peers]
    testing = [b[i] for b in panels[57:]]
    c,r,y = map(np.concatenate,zip(*testing,strict=True))
    cuts = np.cumsum([0]+[len(a[2]) for a in testing[:-1]])
    base = np.stack([sum_rows(v,m) for v in training])
    # Repartition fixed rows without changing their multiplicity.
    idx = np.arange(48)
    rows = sum(training,[])
    whole = base.sum(axis=0)
    for s in range(1,n+1):
        counts = sum((sum_rows([rows[k] for k in idx[j::s]],m) for j in range(s)))
        require(np.array_equal(counts,whole),"partition")
    inc = membership(n-1) if full else np.array([[0]*(n-1),[1]*(n-1)])
    design = np.column_stack([np.ones(len(inc),dtype=np.int64),inc])
    # Evaluate only the columns requested by the score function. Counter aggregation above
    # covers every training key. Evaluation inputs and labels never influence a fit.
    active,inverse = np.unique(np.r_[c,r],return_inverse=True)
    ci,ri = np.split(inverse,2)
    flat = base[:,active,:].reshape(n,-1)
    evals = []
    for start in range(0,len(inc),128):
        z = (design[start:start+128]@flat).reshape(-1,len(active),2)
        p = predict(z,ci,ri)
        for j in (0,len(inc)//2,len(inc)-1):
            if start<=j<start+len(z):
                keep = sum([v for v,flag in zip(training,design[j],strict=True) if flag],[])
                ref = independent(keep,testing)
                require(np.allclose(p[j-start],ref,atol=1e-14,rtol=0),"independent fit")
        evals.append(assess(p,y,cuts))
    scores = np.concatenate(evals)
    if not full:
        return scores
    per_subset = scores.mean(axis=1)
    changes,phi = additions(per_subset[:,0],inc)
    size = design.sum(axis=1)
    local = [training[0]]*n
    keep = {i:v for v in local}
    dedup = sum_rows(sum(keep.values(),[]),m)
    naive = sum_rows(sum(local,[]),m)
    require(np.array_equal(dedup,base[0]) and np.array_equal(naive,n*dedup),"duplicates")
    dupe = assess(predict(naive[None],c,r),y,cuts)[0]
    training_count = design@base[:,:8,0].sum(axis=1)
    mean = np.stack([np.column_stack((per_subset,training_count))[size==k].mean(axis=0)
                     for k in range(1,n+1)])
    own = np.array([types[i]==types[j] for j in peers])
    return dict(curve=mean,changes=changes,same=float(phi[own].sum()),other=float(phi[~own].sum()),
                local=scores[0],network=scores[-1],naive=dupe,judgments=len(y))
