"""Independently replay all final episodes from the frozen pool, without saving text."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from time import monotonic
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/f'causal_{s}_20261229') for s in ['bounded','pool','mixcheck']]
from bounded import Q,BoundedMix,regret_bound
from hia import Native
from mixcheck import from_f64
import pool
from pool import check,Family,save,digest
FLOAT=pool.combine


def measure(engine,a,b,labels):
    state,control=BoundedMix(engine),BoundedMix()
    diffs=[[],[]]
    total=[]
    peaks=np.zeros(2)
    cache={}
    saved=0
    def quant(v):
        k=v.tobytes()
        if k not in cache:cache[k]=from_f64(np.exp(v))
        return cache[k]
    for i,(left,right,y) in enumerate(zip(a,b,labels,strict=True),1):
        r,s=quant(left),quant(right)
        full=state.predict(r,s)
        check(full==control.predict(r,s),'integer distribution')
        loss=-math.log(full[y]/Q)
        total.append(loss)
        for j,v in enumerate((left,right)):
            diffs[j].append(loss+float(v[y]))
            peaks[j]=max(peaks[j],sum(diffs[j]))
        state.observe(y)
        control.observe(y)
        check(state.snapshot()==control.snapshot(),'integer posterior')
        if i%37==0:
            state=BoundedMix.restore(state.snapshot(),engine)
            saved+=1
    n=len(labels)
    check(n==2048 and len(state.snapshot())==6,'prefix and storage')
    check(max(peaks)<=float(regret_bound(n,converted_f64=True))+1e-8,'prefix risk')
    return dict(nll=math.fsum(total)/n,peak=float(max(peaks)),restores=saved,n=n)


def run(size,old,new,out):
    check(not out.exists(),'new output')
    tic=monotonic()
    engine=Native()
    path=pool.ROOT/'results'
    exact={r['id']:r['nll'] for r in json.loads((path/'integer.json').read_bytes())['records']}
    if size!='0.1B':path/=size
    totals=json.loads((path/'report.json').read_bytes())
    refs=json.loads((path/'authors.json').read_bytes())
    f=Family(None,size)
    prior,seen=pool.aggregate(f,old)
    check(digest(prior)==totals['source'] and digest(f.h)==totals['backbone'],'source')
    records=[]
    previous=set()
    for doc in pool.checked_reserve():
        captured=[]
        def callback(a,b,y):
            captured.append(None if len(captured)<3 else measure(engine,a,b,y))
            return FLOAT(a,b,y)
        pool.combine=callback
        name=doc['id']
        got=pool.evaluate(f,None,pool.document(new,doc),prior,seen,previous)
        check(len(captured)==4 and got==refs[name],'locked evaluations')
        ref=got[-1]['scores']['sequential']['nll']
        r=captured[-1]
        if size=='0.1B':r['difference_exact']=r['nll']-exact[name]
        records.append(dict(id=name,**r,float_nll=ref,difference=r['nll']-ref))
        print(size,name,monotonic()-tic,flush=True)
    pool.combine=FLOAT
    save(out,dict(size=size,records=records,total_bytes=len(records)*2048,
        components_checked=len(records)*2048*256,
        restores=sum(r['restores'] for r in records),state_bytes=6,
        max_delta=max(abs(a['difference']) for a in records),
        total_bound=float(regret_bound(2048,converted_f64=True)),
        peak=max(r['peak'] for r in records),seconds=monotonic()-tic,
        implementation=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        native=engine.identity))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=('0.1B','0.5B','1B'))
    p.add_argument('old',type=Path)
    p.add_argument('new',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    run(args.size,args.old,args.new,args.out)
