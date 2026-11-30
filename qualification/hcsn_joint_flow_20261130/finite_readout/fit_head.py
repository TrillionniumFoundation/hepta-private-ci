"""Finite globally descending output-block updates from a direct readout."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.linalg import cho_factor,cho_solve
from scipy.optimize import brentq
from scipy.special import logsumexp,softmax
from threadpoolctl import threadpool_limits


def updates(x,y,lam,stop,calibrate,wanted):
    now=perf_counter()
    mean=x.mean(axis=0);n,d=x.shape;xc=x-mean;yy=np.eye(10)[y];ym=yy.mean(axis=0)
    gram=xc.T@xc
    w=np.linalg.solve(gram+lam*np.eye(d),xc.T@(yy-ym))
    b=ym.copy()
    logits=xc@w+b;scale0=calibrate(logits,y)
    w=(w-w.mean(axis=1,keepdims=True))*scale0;b=(b-b.mean())*scale0
    logits=xc@w+b
    out={};history=[]
    factor=cho_factor(.5*gram+lam*np.eye(d),lower=True)
    for t in range(stop+1):
        obj=float((logsumexp(logits,axis=1)-logits[np.arange(n),y]).sum()+.5*lam*np.sum(w*w))
        if history and obj>history[-1]['objective']+1e-9:raise RuntimeError("objective increased")
        history.append(dict(t=t,objective=obj))
        if t in wanted:
            out[t]=(w.copy(),b-mean@w,perf_counter()-now)
        if t==stop:break
        r=yy-softmax(logits,axis=1);u=cho_solve(factor,xc.T@r-lam*w);v=2*r.mean(axis=0)
        dv=xc@u+v
        pg0=lam*np.sum(w*u);pg1=lam*np.sum(u*u);truth=dv[np.arange(n),y]
        def line(a):
            return float((np.sum(softmax(logits+a*dv,axis=1)*dv,axis=1)-truth).sum()+pg0+a*pg1)
        high=64.
        a=high if line(high)<=0 else brentq(line,0.,high,xtol=1e-11,rtol=1e-11)
        history[-1]['step_size']=a
        w+=a*u;b+=a*v;logits+=a*dv
    return out,history


def main():
    ap=argparse.ArgumentParser();ap.add_argument("convex",type=Path);ap.add_argument("cache",type=Path);ap.add_argument("mode",choices=("float","2","8"))
    ap.add_argument("--out",type=Path,default=Path("results"));args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(args.convex.resolve()));from compare import metrics,calibration
    with np.load(args.cache) as f:
        tr=f['x']; held=f['test'];mean=f['mean'];sd=f['sd'];feature_s=float(f['source_feature_s'])
    y=np.repeat(np.arange(10),660); target=np.repeat(np.arange(10),220);rng=np.random.default_rng(734)
    ix=np.concatenate([rng.choice(np.flatnonzero(y==k),132,replace=False) for k in range(10)])
    train=np.ones(len(y),bool);train[ix]=False
    if args.mode!='float':
        h=2**int(args.mode)-1;start=perf_counter()
        np.multiply(tr,h,out=tr);np.rint(tr,out=tr);tr/=h;feature_s+=perf_counter()-start
        held=np.rint(held*h)/h
    budgets=(0,1,2,4,8,16);lams=(.01,1.,100.);candidates=[];train_hist={}
    with threadpool_limits(limits=1):
        start=perf_counter()
        for lam in lams:
            paths,hist=updates(tr[train],y[train],lam,max(budgets),calibration,budgets)
            train_hist[str(lam)]=hist
            for t in budgets:
                w,b,elapsed=paths[t];t0=perf_counter();p=tr[ix]@w+b;a=calibration(p,y[ix]);m=metrics(p,y[ix],a)
                candidates.append(dict(lam=lam,t=t,scale=a,score=m,fit_s=elapsed,cal_s=perf_counter()-t0))
        search=perf_counter()-start
        winners=[min([r for r in candidates if r['t']==t],key=lambda r:(r['score']['ce'],r['lam'])) for t in budgets]
        winner=min(winners,key=lambda r:(r['score']['ce'],r['t'],r['lam']))
        results=[];final_hist={};weights={'train_mean':mean,'train_sd':sd}
        for lam in sorted(set(v['lam'] for v in winners)):
            stops=[z['t'] for z in winners if z['lam']==lam]
            paths,hist=updates(tr,y,lam,max(stops),calibration,stops);final_hist[str(lam)]=hist
            for t in stops:
                v=next(r for r in winners if r['t']==t);w,b,refit=paths[t];scale=v['scale'];pred=held@w+b
                result=metrics(pred,target,scale)
                fixed_time=feature_s+sum(c['fit_s']+c['cal_s'] for c in candidates if c['t']==t)+refit
                results.append(dict(t=t,lam=lam,scale=scale,held=result,full_refit_s=refit,fixed_budget_total_s=fixed_time))
                if t==winner['t']:
                    weights.update(w=w,b=b,scale=np.asarray(scale))
        results.sort(key=lambda v:v['t']);res=next(v for v in results if v['t']==winner['t'])
    wfile=args.out/(args.mode+'-selected.npz');np.savez_compressed(wfile,**weights)
    payload=dict(mode=args.mode,source_hash=sha256(Path(__file__).read_bytes()).hexdigest(),weight_digest=sha256(wfile.read_bytes()).hexdigest(),
             candidates=candidates,subset_objective_history=train_hist,all_source_objective_history=final_hist,fixed_budgets=results,selected=res,
             joint_budget_and_penalty_search_s=search,joint_total_s=feature_s+search+res['full_refit_s'])
    (args.out/(args.mode+'.json')).write_text(json.dumps(payload,indent=2)+"\n")
    print(args.mode,winner['t'],winner['lam'],res['held']['correct'],res['held']['ce'],payload['joint_total_s'],flush=True)


if __name__=="__main__":main()
