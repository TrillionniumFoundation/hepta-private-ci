"""Fit first-event likelihood with current/history or fixed HCSN features and test sealed heads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
from scipy.special import expit

ROOT=Path(__file__).resolve().parent
EXTERNAL=ROOT.parent/'allen_external'
REF=EXTERNAL/'working/reference'
sys.path.insert(0,str(REF))
from score import features
from clock import summarize, paired
from kernel import Kernel

ARMS=('glm','history','american_put','no_put_force','tanh')
RIDGES=(1e-5,1e-4,1e-3)
WINDOW=40

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write_json(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
    tmp.replace(path)

def history(raw):
    fast,medium,slow=raw[:,2],raw[:,3],raw[:,4]
    a=raw[:,11]
    return np.column_stack((np.maximum(medium-80,0),np.maximum(medium-180,0),
        np.maximum(fast-slow,0),np.maximum(slow-fast,0),medium*a,fast*raw[:,8],
        slow*raw[:,10],np.exp(-.005*np.expm1(a)/.080)))

def risk(y):
    usable=len(y)//WINDOW*WINDOW
    v=y[:usable].reshape(-1,WINDOW)
    m=np.cumsum(v,axis=1)-v==0
    out=np.zeros(len(y),bool)
    out[:usable]=m.ravel()
    return out

def read_panel(records,data,arm,kernel,scaling):
    parts=[];labels=[];masks=[];blocks=[];donor_at=[];windows={};pos=0
    for rec in records:
        donor=int(rec['donor']);windows[donor]=0
        path=data/f"{donor}-{rec['specimen']}.npz"
        if sha(path)!=rec['compressed_sha256']:raise ValueError('unexpected source array')
        with np.load(path,allow_pickle=False) as z:
            for i,s in enumerate(rec['sweeps']):
                raw,y=features(z[f'current{i}'].astype(float),z[f'counts{i}'])
                current=np.clip((raw-scaling['mean'])/scaling['scale'],-8,8)
                if arm=='history':
                    add=history(raw)
                elif arm=='glm':
                    add=None
                else:
                    add=kernel(current,arm)
                x=current if add is None else np.column_stack((current,add))
                blocks.append((donor,i,pos,pos+len(y),s['stimulus']));pos+=len(y)
                windows[donor]+=len(y)//WINDOW
                parts.append(x);labels.append(y);masks.append(risk(y));donor_at.append(np.full(len(y),donor,dtype=np.int64))
    return np.concatenate(parts),np.concatenate(labels),np.concatenate(masks),np.concatenate(donor_at),blocks,windows

def design(raw,avg=None,sd=None):
    if avg is None:
        avg=raw[:,12:].mean(0);sd=np.maximum(raw[:,12:].std(0),1e-6)
    extra=np.clip((raw[:,12:]-avg)/sd,-8,8)
    return np.column_stack((np.ones(len(raw)),raw[:,:12],extra)),avg,sd

def fit_ridge(x,y,w,ridge):
    start=time.perf_counter();reg=np.full(x.shape[1],ridge);reg[0]=0
    b=np.zeros(x.shape[1]);prev=np.average(y,weights=w);b[0]=np.log(prev/(1-prev)); trace=[]
    def objective(coef):
        eta=x@coef
        return w@(np.logaddexp(0,eta)-y*eta)+.5*(reg*coef)@coef
    for i in range(60):
        eta=x@b;p=expit(eta);g=x.T@(w*(p-y))+reg*b
        f=float(objective(b));ng=float(np.max(abs(g)));trace.append([f,ng])
        if ng<2e-9:break
        h=x.T@(x*(w*p*(1-p))[:,None])+np.diag(reg)
        d=np.linalg.solve(h,g); descent=g@d
        factor=1.
        while objective(b-factor*d)>f-1e-4*factor*descent and factor>2**-24:
            factor*=.5
        if factor<=2**-24:raise ArithmeticError('Newton convergence')
        b-=factor*d
    else:raise ArithmeticError('Newton convergence')
    return b,dict(iterations=i,objective=f,max_gradient=ng,trace=trace,seconds=time.perf_counter()-start)

def probabilities(x,b):
    return np.clip(expit(x@b),1e-12,1-1e-12)

def score(p,y,m,don,blocks,nwin):
    results=summarize(-np.log1p(-p),y,blocks,WINDOW)
    for d,r in results.items():
        idx=m&(don==d);z=np.where(y[idx]>0,-np.log(p[idx]),-np.log1p(-p[idx]))
        assert abs(z.sum()/nwin[d]-r['nll'])<2e-10
    return {str(d):{k:r[k] for k in ('n','hits','nll','cdf_mse','censor_rate','discarded_bins')} for d,r in results.items()}

def average(rows,k):
    return float(np.mean([v[k] for v in rows.values()]))

def bind():
    names=('weights.npz','contract.npz','native.cpp','kernel.py','clock.py','score.py')
    return {**{str(p):sha(REF/p) for p in names},'endpoint.py':sha(Path(__file__)),'protocol':sha(ROOT/'PROTOCOL.zh.md')}

def fit(old):
    co=json.loads((old/'data/cohort.json').read_text())
    start=time.perf_counter();kernel=Kernel();fits={};weights={}
    scale=dict(np.load(REF/'weights.npz'))
    for arm in ARMS:
        panels=[read_panel([r for r in co['selected'] if r['split']==role],old/'data',arm,kernel,scale) for role in ('train','dev')]
        train,y,m,g,blocks,nwin=panels[0]
        xt,avg,sd=design(train);weights[arm+'_mean']=avg;weights[arm+'_sd']=sd
        xd=design(panels[1][0],avg,sd)[0]
        ys,gs=y[m],g[m];xm=xt[m];w=np.empty(len(ys))
        for d,n in nwin.items():w[gs==d]=1/(len(nwin)*n*WINDOW)
        options=[];betas=[];clock=time.perf_counter()
        for ridge in RIDGES:
            b,row=fit_ridge(xm,ys,w,ridge)
            pred=probabilities(xd,b);evals=score(pred,*panels[1][1:])
            opts=dict(ridge=ridge,dev_nll=average(evals,'nll'),**row)
            options.append(opts);betas.append(b)
        k=int(np.argmin([r['dev_nll'] for r in options]));weights[arm+'_beta']=betas[k]
        fits[arm]=dict(selected=k,candidates=options,head_parameters=len(b),train_windows=sum(nwin.values()),train_at_risk_bins=len(ys),training_donors=sorted(nwin),development_donors=sorted(panels[1][5]),solve_and_dev_seconds=time.perf_counter()-clock)
        print(arm,k,options[k]['dev_nll'],flush=True)
        del panels,xt,xm,xd,train
    np.savez(ROOT/'weights.npz',**weights)
    write_json(ROOT/'seal.json',dict(binding=bind(),old_cohort_sha256=sha(old/'data/cohort.json'),weights_sha256=sha(ROOT/'weights.npz'),fitting_and_development_seconds=time.perf_counter()-start,arms=fits))

def evaluate(metadata,data,out):
    seal=json.loads((ROOT/'seal.json').read_text());assert seal['binding']==bind() and seal['weights_sha256']==sha(ROOT/'weights.npz')
    records=[r for r in json.loads(metadata.read_text())['records'] if r['status']=='ok']
    k=Kernel();weights=dict(np.load(ROOT/'weights.npz'));scale=dict(np.load(REF/'weights.npz'));rows={};summary={}
    for arm in ARMS:
        raw,*layout=read_panel(records,data,arm,k,scale)
        x=design(raw,weights[arm+'_mean'],weights[arm+'_sd'])[0]
        rows[arm]=score(probabilities(x,weights[arm+'_beta']),*layout)
        summary[arm]={f:average(rows[arm],f) for f in ('nll','cdf_mse','censor_rate')}
        del raw,x
    contrast={a:{metric:paired(rows['american_put'],rows[a],metric) for metric in ('nll','cdf_mse')} for a in ARMS if a!='american_put'}
    write_json(out,dict(source_sha256=sha(metadata),seal_sha256=sha(ROOT/'seal.json'),windows=sum(r['n'] for r in rows['glm'].values()),first_events=sum(r['hits'] for r in rows['glm'].values()),donors=len(records),summary=summary,physical_minus_control=contrast,per_donor=rows))
    print(json.dumps(summary),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();sp=ap.add_subparsers(dest='command',required=True)
    f=sp.add_parser('fit');f.add_argument('old',type=Path)
    e=sp.add_parser('score');e.add_argument('metadata',type=Path);e.add_argument('data',type=Path);e.add_argument('out',type=Path)
    args=ap.parse_args()
    if args.command=='fit':fit(args.old)
    else:evaluate(args.metadata,args.data,args.out)
