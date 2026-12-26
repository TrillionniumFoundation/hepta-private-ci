"""Exploratory limits on cross-day transfer, using the exact offset distribution."""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

from band_phase import LIMIT,METRICS,curve,grid,intervals
from cache_tasks import HERE,require
from scale_fit import PRICES,data


def signals(rows,low,high,p):
    # Compare retaining only the new interval against paying for every item in it.
    gain = np.zeros(low.shape,np.int64)
    biggest = np.zeros_like(gain)
    for section in rows:
        for j in range(section.shape[-2]):
            x = section[...,j,0]
            value = np.where((x>low)&(x<=high),p-section[...,j,1],0)
            gain += value
            biggest = np.maximum(biggest,value)
    return gain,gain>biggest


def run(src,name):
    p = PRICES[name]
    a,b,c = [data(src,name,k)[0] for k in "ABC"]
    da,wa,aa,ma = grid(a,3)
    db,wb,bb,mb = grid(b,5)
    require(db*sum(len(v)*max([p]+[abs(x-y) for _,x,y in v]) for v in c)<2**63,"inner product")
    matrices = [intervals(x,y,p) for (x,_),(y,_) in zip(aa,bb,strict=True)]
    curves = [curve(test,p) for test in c]
    raw = {}
    center = {}
    for l in range(0,len(wa),24):
        weight = wa[l:l+24]
        pairs,probes = [],[]
        for i,(lo,hi) in enumerate(matrices):
            x,y = aa[i],bb[i]
            s,t = x[1][l:l+len(weight)],y[1]
            idx = np.ix_(s,t)
            pairs.append((lo[idx],hi[idx]))
            probes.append((x[0][s][:,None],y[0][t][None,:]))
        delta = {}
        for i,(lo,hi) in enumerate(pairs):
            j = (i+4)%8
            new = np.clip(pairs[j][0],lo,hi)
            gain,stable = signals(probes[j],lo,new,p)
            _,source = signals(probes[i],np.full_like(lo,-1),lo,p)
            tail = hi==LIMIT
            supported = (gain>0)
            never_miss = np.logical_and(*[(v[...,1]<=p).all(axis=-1) for v in probes[i]])
            masks = dict(peer=new>lo,coverage=supported,delete_one=stable,
                         both=stable&source,open_tail=tail,tail_and_support=tail&supported,
                         tail_and_stable=tail&stable,clean=never_miss,clean_supported=never_miss&supported,
                         clean_stable=never_miss&stable)
            line = curves[i]
            change = line[np.minimum(new+1,len(line)-1)]-line[np.minimum(lo+1,len(line)-1)]
            for mode,gate in masks.items():
                if mode not in delta:
                    delta[mode] = np.zeros_like(change)
                delta[mode] += change*gate[:,:,None]
        def integrate(v):
            return sum(int(x)*int(y) for x,y in zip(weight,v@wb,strict=True))
        for mode,u in delta.items():
            d,h,r = np.moveaxis(u,2,0)
            stats = raw.setdefault(mode,Counter())
            require((r<=0).all(),"monotone")
            for key,v in dict(loss=d,hits=h,reads=r,better=d<0,worse=d>0,
                              changed=r<0,joint=(d<0)&(h>=0)).items():
                stats[key] += integrate(v)
            if l<=ma<l+len(weight):
                center[mode] = list(map(int,u[ma-l,mb]))
    prior = json.loads((HERE/"band_phase.json").read_bytes())[name]
    for metric in METRICS:
        require(raw["peer"][metric]==prior["total"]["delta_"+metric],"replication")
    require(raw["peer"]["joint"]==prior["events"]["joint"]["units"],"joint")
    return dict(area=da*db,center=center,units=raw,
                means={k:{t:round(v/(da*db),8) for t,v in r.items()} for k,r in raw.items()})


if __name__=="__main__":
    print(json.dumps({k:run(Path(f),k) for k,f in zip(PRICES,sys.argv[1:],strict=True)},
                     sort_keys=True,indent=2))
