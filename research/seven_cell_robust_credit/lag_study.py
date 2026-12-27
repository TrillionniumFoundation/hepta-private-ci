"""Prequential development diagnostics. Fit within-day differences using delayed observations."""
from collections import defaultdict
from datetime import date
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from deferred_check import wire
from hour_numeric import MAX
from scale_audit import check
from settle_split_check import digest
from shrink_study import dataset,ordinal,tseries

PENALTIES = (1,16,64,256,1024,4096)
MODES = ("fixed","delayed","combined")
RULES = [(0,"M8",0)]+list(product((4,9,16),MODES,PENALTIES))


def signals(req):
    (x,n,d,k,z,q),days = tseries(req)
    score = np.minimum(MAX,(4096*d+16384*(x+20))//(n+16)+512*q)
    empirical = (d+4*(x+20)) / (n+16)
    hours = np.array([int(s[11:]) for s,_ in req])
    med = np.zeros_like(x)
    near = np.zeros_like(x)
    week = np.zeros_like(x)
    noise = np.zeros_like(x)
    positions = {(date.fromisoformat(s[:10]).toordinal(),int(s[11:])):i for i,(s,_) in enumerate(req)}
    delayed = defaultdict(list)
    for (num,h),i in positions.items():
        work = (num-1)%7<5
        past = [positions[num-off,h] for off in range(1,29) if (num-off,h) in positions and
                (((num-off-1)%7<5)==work)]
        med[i] = sorted(x[t] for t in past)[(len(past)-1)//2] if past else x[i]
        around = [x[positions[num,j]] for j in (h-2,h-1,h+1,h+2) if (num,j) in positions]
        near[i] = sum(around)//len(around) if around else x[i]
        noise[i] = sum(abs(int(x[t]-med[i])) for t in past)//max(1,len(past))
        if (num-7,h) in positions:
            j = positions[num-7,h]
            delayed[num].append((j,abs(int(x[j]-x[i]))))
            week[i] = abs(x[i]-x[j])
    features = np.stack((x/4,empirical,q,np.maximum(med-x,0),
                         (z+empirical*4)/(k+4),noise,week,abs(x-near),near/4,
                         (hours<10)*empirical,(hours>=16)*empirical,
                         ((hours>=7)&(hours<=9))*empirical,
                         ((hours>=16)&(hours<=19))*empirical,
                         (x>med)*noise,(near>x)*q,np.log1p(x)*5),axis=1)
    return days,score,features,delayed


def sums(f,s,pairs):
    if len(pairs)<2:
        return np.zeros((16,17))
    idx,y = zip(*pairs,strict=True)
    idx = list(idx)
    # Normalize a whole day by an amount determined by the visible features.
    scale = max(10.0,np.mean(s[idx])/4096)
    a = np.column_stack((f[idx],np.array(y)-s[idx]/4096))/scale
    a -= a.mean(0)
    return a[:,:-1].T@a


def trajectories(training,request):
    (data,truth) = training
    d,r,x,_ = signals(data)
    frozen = sum(sums(x,r,[(i,truth[i]) for i in rows]) for _,rows in d)
    days,score,f,delayed = signals(request)
    trace = []
    state = np.zeros_like(frozen)
    for n,rows in days:
        state += sums(f,score,delayed[n])
        trace.append(state.copy())
    trace = np.stack(trace)
    repeats = [len(rows) for _,rows in days]
    tables = {"fixed":np.broadcast_to(frozen,trace.shape),"delayed":trace,"combined":trace+frozen}
    output = [score]
    for width in (4,9,16):
        for mode in MODES:
            sample = tables[mode]
            a = sample[:,None,:width,:width]+np.asarray(PENALTIES)[None,:,None,None]*np.eye(width)
            b = sample[:,None,:width,-1:]
            coeff = np.linalg.solve(a,b)[...,0]
            delta = np.einsum("iqd,id->qi",np.repeat(coeff,repeats,axis=0),f[:,:width])
            output.extend(np.rint(delta*4096+score).clip(0,MAX).astype(np.int64))
    check(len(output)==len(RULES))
    return ordinal(np.asarray(output),days),delayed


def generate(root):
    records = []
    count = 0
    for city,station,b,c,base in dataset(root):
        ix,history = trajectories(b,c[0])
        for pairs in history.values():
            for i,y in pairs:
                check(c[1][i]==y)
                count += 1
        errors = np.array(c[1],np.int64)
        observed = errors[ix]
        hits = 2*(observed>20).sum(1)+int((errors<=20).sum())-ix.shape[1]
        losses = int(errors.sum())-observed.sum(1)+20*ix.shape[1]
        check([int(hits[0]),int(losses[0]),ix.shape[1]]==base[:3])
        delta = np.stack((losses[0]-losses,hits-hits[0]),axis=-1)
        records.append([city,station,delta.tolist()])
    check(len(records)==96)
    return records,count


def study(records,count):
    city = np.array([r[0] for r in records])
    block = np.array([(int(r[1][-4:])-2016)//2 for r in records])
    diff = np.array([r[2] for r in records],np.int64)
    total = diff.sum(0)
    scores = np.stack([diff[city==u].sum(0) for u in range(2)])
    wins = np.stack([(diff[city==u,:,0]>0).sum(0) for u in range(2)])
    panel = np.stack([diff[(city==u)&(block==t)].sum(0) for u in range(2) for t in range(5)])
    good = ((panel[:,:,0]>0)&(panel[:,:,1]>=0)).sum(0)
    order = np.argsort(-total[:,0],kind="stable")
    def report(i):
        return [RULES[i],total[i].tolist(),scores[:,i].tolist(),wins[:,i].tolist(),int(good[i])]
    return dict(released=count,scores=digest(wire(records)),top=[report(i) for i in order[:10]],
                best_by_mode={s:report(next(i for i in order if RULES[i][1]==s)) for s in MODES},
                max_blocks=int(good.max()),all=[report(i) for i in range(len(RULES))])


if __name__=="__main__":
    root,path = map(Path,sys.argv[1:])
    with threadpool_limits(limits=1):
        rows,n = generate(root)
        with path.open("xb") as out:
            out.write(wire(rows))
        print(json.dumps(study(rows,n),separators=(",",":")))
