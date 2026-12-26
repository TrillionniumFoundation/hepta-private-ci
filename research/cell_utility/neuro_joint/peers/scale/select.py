"""Local validation with frozen task models. No score labels in choose()."""
import math
import numpy as np

from hia_online.check import require
from .counts import assess,membership,predict,sum_rows


def minimum(loss,allowed):
    idx = np.asarray(allowed,dtype=int)
    tied = idx[loss[idx]<=np.min(loss[idx])+1e-12]
    return min(map(int,tied),key=lambda k:(k.bit_count(),k))


def choose(loss):
    size,t = loss.shape
    n = (size-1).bit_length()
    require(size==1<<n and n>0 and t and np.all((loss>=0)&(loss<=1)),"validation")
    avg = loss.mean(axis=1)
    winner = minimum(avg,np.arange(size))
    limited = minimum(avg,[k for k in range(size) if k.bit_count()<=2])
    greedy = 0
    while greedy<size-1:
        near = [greedy|(1<<i) for i in range(n) if not greedy&(1<<i)]
        best = minimum(avg,near)
        if avg[best]>=avg[greedy]-1e-12:
            break
        greedy = best
    radius = math.sqrt(2*math.log(2*size/.05)/t)
    eligible = min(avg[0],avg[-1])-avg[winner]>radius
    selected = dict(local=0,full=size-1,best=winner,limited=limited,
                    greedy=greedy,safe=winner if eligible else 0)
    weights = np.ones(size)/size
    for task in loss.T:
        weights *= np.exp(-task/2)
        weights /= weights.sum()
    return selected,weights,radius,bool(eligible)


def table(base,records):
    c,r,y = map(np.concatenate,zip(*records,strict=True))
    cut = np.cumsum([0]+[len(a[2]) for a in records[:-1]])
    inc = membership(len(base)-1)
    active,inverse = np.unique(np.r_[c,r],return_inverse=True)
    keys = np.split(inverse,2)
    flat = base[:,active].reshape(len(base),-1)
    counts = flat[0]+inc@flat[1:]
    probabilities = predict(counts.reshape(len(inc),-1,2),*keys)
    return probabilities,assess(probabilities,y,cut),y,cut


def sign_agreement(x,y):
    size = len(x)
    n = (size-1).bit_length()
    m = np.zeros((3,3),dtype=int)
    for j in range(n):
        left = np.flatnonzero((np.arange(size)&(1<<j))==0)
        right = left+(1<<j)
        def codes(s):
            d = s[left]-s[right]
            return np.where(d>1e-12,0,np.where(d< -1e-12,2,1))
        np.add.at(m,(codes(x),codes(y)),1)
    return m


def evaluate(panels,m,i,shift):
    peers = [i]+[j for j in range(12) if j!=i]
    batch = [[panels[t][j] for t in range(48) if (t+shift)%12==j] for j in peers]
    base = np.stack([sum_rows(v,m) for v in batch])
    x,v,y,cut = table(base,[b[i] for b in panels[48:57]])
    validation = v[:,:,0]
    selected,weights,radius,allowed = choose(validation)
    require(not allowed and radius>1,"sample budget")
    omitted = [choose(np.delete(validation,k,axis=1))[0] for k in range(9)]
    # No mask can be revised once the held-out scores are loaded.
    f,w,target,segments = table(base,[b[i] for b in panels[57:]])
    scores = w[:,:,0]
    oracle = minimum(scores.mean(axis=1),np.arange(len(w)))
    rows = {}
    for k,a in {**selected,"oracle":oracle}.items():
        rows[k] = dict(tasks=w[a],valid=v[a,:,0].mean(),degree=a.bit_count())
        if k in selected:
            masks = [b[k] for b in omitted]
            rows[k].update(matches=sum(r==a for r in masks),
                           unchanged=len(set(masks+[a]))==1,
                           shared=int(np.bitwise_and.reduce(masks+[a])).bit_count())
    rows["mix"] = dict(tasks=assess((weights@f)[None],target,segments)[0],
                       valid=assess((weights@x)[None],y,cut)[0,:,0].mean(),degree=11)
    return rows,sign_agreement(validation.mean(axis=1),scores.mean(axis=1)),radius
