"""Second exact integration via rational midpoints, sorted prefix fits and calendar lookups."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np

from scale_audit import HERE,check,source


def phases(groups,k):
    cuts = {Fraction(1)}
    for g in groups:
        cuts.update(Fraction(k*j,len(g))%1 for j in range(len(g)))
    edges = sorted(cuts)
    scale = math.lcm(*(v.denominator for v in edges))
    lengths = np.array([int(scale*(b-a)) for a,b in zip(edges,edges[1:])],dtype=np.int64)
    mids = [(a+b)/2 for a,b in zip(edges,edges[1:])]
    out = []
    for rows in groups:
        options = {}
        indices = []
        for point in mids:
            sample = tuple(rows[int((point+j)*len(rows)/k)][1:] for j in range(k))
            indices.append(options.setdefault(sample,len(options)))
        out.append((np.asarray(list(options),dtype=np.int64),np.asarray(indices)))
    return lengths,out


def optima(x,y,p):
    # Sort eight observations and minimize cumulative change from refreshing them all.
    m,n = len(x),len(y)
    pair = np.empty((m,n,2),dtype=np.int32)
    for j in range(0,n,32):
        v = y[j:j+32]
        r = len(v)
        train = np.concatenate((np.repeat(x[:,None,:,:],r,axis=1),
                                np.repeat(v[None,:,:,:],m,axis=0)),axis=2)
        order = np.argsort(train[...,0],axis=-1)
        old,answer = [np.take_along_axis(train[...,c],order,axis=2) for c in (0,1)]
        sums = (np.abs(old-answer)-p).cumsum(axis=2)
        sums[:,:,:-1][old[:,:,:-1]==old[:,:,1:]] = 10**9
        ix = 7-np.argmin(sums[:,:,::-1],axis=2)
        ix[sums.min(axis=2)>0] = -1
        border = np.pad(old,((0,0),(0,0),(1,1)),constant_values=(-1,1000000))
        for h in range(2):
            pair[:,j:j+r,h] = np.take_along_axis(border,(ix+1+h)[:,:,None],axis=2)[:,:,0]-h
    return pair


def lookup(rows,p):
    x = np.array(sorted((x,abs(x-y)) for _,x,y in rows))
    size = int(max(x[:,0]))
    rank = np.searchsorted(x[:,0],np.arange(-1,size+1),side="right")
    tail = len(rows)-rank
    errors = np.r_[0,x[:,1].cumsum()]
    correct = np.r_[0,(x[:,1]<=p).cumsum()]
    cost = p*tail+errors[rank]
    hits = correct[rank]+tail-(correct[-1]-correct[rank])
    return np.stack([cost,hits,tail],axis=1)


def audit(path,city,price):
    original = json.loads((HERE/"band_phase.json").read_bytes())[city]
    (a,b,c),_ = source(path,city)
    wa,ia = phases(a,3)
    wb,ib = phases(b,5)
    A,B = map(int,(sum(wa),sum(wb)))
    check([len(wa),len(wb)]==original["axis"] and [A,B]==original["ticks"])
    tables = [optima(g[0],h[0],price) for g,h in zip(ia,ib,strict=True)]
    curves = [lookup(rows,price) for rows in c]
    base = json.loads((HERE/"band_check.json").read_bytes())[city]["reference"]
    events = Counter()
    detail = [[0,0,0] for _ in a]
    totals = [[0,0,0] for _ in range(2)]
    digest = sha256()
    def weight(x,first):
        # Sum over the innermost axis in int64 and the other in arbitrary precision.
        return sum(int(v)*int(q) for v,q in zip(first,np.einsum("ij,j->i",x,wb,dtype=np.int64),
                                                 strict=True))
    check(B*sum(sum(max(price,abs(x-y)) for _,x,y in group) for group in c)<2**63)
    for start in range(0,len(wa),31):
        first = wa[start:start+31]
        rows = [arr[g[1][start:start+31,None],h[1][None,:],:]
                for arr,g,h in zip(tables,ia,ib,strict=True)]
        block = np.zeros((len(first),len(wb),2,3),dtype=np.int64)
        for i,v in enumerate(rows):
            same = rows[i+4 if i<4 else i-4][:,:,0]
            choice = np.maximum(v[:,:,0],np.minimum(v[:,:,1],same))
            pair = np.stack([v[:,:,0],choice],axis=2)+1
            ratings = curves[i][np.minimum(pair,len(curves[i])-1)]
            block += ratings
            for j in range(3):
                detail[i][j] += weight(ratings[:,:,1,j]-ratings[:,:,0,j],first)
        digest.update(block.astype("<i8").tobytes())
        for k in range(2):
            for j in range(3):
                totals[k][j] += weight(block[:,:,k,j],first)
        lo,hi = block[:,:,0],block[:,:,1]
        def fixed(matrix):
            return (matrix[:,:,0]<base["loss"]) & (matrix[:,:,1]>=base["hits"]) & (matrix[:,:,2]<=base["reads"])
        improve = hi[:,:,0]<lo[:,:,0]
        hit = hi[:,:,1]>=lo[:,:,1]
        fewer = hi[:,:,2]<lo[:,:,2]
        check((hi[:,:,2]<=lo[:,:,2]).all())
        for key,mask in dict(joint=improve & hit,loss_down=improve,loss_up=hi[:,:,0]>lo[:,:,0],
                             loss_tie=hi[:,:,0]==lo[:,:,0],unchanged=~fewer,fewer=fewer,
                             hit_up=hi[:,:,1]>lo[:,:,1],hit_down=~hit,
                             original_fixed=fixed(lo),peer_fixed=fixed(hi)).items():
            events[key] += weight(mask,first)
    check(digest.hexdigest()==original["digest"])
    check(events=={k:v["units"] for k,v in original["events"].items()})
    for j,m in enumerate(("loss","hits","reads")):
        check(sum(v[j] for v in detail)==original["total"]["delta_"+m])
        for k,label in enumerate(("original","peer")):
            check(totals[k][j]==original["total"][label+"_"+m])
    return dict(digest=digest.hexdigest(),area=A*B,slot_totals=detail,
                slot_means=[[round(v/(A*B),6) for v in row] for row in detail])


if __name__=="__main__":
    print(json.dumps({k:audit(Path(sys.argv[j]),k,p)
                      for j,k,p in ((1,"washington",20),(2,"seoul",100))},sort_keys=True,indent=2))
