"""Within-day centered fitting for a fixed number of paid positions."""
from collections import defaultdict
from datetime import date,timedelta
import json
import os
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from deferred_check import wire
from hour_numeric import MAX
from scale_audit import check
from settle_split_check import digest
from shrink_study import dataset,ordinal,tseries

WIDTH = (7,17,35)
RIDGE = (32,512,8192)
GAIN = (1,2,4,8)
CODES = [(w,r,k) for w in WIDTH for r in RIDGE for k in GAIN]


def holiday(d):
    return int((d.month==9 and d.weekday()==0 and d.day<=7) or
               (d.month==11 and d.weekday()==3 and 22<=d.day<=28) or
               (d.month==11 and d.weekday()==4 and 23<=d.day<=29) or
               (d.month==12 and d.day>=24))


def context(request):
    (x,n,ds,k,z,q),days = tseries(request)
    s = np.minimum(MAX,(4096*ds+16384*(x+20))//(n+16)+512*q)
    h = np.array([int(t[11:]) for t,_ in request])
    med,disp,week,previous = [np.zeros(len(h),np.float64) for _ in range(4)]
    by_group = defaultdict(list)
    for day,indices in days:
        for i in indices:
            g = ((day-1)%7>=5,h[i])
            history = [(t,v) for t,v in by_group[g] if day-t<=28]
            vals = sorted(v for _,v in history)
            med[i] = vals[(len(vals)-1)//2] if vals else x[i]
            disp[i] = sum(abs(v-med[i]) for v in vals)/max(1,len(vals))
            other = [v for t,v in history if (day-t)%7==0]
            week[i] = (sum(other)+2*med[i])/(2+len(other))
            previous[i] = next((v for t,v in history if t+7==day),x[i])
            by_group[g] = history+[(day,x[i])]
    columns = []
    cuts = []
    for t,ix in days:
        now = date.fromordinal(t)
        a,b,c,v,w,r = x[ix],med[ix],s[ix]/4096,disp[ix],week[ix],h[ix]
        norm = max(10,c.mean())
        down = np.maximum(0,b-a)
        up = np.maximum(0,a-b)
        near = np.interp(np.arange(24),r,a)
        adj = (np.roll(near,-1)[r]+np.roll(near,1)[r])/2
        scale = (a.mean()+8)/(b.mean()+8)
        common = np.clip(scale,.3,2)
        prior = previous[ix]
        gap = a-w
        p = (a+1)**.5
        work = int(now.weekday()<5)
        early,late,mid = (r>=6)&(r<=10),(r>=15)&(r<=19),(r>=11)&(r<=14)
        age = (now.month-9)/3
        basic = [c,a/4,down,up,v,abs(gap),abs(a-prior)]
        more = [gap,prior/4,adj/4,abs(a-adj),p,abs(a-b*common),c*work,
                down*(1-common),up*(common-1),v*(common-1)]
        extra = [early*c,late*c,mid*c,early*down,late*down,early*up,late*up,
                 early*work*b/4,late*work*b/4,c*age,down*age,up*age,
                 c*holiday(now),down*holiday(now-timedelta(days=7)),
                 c*(now.weekday()==4),c*(now.weekday()==0),
                 (a-b)*np.sign(adj-a),c*(now.weekday()==5)]
        features = np.column_stack(basic+more+extra)
        check(features.shape==(len(ix),WIDTH[-1]))
        columns.append(features)
        cuts.append(norm)
    return days,s,np.vstack(columns),np.array(cuts)


def moments(rec,y,focus=False):
    days,s,x,scales = rec
    truth = np.array(y)
    obs = np.column_stack((x,truth-s/4096))
    portions = []
    for (_,idx),unit in zip(days,scales,strict=True):
        q = len(idx)//4
        if not q:
            continue
        if focus:
            order = np.argsort(-s[idx],kind="stable")
            idx = [idx[k] for k in order[max(0,q-3):q+3]]
        block = obs[idx]/unit
        portions.append(block-block.mean(axis=0))
    if not portions:
        return np.zeros((WIDTH[-1]+1,)*2)
    values = np.vstack(portions)
    return values.T@values


def coefficients(m):
    out = []
    for w in WIDTH:
        for r in RIDGE:
            beta = np.linalg.solve(m[:w,:w]+r*np.eye(w),m[:w,-1])
            out.extend([np.pad(beta*g/8,(0,WIDTH[-1]-w)) for g in GAIN])
    return np.stack(out)


def trial(rec,labels,weights):
    d,s,x,_ = rec
    raw = s+np.rint(4096*(weights@x.T))
    check(np.isfinite(raw).all())
    ix = ordinal(np.vstack([s,np.clip(raw,0,MAX)]),d)
    costs = np.array(labels)[ix]
    goals = np.column_stack((costs.sum(1),2*(costs>20).sum(1)))
    return goals[1:]-goals[0]


def study(root,out):
    hist = []
    for city,key,_,(req,y),base in dataset(root):
        rec = context(req)
        hist.append((city,int(key[-4:]),key,rec,y,[moments(rec,y,p) for p in (False,True)]))
    panel = []
    for year in range(2018,2026):
        for city in range(2):
            samples = [(key,rec,y) for c,yr,key,rec,y,_ in hist if yr==year and city==c]
            for mode in ("own","other","both"):
                for j in range(2):
                    fit = sum(mats[j] for c,yr,_,_,_,mats in hist if yr<year and
                              (mode=="both" or (city==c)==(mode=="own")))
                    weights = coefficients(fit)
                    for key,rec,y in samples:
                        panel.append([city,year,key,mode,j,trial(rec,y,weights).tolist()])
    with out.open("xb") as stream:
        stream.write(wire(panel))
    rows = []
    for mode in ("own","other","both"):
        for j in range(2):
            sample = [x for x in panel if x[3:5]==[mode,j]]
            periods = np.array([x[0]*4+(x[1]-2018)//2 for x in sample])
            values = np.array([x[-1] for x in sample])
            grouped = np.stack([values[periods==i].sum(0) for i in range(8)])
            for u,code in enumerate(CODES):
                blocks = grouped[:,u]
                totals = [blocks[:4].sum(0).tolist(),blocks[4:].sum(0).tolist()]
                won = int(((blocks[:,0]>0)&(blocks[:,1]>=0)).sum())
                valid = sum(l>0 and hits>=0 for l,hits in totals)
                rows.append(dict(code=[mode,j,*code],totals=totals,won=won,valid=valid,
                                 wins=int((values[:,u,0]>0).sum()),blocks=blocks.tolist()))
    ranked = sorted(rows,key=lambda r:(-r["valid"],-r["won"],-r["wins"]))
    east = sorted(rows,key=lambda r:(-sum(a>0 and b>=0 for a,b in r["blocks"][4:]),
                        -r["totals"][1][0]))
    return dict(n=len(rows),grid=len(panel),trace=digest(wire(panel)),
                both=sum(x["valid"]==2 for x in rows),all=sum(x["won"]==8 for x in rows),
                rank=ranked[:10],east=east[:6])


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(study(*map(Path,sys.argv[1:])),separators=(",",":")))
