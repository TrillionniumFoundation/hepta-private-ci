"""Inverse target propagation through original dual-pasting contracts. Forward messages are positive contract walls."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import time
from zipfile import ZipFile

import numpy as np
from scipy.linalg import null_space
from scipy.special import expit,logit
import torch

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from native_credit import NativeReceiver


def load_panel(path,held):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!='c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031':
        raise ValueError('unexpected UCI HAR archive')
    outer=ZipFile(io.BytesIO(raw));data=ZipFile(io.BytesIO(outer.read('UCI HAR Dataset.zip')))
    def split(name):
        def read(key):
            return np.loadtxt(io.BytesIO(data.read(f'UCI HAR Dataset/{name}/{key}_{name}.txt')))
        return read('X'),read('y').astype(int)-1,read('subject').astype(int)
    x,y,sub=split('train');v=np.isin(sub,np.unique(sub)[-4:])
    center=x[~v].mean(0);sd=np.maximum(x[~v].std(0),1e-6)
    normalize=lambda z:np.clip((z-center)/sd,-6.,6.)
    if held:
        xt,yt,st=split('test');return normalize(xt),yt,st
    return normalize(x[~v]),y[~v],sub[~v],normalize(x[v]),y[v],sub[v]


class Chart:
    def __init__(self,table,kind):
        self.kind=kind;self.wall=table['boundary']
        self.x=np.linspace(.12,.68,16385)
        if kind=='identity':return
        c=NativeReceiver(table,'native');z=c.z(self.x)
        if kind=='brownian':z=self.x*c.z(.38)/.38
        from scipy.special import ndtr
        self.h=ndtr(.25-z)+np.exp(.5*z)*ndtr(-z-.25)
        self.values=torch.tensor(self.h,dtype=torch.float64)
        self.lo,self.hi=self.h[-1],self.h[0]
        self.center=logit(self.relative(np.array([.40]))[0])
        eps=1.e-5
        ys=[logit(self.relative(.12+.56*expit(-s))) for s in (-eps,eps)]
        self.scale=float((ys[1]-ys[0])/(2*eps))

    def relative(self,margin):
        return (np.interp(margin,self.x,self.h)-self.lo)/(self.hi-self.lo)

    def send(self,pre):
        return self.wall/(1+.12+.56*expit(-pre))

    def receive(self,wall):
        x=self.wall/wall-1
        if self.kind=='identity':return -logit(np.clip((x-.12)/.56,1e-14,1-1e-14))
        return (logit(np.clip(self.relative(x),1e-14,1-1e-14))-self.center)/self.scale

    def __call__(self,pre):
        return self.receive(self.send(pre))

    def inverse(self,target):
        if self.kind=='identity':return target.copy()
        q=expit(self.center+self.scale*target)
        h=self.lo+(self.hi-self.lo)*q
        x=np.interp(h,self.h[::-1],self.x[::-1])
        return -logit(np.clip((x-.12)/.56,1e-14,1-1e-14))

    def apply_torch(self,s):
        # Piecewise-linear interpolation in the physical margin, then the receiver's readout.
        wall=self.wall/(1+.12+.56*torch.sigmoid(-s))
        x=self.wall/wall-1
        if self.kind=='identity':return -torch.logit(((x-.12)/.56).clamp(1e-14,1-1e-14))
        a=(x-.12)*(16384/.56);i=a.long().clamp(0,16383);u=a-i
        v=self.values[i]+u*(self.values[i+1]-self.values[i])
        q=((v-self.lo)/(self.hi-self.lo)).clamp(1e-14,1-1e-14)
        return (torch.logit(q)-self.center)/self.scale


def parameters(seed):
    r=np.random.default_rng(seed)
    P=r.normal(size=(561,96))/np.sqrt(561);bp=r.normal(0,.1,96)
    M=r.normal(size=(96,6))/np.sqrt(96);bm=r.normal(0,.1,6)
    A=np.linalg.qr(r.normal(size=(6,6)))[0];ba=r.normal(0,.1,6)
    B=np.linalg.qr(r.normal(size=(6,6)))[0];bb=r.normal(0,.1,6)
    return [P,bp,M,bm,A,ba,B,bb]

def prefix(x,w,c):return c(x@w[0]+w[1])

def decode_pre(s,w,c):
    a=c(s);b=c(a@w[4]+w[5])
    return c(b@w[6]+w[7])

def outputs(x,w,c):
    return decode_pre(prefix(x,w,c)@w[2]+w[3],w,c)

def inverse_targets(y,w,c):
    b=np.linalg.solve(w[6].T,(c.inverse(y)-w[7]).T).T
    a=np.linalg.solve(w[4].T,(c.inverse(b)-w[5]).T).T
    return c.inverse(a)


def direct(x,y,xv,yv,w,c):
    t=time.perf_counter();h=prefix(x,w,c);hv=prefix(xv,w,c)
    target=inverse_targets(np.eye(6),w,c);check=abs(decode_pre(target,w,c)-np.eye(6)).max()
    a=h-h.mean(0);labels=np.eye(6)[y];Y=labels-labels.mean(0)
    u,s,vt=np.linalg.svd(a,full_matrices=False);uy=u.T@Y
    options=[];best=None
    for reg in [.1,1.,10.,100.]:
        # Exact factorization: the pullback coefficients equal the ordinary class ridge times six prototypes.
        cls=vt.T@((s/(s*s+reg))[:,None]*uy)
        intercept=labels.mean(0)-h.mean(0)@cls
        fit=[i.copy() for i in w];fit[2]=cls@target;fit[3]=intercept@target
        raw=(hv@cls+intercept)@target
        discrepancy=float(abs(raw-(hv@fit[2]+fit[3])).max())
        scores=decode_pre(raw,fit,c)
        acc=float(np.mean(scores.argmax(1)==yv))
        options.append(dict(reg=reg,accuracy=acc,score_factorization_error=discrepancy))
        if best is None or acc>best[0]:best=(acc,fit,reg)
    return best[1],dict(selected_reg=best[2],validation=options,elapsed_s=time.perf_counter()-t,
                        prototype_reconstruction_max=float(check))

def protected(x,y,w,c,seed):
    rng=np.random.default_rng(seed+300);h=prefix(x,w,c)
    ids=np.concatenate([rng.choice(np.flatnonzero(y==j),2,replace=False) for j in range(6)])
    old=rng.choice(np.setdiff1d(np.arange(len(x)),ids),24,replace=False)
    design=np.c_[h,np.ones(len(h))];U=null_space(design[old])
    parent=np.row_stack([w[2],w[3]]) if hasattr(np,'row_stack') else np.vstack([w[2],w[3]])
    target=np.eye(6)[y[ids]];requested=inverse_targets(target,w,c)
    delta=U@np.linalg.lstsq(design[ids]@U,requested-design[ids]@parent,rcond=1e-11)[0]
    fresh=[a.copy() for a in w];fresh[2]=(parent+delta)[:-1];fresh[3]=(parent+delta)[-1]
    old_out=outputs(x[old],w,c);new_out=outputs(x[old],fresh,c)
    return dict(target_keys=ids.tolist(),protected_keys=old.tolist(),
                freedom=U.shape[1],edit_rank=int(np.linalg.matrix_rank(design[ids]@U)),
                support_error_before=float(abs(outputs(x[ids],w,c)-target).max()),
                support_error_after=float(abs(outputs(x[ids],fresh,c)-target).max()),
                protected_error=float(abs(old_out-new_out).max()),delta_norm=float(np.linalg.norm(delta)))

def bp(x,y,xv,yv,w,c,seed,scope):
    t=time.perf_counter();torch.set_num_threads(1);x=torch.from_numpy(x);target=torch.from_numpy(y)
    xv=torch.from_numpy(xv);rng=np.random.default_rng(seed+777)
    batch=rng.integers(0,len(y),size=(250,128))
    opts=[];best=None
    for lr in [.001,.003]:
        params=[torch.from_numpy(a.copy()).requires_grad_(scope=='all' or i in (2,3)) for i,a in enumerate(w)]
        adam=torch.optim.Adam([p for p in params if p.requires_grad],lr=lr)
        def run(z):
            for i in range(0,8,2):z=c.apply_torch(z@params[i]+params[i+1])
            return z
        for epoch,ids in enumerate(batch,1):
            adam.zero_grad(set_to_none=True);score=run(x[ids])
            loss=torch.nn.functional.cross_entropy(score,target[ids]);loss.backward();adam.step()
            if epoch in (50,100,250):
                with torch.no_grad():acc=float((run(xv).argmax(1).numpy()==yv).mean())
                opts.append(dict(lr=lr,step=epoch,accuracy=acc))
                if best is None or acc>best[0]:best=(acc,[p.detach().numpy().copy() for p in params],lr,epoch)
    return best[1],dict(selected_lr=best[2],selected_step=best[3],validation=opts,elapsed_s=time.perf_counter()-t)

def fit(archive,price,out,seed):
    out.mkdir(parents=True,exist_ok=True);t=time.perf_counter()
    x,y,sub,xv,yv,sv=load_panel(archive,False);read_s=time.perf_counter()-t
    table=json.loads(price.read_bytes());report={};weights={};base=parameters(seed)
    for kind in ['finance','brownian','identity']:
        chart=Chart(table,kind);w,entry=direct(x,y,xv,yv,base,chart)
        name=kind+'_direct';report[name]=entry;weights.update({f'{name}_{i}':a for i,a in enumerate(w)})
        if kind=='finance':
            report[name]['protected']=protected(x,y,w,chart,seed)
            for scope in ('block','all'):
                name=kind+'_'+scope;w,entry=bp(x,y,xv,yv,base,chart,seed,scope)
                report[name]=entry;weights.update({f'{name}_{i}':a for i,a in enumerate(w)})
    dest=out/f'{seed}.npz';np.savez_compressed(dest,**weights)
    meta=dict(seed=seed,arms=report,data_seconds=read_s,fit_n=len(y),dev_n=len(yv),
              fit_subjects=np.unique(sub).tolist(),dev_subjects=np.unique(sv).tolist(),sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
    (out/f'{seed}.dev.json').write_text(json.dumps(meta,indent=2)+'\n')

def test(archive,price,out,seed):
    x,y,subjects=load_panel(archive,True);d=json.loads((out/f'{seed}.dev.json').read_bytes())
    pt=out/f'{seed}.npz'
    assert hashlib.sha256(pt.read_bytes()).hexdigest()==d['sha256']
    table=json.loads(price.read_bytes());saved=np.load(pt);pred={};metrics={}
    for name in d['arms']:
        chart=Chart(table,name.split('_')[0]);w=[saved[f'{name}_{i}'] for i in range(8)]
        z=outputs(x,w,chart);dec=z.argmax(1);pred[name]=dec
        metrics[name]=dict(accuracy=float((dec==y).mean()),subject={str(j):float((dec[subjects==j]==y[subjects==j]).mean()) for j in np.unique(subjects)})
    np.savez_compressed(out/f'{seed}.pred.npz',**pred,y=y,subject=subjects)
    (out/f'{seed}.test.json').write_text(json.dumps(metrics,indent=2)+'\n')

if __name__=='__main__':
    a=argparse.ArgumentParser()
    for k in ['archive','price','out']:a.add_argument(k,type=Path)
    a.add_argument('seed',type=int);a.add_argument('stage',choices=['fit','test'])
    args=a.parse_args();stage=args.stage;del args.stage
    (fit if stage=='fit' else test)(**vars(args))