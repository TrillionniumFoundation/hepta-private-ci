"""The gate sees the prefix and the frozen experts. It never sees the upcoming byte."""
from dataclasses import dataclass
import numpy as np

from ..suffix import counts_by_order,merge
from ..data import END,BOS,require,VOCAB


def rows(table,h):
    k,v,_,_ = table
    lo = np.searchsorted(k,h<<9)
    hi = np.searchsorted(k,(h+1)<<9)
    lengths = hi-lo
    a = np.zeros((len(h),VOCAB))
    pos = np.arange(lengths.sum())+np.repeat(lo-np.cumsum(lengths)+lengths,lengths)
    a[np.repeat(np.arange(len(h)),lengths),k[pos]&511] = v[pos]
    return a


def experts(table,h):
    prev = h&511
    features = [np.ones(len(h)),prev==BOS,prev==32,prev==((h>>9)&511),
                (prev>=48)&(prev<=57),(prev>=97)&(prev<=122),prev>127]
    p = (table[0]+1/256)/(table[0].sum()+257/256)
    for i in range(1,6):
        count = rows(table[i],h&((1<<(i*9))-1))
        n = count.sum(axis=1)
        p = (count+16*p)/(n[:,None]+16)
        features.extend([np.log1p(n)/16,np.log1p(np.count_nonzero(count,axis=1))/6,
                         count.max(axis=1)/np.maximum(n,1),n==0,p.max(axis=1)])
        if i==2:
            two = p
    a,b = p,(count+16*two)/(n[:,None]+16)
    d = a-b
    dd = np.einsum("ij,ij->i",d,d)
    bb = np.einsum("ij,ij->i",b,b)
    bd = np.einsum("ij,ij->i",b,d)
    features.extend([dd,bb,bd,b.max(axis=1),a[:,END],b[:,END],np.abs(d).sum(axis=1)])
    require(np.allclose(a.sum(axis=1),1) and np.allclose(b.sum(axis=1),1) and
            np.all((a>0)&(b>0)),"distribution")
    return np.column_stack(features),b,d,dd,bb,bd


@dataclass
class Fold:
    x: np.ndarray
    scale: np.ndarray
    target: np.ndarray
    offset: np.ndarray
    group: np.ndarray
    weight: np.ndarray
    base: np.ndarray
    diff: np.ndarray

    def append(self,other):
        data = {}
        for key,v in vars(self).items():
            w = getattr(other,key)
            if key=="group":
                w = w+len(self.x)
            data[key] = np.concatenate([v,w])
        return Fold(**data)


def project(table,query,weight,chunk=2048,*,statistics=True):
    require(np.all(query[1:]>query[:-1]) and len(query)>0 and len(weight)==len(query)
            and np.all(weight>0),"transitions")
    h,first,inv = np.unique(query>>9,return_index=True,return_inverse=True)
    inv = inv.ravel()
    n = np.add.reduceat(weight,first)
    stops = np.r_[first,len(query)]
    base,diff = np.empty(len(query)),np.empty(len(query))
    features,scale,target,offset = [],[],[],[]
    for j in range(0,len(h),chunk):
        s = slice(stops[j],stops[min(len(h),j+chunk)])
        x,b,d,dd,bb,bd = experts(table,h[j:j+chunk])
        ii = inv[s]-j
        label = query[s]&511
        base[s] = b[ii,label]
        diff[s] = d[ii,label]
        features.append(x)
        if not statistics:
            continue
        # Only these two position-weighted sums depend on which byte was emitted.
        yd = np.bincount(ii,weights=weight[s]*diff[s])
        yb = np.bincount(ii,weights=weight[s]*base[s])
        length = n[j:j+chunk]
        scale.append(length*dd)
        target.append(yd-length*bd)
        offset.append(length*(1+bb)-2*yb)
    return Fold(*(np.concatenate(k) if k else np.empty(0) for k in (features,scale,target,offset)),inv,weight,base,diff)


def train(owners,*,statistics=True):
    bank = None
    for j,held in enumerate(owners):
        others = owners[:j]+owners[j+1:]
        part = project(counts_by_order(merge(others)),*held,statistics=statistics)
        bank = part if bank is None else bank.append(part)
    require(np.isfinite(bank.x).all() and np.all(bank.scale>=0) and
            bank.weight.sum()==9885096,"bank totals")
    return bank
