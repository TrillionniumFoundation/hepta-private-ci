"""Probe 46 simple temporal modifications of A16 on fully disclosed development periods."""
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import median_low
import sys

import numpy as np

from deferred_check import wire
from fremont_reference import YEARS,direct
from scale_audit import check
from settle_split_check import digest


def variants(x,values):
    prior = (x+20)/4
    def shrink(items,a):
        return (sum(items)+a*prior)/(len(items)+a)
    key = shrink([abs(v-x) for age,v in values],16)
    extra = {"x":prior}
    for width in (7,14,28):
        recent = [v for age,v in values if age<=width]
        weekly = [abs(x-v) for age,v in values if age%7==0 and age<=width]
        mid = median_low(recent) if recent else x
        mu = sum(recent)/len(recent) if recent else x
        dev = [abs(x-v) for v in recent]
        types = {"short":shrink(dev,4),"rel":shrink(dev,8),
                 "med":abs(x-mid),"peak":max(0,x-mid),"dip":max(0,mid-x),
                 "avg":abs(x-mu),"up":max(0,x-mu),"down":max(0,mu-x),
                 "load":mu/4,"vol":shrink([abs(v-mu) for v in recent],4),
                 "week":shrink(weekly,1)}
        extra.update({s+str(width):v for s,v in types.items()})
    return key,extra


def features(folder,year,phase):
    rows = sorted(t for g in direct(folder,year,phase)[0] for t in g)
    days,past = defaultdict(list),defaultdict(list)
    for stamp,x,y in rows:
        t,h = date.fromisoformat(stamp[:10]),int(stamp[11:])
        g = (h,t.weekday()>=5)
        n = t.toordinal()
        values = [(n-j,v) for j,v in past[g] if n-j<=28]
        key,extra = variants(x,values)
        past[g].append((n,x))
        days[t].append((h,x,abs(x-y),key,extra))
    for batch in days.values():
        for h,x,d,key,v in batch:
            for k in (1,2,3):
                near = [(x1,p1) for h1,x1,_,p1,_ in batch if 0<abs(h-h1)<=k]
                m = max(len(near),1)
                u = sum(other for other,_ in near)/m
                v[f"near{k}"] = sum(s for _,s in near)/m
                v[f"context{k}"] = sum(abs(x-other) for other,_ in near)/m
                v[f"low{k}"] = max(0,u-x)
                v[f"high{k}"] = max(0,x-u)
            check(len(v)==46)
    return list(days.values())


def sweep(folder,phase):
    book = defaultdict(list)
    totals,partial = [],[]
    for year in YEARS:
        data = features(folder,year,phase)
        sample = [day for day in data if len(day)==24]
        partial.append(len(data)-len(sample))
        x = np.array([[v[2] for v in d] for d in sample])
        r = np.array([[v[3] for v in d] for d in sample])
        def get(v):
            idx = np.argsort(-np.floor(v*4096),axis=-1,kind="stable")[...,:6]
            values = np.take_along_axis(np.broadcast_to(x,v.shape),idx,axis=-1)
            return np.stack([np.sum(values,axis=(-2,-1)),2*np.sum(values>20,axis=(-2,-1))],axis=-1)
        previous = get(r)
        hits = x.size-(x>20).sum()-6*len(sample)+previous[1]
        loss = x.sum()+120*len(sample)-previous[0]
        totals.append([int(hits),int(loss),6*len(sample)])
        weights = np.array([-8,-4,-2,-1,1,2,4,8,16,32],dtype=np.int64)
        for label in sample[0][0][-1]:
            vals = np.array([[v[-1][label] for v in d] for d in sample])
            v = get(r[None,:,:]+weights[:,None,None]*vals[None,:,:]/8)-previous
            for w,delta in zip(weights,v,strict=True):
                book[label+":"+str(w)].append(delta)
    report = {}
    for k,items in book.items():
        a = np.array(items)
        report[k] = [*a.sum(0).tolist(),*(a>0).sum(0).tolist(),*a[:7].sum(0).tolist(),*a[7:].sum(0).tolist()]
    return dict(changes=report,trace=digest(wire({k:np.array(v).tolist() for k,v in book.items()})),
                baseline=totals,partial_days=partial)


if __name__=="__main__":
    sys.stdout.buffer.write(wire({p:sweep(Path(sys.argv[1]),p) for p in "BC"}))
