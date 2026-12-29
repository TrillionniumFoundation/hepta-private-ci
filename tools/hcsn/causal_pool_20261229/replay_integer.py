"""Supplementary final-episode integer audit. The original scores stay sealed."""
import argparse
from pathlib import Path
import json
import hashlib
import sys
import time
import numpy as np
import pool
from pool import ROOT,check,Family,save,digest

sys.path.insert(0,str(ROOT.parent/'causal_mixcheck_20261229'))
from mixcheck import BayesMix,from_f64,Q,regret_bound

FLOAT=pool.combine


def exact(a,b,labels):
    runner=BayesMix()
    total=0.
    risk=np.zeros(2)
    peak=np.zeros(2)
    cache={}
    # Cache only isolated per-expert conversion on an identical vector.
    def quant(v):
        k=v.tobytes()
        if k not in cache: cache[k]=from_f64(np.exp(v))
        return cache[k]
    for left,right,y in zip(a,b,labels,strict=True):
        out=runner.predict(quant(left),quant(right))
        risk-=[left[y],right[y]]
        total-=np.log(out[y]/Q)
        peak=np.maximum(peak,total-risk)
        runner.observe(y)
    check(runner.check_prefix(),'integer ratio')
    bound=float(regret_bound(len(labels),converted_f64=True))
    check(np.all(peak<=bound+1e-8),'observed double check')
    return dict(nll=float(total/len(labels)),max_excess=peak.tolist(),
                exact_terminal=True,max_bits=max(int(q).bit_length() for q in runner.likelihoods))


def run(old,new,out):
    check(not out.exists(),'new output')
    start=time.monotonic()
    totals=json.loads((ROOT/'results/report.json').read_bytes())
    refs=json.loads((ROOT/'results/authors.json').read_bytes())
    f=Family(None)
    prior,seen=pool.aggregate(f,old)
    check(digest(prior)==totals['source'] and digest(f.h)==totals['backbone'],'source')
    records=[]
    previous=set()
    for doc in pool.checked_reserve():
        captured=[]
        def callback(a,b,y):
            captured.append(None if len(captured)<3 else exact(a,b,y))
            return FLOAT(a,b,y)
        pool.combine=callback
        name=doc['id']
        got=pool.evaluate(f,None,pool.document(new,doc),prior,seen,previous)
        check(len(captured)==4 and got==refs[name],'prior locked evaluations')
        ref=got[-1]['scores']['sequential']['nll']
        r=captured[-1]
        records.append(dict(id=name,**r,float_nll=ref,difference=r['nll']-ref))
        print(name,time.monotonic()-start,flush=True)
    pool.combine=FLOAT
    save(out,dict(records=records,total_bytes=len(records)*2048,
        max_delta=max(abs(a['difference']) for a in records),
        total_bound=float(regret_bound(2048,converted_f64=True)),
        peak=max(max(r['max_excess']) for r in records),
        max_bits=max(r['max_bits'] for r in records),seconds=time.monotonic()-start,
        implementation=hashlib.sha256((ROOT.parent/'causal_mixcheck_20261229/mixcheck.py').read_bytes()).hexdigest()))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('old',type=Path)
    p.add_argument('new',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    run(args.old,args.new,args.out)
