"""Independent NumPy replay. No imports of the packing or CUDA code."""
from collections import defaultdict
from datetime import date
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from fremont_reference import YEARS,direct,recorded
from scale_audit import check

CONFIG = list(product(range(0,769,4),(0,1,2,3,4,6,8,12,16,24,32,48,64,96,128),
                      [0,1,2,4,8,16,32,64,128,256,1024]))


def sequence(folder,year):
    samples = {stamp:(x,abs(y-x)) for group in direct(folder,year,"C")[0] for stamp,x,y in group}
    by_day = defaultdict(list)
    seen = defaultdict(list)
    for s,(x,d) in sorted(samples.items()):
        dt = date.fromisoformat(s[:10])
        t = dt.toordinal()
        hist = seen[s[11:],dt.isoweekday()<6]
        dev = [abs(v-x) for r,v in hist if t-r<=28]
        num = 4096*(sum(dev)+4*(x+20))
        key = num//(16+len(dev))
        by_day[t].append((-key,s,d))
        hist.append((t,x))
    check(len(by_day)==115)
    return [[[-(k//1024),d] for k,s,d in sorted(g)] for g in by_day.values()]


def replay(days,caps):
    config = np.asarray(CONFIG,dtype=np.int32).T[:,None,:]
    offset,feedback,slack = config
    q = np.asarray(caps,dtype=np.int32)[:,None]
    count = np.zeros((3,len(CONFIG)),dtype=np.int32)
    hit = np.zeros_like(count)
    loss = np.zeros_like(count)
    witnesses = []
    for t,day in enumerate(days):
        check(len(day)==24)
        # numpy searches in rising order, keeping exact threshold ties unselected.
        key,err = np.asarray(day,dtype=np.int32).T
        price = offset+feedback*(count-q*t//115)
        desire = 24-np.searchsorted(key[::-1].copy(),price,side="right").astype(np.int32)
        anchor = q*(t+1)//115
        target = np.minimum(np.maximum(count+desire,anchor-slack),anchor+slack)
        new = np.clip(target,q-(len(days)-1-t)*24,q)
        k = new-count
        check(0<=k.min() and k.max()<=24 and np.all(np.abs(new-anchor)<=slack))
        witnesses.append(k.astype(np.uint8))
        cost = np.r_[0,np.cumsum(err)]
        successes = np.r_[0,np.cumsum(err>20)]
        hit += 24-k-successes[-1]+2*successes[k]
        loss += 20*k+cost[-1]-cost[k]
        count = new
    check(np.all(count==q))
    return np.stack([hit,loss,count],axis=-1),np.stack(witnesses)


def summary(a):
    groups = {"early":a[:7],"late":a[7:],"all":a}
    def best(arr):
        order = np.lexsort((-arr[:,0],arr[:,1]))
        return int(order[0])
    totals = {role:rows.sum(axis=0) for role,rows in groups.items()}
    zero = [i for i,t in enumerate(CONFIG) if not t[2]]
    check(np.all(a[:,zero,:]==a[:,[0],:]))
    def row(i):
        return dict(index=i,rule=list(CONFIG[i]),**{k:v[i].tolist() for k,v in totals.items()},
                    better_years=int((a[:,i,1]<a[:,0,1]).sum()),
                    nonregress_years=int((a[:,i,0]>=a[:,0,0]).sum()))
    def dominates(i):
        return (i[:,1]<i[0,1]) & (i[:,0]>=i[0,0])
    active = dominates(totals["early"])&dominates(totals["late"])
    original = ((totals["early"][:,0]>=13788)&(totals["late"][:,0]>=10208)&
                (totals["early"][:,1]<=327932)&(totals["late"][:,1]<=224741))
    out = dict(fixed=row(0),winners={role:row(best(arr)) for role,arr in totals.items()},
               improves_both=int(active.sum()),original_targets=int(original.sum()))
    chosen = best(totals["early"])
    out["first_to_second"] = dict(selected=chosen,years=a[:,chosen,:].tolist())
    index = best(totals["all"])
    return out,[*CONFIG[index],*totals["all"][index].tolist()]


def run(folder):
    spec = recorded("hour_pack.json")
    caps = np.array(spec["quota"]).T
    h = sha256()
    all_scores,all_picks = [],[]
    for year,ceilings in zip(YEARS,caps,strict=True):
        data = sequence(folder,year)
        h.update(np.asarray(data,dtype="<u2").tobytes())
        outcome,counts = replay(data,ceilings.tolist())
        all_scores.append(outcome)
        all_picks.append(counts)
    check(h.hexdigest()==spec["input_sha256"])
    scores = np.stack(all_scores,axis=1).astype("<i4")
    selected = np.stack(all_picks,axis=2)
    check(list(scores.shape)==[3,12,len(CONFIG),3] and list(selected.shape)==[115,3,12,len(CONFIG)])
    table = {}
    winners = []
    for lane,arr in zip(("original","constant","quarter"),scores,strict=True):
        info,candidate = summary(arr)
        table[lane] = info
        winners.append(candidate)
    old = recorded("hour_develop.json")["periods"]["all"]
    check(table["original"]["fixed"]["all"]==old["same"]["A16"])
    check(table["quarter"]["fixed"]["all"]==old["quarter"]["A16"])
    return dict(metrics=table,common=dict(input=h.hexdigest(),shape=list(scores.shape),
                grid=len(CONFIG),actions=sha256(selected.tobytes()).hexdigest(),
                summary=sha256(scores.tobytes()).hexdigest(),best=winners))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
