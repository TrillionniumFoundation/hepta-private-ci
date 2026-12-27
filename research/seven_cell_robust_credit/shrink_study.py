"""Retrospective diagnostic only. Evaluate time-local priors before freezing a new venue."""
from collections import defaultdict
from datetime import date
from itertools import product
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from deferred_check import wire
from fremont_reference import recorded
from hour_numeric import Kernel,MAX
from hour_search import history
from margin_pairs import blocks
from metro_fit import inputs
from scale_audit import check
from settle_split_check import digest

# Pseudo-observations, exact weekday weight, innovation multiplier after normalization.
FAMILY = list(product((1,2,4,8,16,32,64,128),(0,1,3,7),(0,1,2,4,8)))
BASE = FAMILY.index((16,0,1))


def tseries(request):
    hist = defaultdict(list)
    triples,days = [],[]
    for i,(s,x) in enumerate(request):
        day = date.fromisoformat(s[:10])
        group = int(s[11:]),day.weekday()>=5
        k = day.toordinal()
        past = [(d,v) for d,v in hist[group] if k-d<=28]
        values = sorted(v for d,v in past)
        recent = [v for d,v in past if (k-d)%7==0]
        innovation = abs(x-values[(len(values)-1)//2]) if values else 0
        triples.append((x,len(values),sum(abs(x-v) for v in values),len(recent),
                        sum(abs(x-v) for v in recent),innovation))
        if not days or days[-1][0]!=k:
            days.append((k,[]))
        days[-1][1].append(i)
        hist[group] = past+[(k,x)]
    check(all(len(g)<=24 for _,g in days))
    return np.asarray(triples,dtype=np.int64).T,days


def ordinal(scores,days):
    layout = np.full((len(days),24),scores.shape[1],dtype=np.int32)
    pick = np.zeros((len(days),24),dtype=bool)
    for row,(_,group) in enumerate(days):
        layout[row,:len(group)] = group
        pick[row,:len(group)//4] = True
    labels = np.pad(scores,((0,0),(0,1)),constant_values=-1)[:,layout]
    ranks = np.argsort(-labels,kind="stable",axis=2)
    res = np.take_along_axis(layout[None,:,:],ranks,axis=2)[:,pick]
    check(res.max()<scores.shape[1])
    return res


def family(triples,opts):
    x,n,d,k,z,q = triples
    a,b,c = np.asarray(opts,dtype=np.int64).T[:,:,None]
    return np.minimum(MAX,((d+b*z)*4096+a*1024*(x+20))//(n+b*k+a)+q*c*512)


def panel(request,truth):
    t,days = tseries(request)
    scores = family(t,FAMILY)
    positions = ordinal(scores,days)
    loss = np.asarray(truth,dtype=np.int64)[positions]
    saved = loss.sum(1)
    hits = 2*(loss>20).sum(1)
    return np.stack((saved-saved[BASE],hits-hits[BASE]),axis=-1),scores[BASE],positions[BASE]


def dataset(root):
    west,east = recorded("hour_ab_source.json"),recorded("metro_ab.json")
    for city,visible,hidden,control in blocks(root):
        roster,truth = [json.loads(p.read_bytes()) for p in (visible,hidden)]
        check(digest(wire(roster))==control["roster"] and digest(wire(truth))==control["answers"])
        for name,test in sorted(roster["requests"].items()):
            site,year = name.split("_")
            if city:
                _,train,rewards,_ = inputs(root/"metroAB",east,name,"B")
            else:
                data,reasons = history(root/"hourAB",west,site,int(year))
                check(not reasons)
                _,train,labels = data
                rewards = [labels[s] for s,_ in train]
            yield city,name,(train,rewards),(test,truth["answer"][name]),control["records"][name]["scores"]["q_M8" if city else "M8"]


def generate(root,path):
    timer = clock()
    rows = []
    for city,name,b,c,base in dataset(root):
        feat = []
        for p,(data,loss) in enumerate((b,c)):
            scores,_,choices = panel(data,loss)
            if p:
                mask = set(choices.tolist())
                hit = sum((i in mask)==(v>20) for i,v in enumerate(loss))
                total = sum(20 if i in mask else v for i,v in enumerate(loss))
                check([hit,total,len(mask)]==base[:3])
            feat.append(scores.tolist())
        rows.append([city,name,*feat])
    check(len(rows)==96)
    with path.open("xb") as fd:
        fd.write(wire(rows))
    print(clock()-timer,digest(path.read_bytes()),file=sys.stderr)


def analyze(path):
    rows = json.loads(path.read_bytes())
    values = np.array([v[2:] for v in rows],np.int64)
    years = np.array([int(v[1][-4:]) for v in rows])
    places = np.array([v[0] for v in rows])
    out = {}
    for city in (0,1,2):
        active = places==city if city<2 else places>=0
        scores = values[active].sum(0)
        future = values[active,1]
        report = []
        for i in np.argsort(-scores[1,:,0],kind="stable")[:8]:
            report.append([FAMILY[i],scores[:,i].tolist(),int((future[:,i,0]>0).sum())])
        choice = int(np.argmax(scores[0,:,0]))
        inds = np.argmax(values[active,0,:,0],axis=1)
        adaptive = future[np.arange(len(future)),inds]
        out[city] = dict(top=report,best_B=[FAMILY[choice],scores[:,choice].tolist()],
                         station=[adaptive.sum(0).tolist(),int((adaptive[:,0]>0).sum())])
    panel = np.stack([values[(places==city)&((years-2016)//2==i),1].sum(0) for city in (0,1) for i in range(5)])
    paid = ((panel[:,:,0]>0)&(panel[:,:,1]>=0)).sum(0)
    out["summary"] = [int(paid.max()),int((paid==10).sum()),[FAMILY[i] for i in np.where(paid==paid.max())[0][:10]]]
    return out


if __name__=="__main__":
    root,file = map(Path,sys.argv[1:])
    generate(root,file)
    print(json.dumps(analyze(file),sort_keys=False,separators=(",",":")))
