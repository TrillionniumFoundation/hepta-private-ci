"""Exact sensitivity over both continuous, independently uniform sampling phases."""
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np

from cache_tasks import HERE,require
from scale_fit import PRICES,data

LIMIT = 999999
METRICS = ("loss","hits","reads")


def grid(groups,k):
    lengths = [len(g)//math.gcd(len(g),k) for g in groups]
    units = math.lcm(*lengths)
    require(units*max(lengths)<2**63,"grid scale")
    edges = {t*(units//m) for m in lengths for t in range(m)}
    starts = np.asarray(sorted(edges),dtype=np.int64)
    weights = np.diff(np.append(starts,units))
    require((weights>0).all() and weights.sum()==units,"partition")
    local = []
    for group,m in zip(groups,lengths,strict=True):
        positions = ((m*np.arange(k)[None,:]+np.arange(m)[:,None])*len(group))//(m*k)
        rows = np.array([(x,abs(x-y)) for _,x,y in group],dtype=np.int64)[positions]
        index = starts*m//units
        local.append((rows,index))
    return units,weights,local,int(np.searchsorted(2*starts,units,side="right"))-1


def intervals(a,b,p):
    m,n = len(a),len(b)
    lo = np.empty((m,n),dtype=np.int32)
    hi = np.empty_like(lo)
    for l in range(0,m,32):
        x = a[l:l+32]
        r = len(x)
        sample = np.concatenate((np.broadcast_to(x[:,None],(r,n,3,2)),
                                 np.broadcast_to(b[None],(r,n,5,2))),axis=2)
        old,delta = sample[:,:,:,0],sample[:,:,:,1]-p
        # Evaluate every observed candidate and -1. Largest tied input wins.
        loss = np.zeros((r,n),dtype=np.int64)
        cut = np.full((r,n),-1,dtype=np.int64)
        for j in range(8):
            t = old[:,:,j]
            total = np.where(old<=t[:,:,None],delta,0).sum(axis=2)
            use = (total<loss)|((total==loss)&(t>cut))
            loss[use],cut[use] = total[use],t[use]
        lo[l:l+r] = cut
        hi[l:l+r] = np.where(old>cut[:,:,None],old-1,LIMIT).min(axis=2)
    return lo,hi


def curve(rows,p):
    # Column 0 corresponds to threshold -1, then 0 through max x.
    maximum = max(x for _,x,_ in rows)
    diff = np.zeros((maximum+2,3),dtype=np.int64)
    diff[0] = [p*len(rows),sum(abs(x-y)>p for _,x,y in rows),len(rows)]
    for _,x,y in rows:
        d = abs(x-y)
        diff[x+1] += (d-p,1-2*int(d>p),-1)
    return diff.cumsum(axis=0)


def summary(names,weights,wrows):
    return {name:dict(units=weights[name],share=round(weights[name]/wrows,10)) for name in names}


def compute(path,city):
    params = json.loads((HERE/"band_check.json").read_bytes())[city]
    p = PRICES[city]
    a,b,c = [data(path,city,k)[0] for k in "ABC"]
    da,wa,aa,ma = grid(a,3)
    db,wb,bb,mb = grid(b,5)
    require(db*sum(len(v)*max([p]+[abs(x-y) for _,x,y in v]) for v in c)<2**63,"inner product")
    tables = [intervals(x,y,p) for (x,_),(y,_) in zip(aa,bb,strict=True)]
    lines = [curve(test,p) for test in c]
    ref = params["reference"]
    weights,numbers,center = Counter(),Counter(),{}
    hashes = sha256()
    extrema = []
    for l in range(0,len(wa),24):
        w = wa[l:l+24]
        shape = (len(w),len(wb),3)
        original = np.zeros(shape,dtype=np.int64)
        peer = np.zeros_like(original)
        slots = []
        for i,(lo,hi) in enumerate(tables):
            idx = np.ix_(aa[i][1][l:l+len(w)],bb[i][1])
            slots.append((lo[idx],hi[idx]))
        for i,(t,u) in enumerate(slots):
            other = slots[(i+4)%8][0]
            new = np.clip(other,t,u)
            line = lines[i]
            original += line[np.minimum(t+1,len(line)-1)]
            peer += line[np.minimum(new+1,len(line)-1)]
        diff = peer-original
        hashes.update(np.stack([original,peer],axis=2).astype("<i8").tobytes())
        dl,dh,dr = np.moveaxis(diff,2,0)
        require((dr<=0).all(),"same probe actions imply thresholds can only increase")
        old = original[:,:,0]
        v,h,r = np.moveaxis(peer,2,0)
        masks = dict(loss_down=dl<0,loss_up=dl>0,loss_tie=dl==0,unchanged=dr==0,
                     fewer=dr<0,hit_up=dh>0,hit_down=dh<0,
                     joint=(dl<0)&(dh>=0)&(dr<=0),
                     original_fixed=(old<ref["loss"])&(original[:,:,1]>=ref["hits"])&
                                    (original[:,:,2]<=ref["reads"]),
                     peer_fixed=(v<ref["loss"])&(h>=ref["hits"])&(r<=ref["reads"]))
        extrema.append([int(dl.min()),int(dl.max())])
        if l<=ma<l+len(w):
            for label,arr in (("original",original),("same_hour",peer)):
                center[label] = dict(zip(METRICS,map(int,arr[ma-l,mb]),strict=True))
                require(center[label]==params["metrics"][label],"center")
        def integrate(values):
            inner = values@wb
            return sum(int(x)*int(y) for x,y in zip(w,inner,strict=True))
        for key,values in masks.items():
            weights[key] += integrate(values)
        for key,arr in (("original",original),("peer",peer),("delta",diff)):
            for j,col in enumerate(METRICS):
                numbers[key+"_"+col] += integrate(arr[:,:,j])
    units = da*db
    require(weights["loss_down"]+weights["loss_tie"]+weights["loss_up"]==units,"total mass")
    require(weights["fewer"]+weights["unchanged"]==units,"total mass")
    require(center and all(numbers["peer_"+k]-numbers["original_"+k]==numbers["delta_"+k]
                           for k in METRICS),"consistency")
    return dict(axis=[len(wa),len(wb)],cases=len(wa)*len(wb),ticks=[da,db],area=units,
                center=center,events=summary(sorted(weights),weights,units),
                total=numbers,means={k:round(v/units,8) for k,v in numbers.items()},
                extrema=[min(v[0] for v in extrema),max(v[1] for v in extrema)],digest=hashes.hexdigest())


if __name__=="__main__":
    print(json.dumps({k:compute(Path(path),k) for k,path in zip(PRICES,sys.argv[1:],strict=True)},
                     sort_keys=True,indent=2))
