"""Write delayed-feedback mixture weights; execute mixture in native HIA.

Exploratory use of already scored series. No model training on future values.
Only the event at time t can close the forecasts issued at t-4.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import event_alt_affine as week
import event_alt_global as month
from hia_q38 import CarryNative, CarryAssembly,Q,S

H=4
ETA=4.0
SCALE=1024
PAIRS=(('renewal','ema_4'),('renewal','no_memory'),('ema_4','no_memory'))


def load(path,monthly):
    raw=path.read_bytes()
    source=month if monthly else week
    if hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()!=source.BLOB:
        raise ValueError('data identity mismatch')
    stream=io.StringIO(raw.decode('utf-8-sig'))
    if monthly:
        x=[float(row['Average']) for row in csv.DictReader(stream)
           if '2002-01'<=row['Date']<='2025-12']
    else:
        x=[None if r[1].strip().lower() in ('','nan') else float(r[1])
           for r in list(csv.reader(stream))[1:] if r]
    return x,source


def logistic(t):
    e=math.exp(-abs(t))
    return e/(1+e) if t<0 else 1/(1+e)


def test(engine,x,source):
    forecasts={t:v for t,h,v in source.issue(iter(x)) if h==H}
    diff=[[0.]*len(PAIRS) for _ in range(H)]
    pending={}
    carries=[(0,)*20 for _ in range(H)]
    ledger=[]
    for t,actual in enumerate(x):
        lane=t%H
        previous=pending.pop(t,None)
        if previous is not None and actual is not None:
            for k,(p,a,b,c) in enumerate(previous):
                u,v,w=abs(a-actual),abs(b-actual),abs(c-actual)
                diff[lane][k]+=u-v
                ledger.append((k,t,p,u,v,w,(a-b)**2,abs(c-p*a-(1-p)*b)))
        if t not in forecasts:
            continue
        weights=[logistic(-ETA*s) for s in diff[lane]]
        rows=[]
        inputs=[]
        for k,(left,right) in enumerate(PAIRS):
            z=round(S*weights[k])
            inputs += [round(Q*forecasts[t][n]/SCALE) for n in (left,right)]
            rows.append([2*k,2*k+1,z,S-z,0])
        out,carries[lane]=engine.step(inputs+[0]*(32-len(inputs)),
            rows+[[0]*5]*(20-len(rows)),carries[lane])
        pending[t+H]=[(weights[k],forecasts[t][a],forecasts[t][b],out[k]*SCALE/Q)
                      for k,(a,b) in enumerate(PAIRS)]
    report={}
    for k,pair in enumerate(PAIRS):
        rows=[r for r in ledger if r[0]==k]
        n=len(rows)
        p,u,v,w,d2,eps=[math.fsum(r[j] for r in rows) for j in range(2,8)]
        rounding=1.5*SCALE/Q+.5*SCALE/S
        bound=H*math.log(2)/ETA+ETA*d2/8+n*rounding
        if w-min(u,v)>bound+1e-7 or eps>n*rounding:
            raise ArithmeticError('regret/quantization violation')
        report['+'.join(pair)]=dict(n=n,weight_left_mean=p/n,mae_left=u/n,mae_right=v/n,
             mae_mixture=w/n,mae_excess_over_better=(w-min(u,v))/n,mae_excess_bound=bound/n,
             observed_mean_rounding=eps/n)
    return ledger,report


def run(engine,weekly,monthly):
    result={}
    for key,path,mode in [('weekly',weekly,False),('monthly',monthly,True)]:
        x,source=load(path,mode)
        ledger,report=test(engine,x,source)
        for stop in [len(x)//2,3*len(x)//4]:
            if [v for v in ledger if v[1]<stop]!=test(engine,x[:stop],source)[0]:
                raise ValueError('future-dependent scores')
        result[key]=report
    return dict(backend=engine.backend,native_or_reference_calls_including_prefixes=engine.calls,
        eta=ETA,horizon=H,domain=[0,SCALE],results=result)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('weekly',type=Path)
    p.add_argument('monthly',type=Path)
    p.add_argument('--native',action='store_true')
    a=p.parse_args()
    print(json.dumps(run(CarryNative() if a.native else CarryAssembly(),a.weekly,a.monthly),indent=2))
