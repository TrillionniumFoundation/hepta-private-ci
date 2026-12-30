"""Post hoc comparison. Give logistic BP the same sparse connections or search via hard thresholding."""
import run
from pathlib import Path
import json,argparse
from time import perf_counter_ns, process_time_ns
import numpy as np
from world import Suite
from shift import training
from compare import held
from sieve import train

def train_bp(x,y,mode,steps,truth):
    a=np.column_stack([x*2.-1,np.ones(len(x))])
    w=np.zeros((a.shape[1],y.shape[1]))
    m=np.zeros_like(w)
    v=np.zeros_like(w)
    mask=truth!=0
    mask[-1]=True
    for t in range(1,steps+1):
        g=a.T@(1/(1+np.exp(-(a@w)))-y)/len(x)
        m=.9*m+.1*g
        v=.999*v+.001*g*g
        w-=.1*m/(1-.9**t)/(np.sqrt(v/(1-.999**t))+1e-8)
        if mode=='given':
            w*=mask
        elif mode=='top3':
            top=np.argsort(-abs(w[:-1]),axis=0,kind='stable')[:3]
            filt=np.zeros_like(mask)
            np.put_along_axis(filt,top,True,axis=0)
            filt[-1]=True
            w*=filt
        else:
            assert mode=='dense'
    w[-1]-=w[:-1].sum(0)
    w[:-1]*=2
    return w

def cube(w,truth):
    # Exhaust every input to either affine function one output at a time.
    match=[]
    for j in range(w.shape[1]):
        s=np.flatnonzero((w[:-1,j]!=0)|(truth[:-1,j]!=0))
        if len(s)>10:
            match.append(None)
            continue
        f=(np.arange(1<<len(s))[:,None]>>np.arange(len(s)))&1
        match.append(int(((f@w[s,j]+w[-1,j]>0)!=(f@truth[s,j]+truth[-1,j]>0)).sum()))
    return match

def main(s):
    x,y=training(s,True)
    truth=train(x,y)
    models={}
    costs={}
    for mode in ('given','top3','dense'):
        for steps in (32,128,512):
            name=f'{mode}_{steps}'
            ts=[]
            for repeat in range(6):
                start=perf_counter_ns()
                cpu=process_time_ns()
                w=train_bp(x,y,mode,steps,truth)
                if repeat:ts.append([perf_counter_ns()-start,process_time_ns()-cpu])
            err=int(((x@w[:-1]+w[-1]>0)!=y).sum())
            match=cube(w,truth)
            costs[name]=dict(elapsed_ns=ts,errors=err,truth_table_differences=match)
            models[name]=[w]
            print(name,err,match,flush=True)
    return dict(costs=costs,test=held(s,models,'test'),extra=held(s,models,'extra'))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.write_text(json.dumps(main(Suite(a.repo)),indent=2,sort_keys=True)+'\n')
