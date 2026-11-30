"""A resolution-independent branch/trunk operator with finite-contract random features and a direct readout."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
from scipy.special import ndtr

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from native_credit import NativeReceiver

ARMS=('native','brownian','tanh','linear','mean')
REGS=(.1,1.,10.,100.)
WIDTHS=(64,256)


def basis(n,k):
    j=np.arange(1,k);edges=np.arange(n+1)/n
    integrals=np.sin(np.pi*edges[:,None]*j)/(np.pi*j)
    return np.column_stack([np.ones(n),np.sqrt(2)*n*np.diff(integrals,axis=0)])

def average(y,n):
    m=y.shape[-1]
    if m%n==0:return y.reshape(len(y),n,m//n).mean(-1)
    old=np.arange(m+1)/m;new=np.arange(n+1)/n
    mat=n*np.maximum(0,np.minimum(new[1:,None],old[None,1:])-np.maximum(new[:-1,None],old[None,:-1]))
    assert np.max(abs(mat.sum(1)-1))<1e-13
    return y@mat.T

def sensors(x,n):
    u=average(x,n);m=u.mean(1,keepdims=True)
    u=(u-m)/np.maximum(u.std(1,keepdims=True),1e-4)
    s=u@basis(n,32)/n
    # The constant mode of a centered signal is identically zero.
    return s[:,1:]

class Dictionary:
    def __init__(self,table,seed):
        rng=np.random.default_rng(seed)
        self.w=rng.normal(size=(31,256))/np.sqrt(31);self.b=rng.normal(0,.5,size=256)
        self.B=table['boundary'];c=NativeReceiver(table,'native')
        self.x=np.linspace(.12,.68,16385)
        z=c.z(self.x);cb=self.x*c.z(.38)/.38
        self.h={name:ndtr(.25-q)+np.exp(.5*q)*ndtr(-q-.25) for name,q in [('native',z),('brownian',cb)]}
    def features(self,raw,kind):
        if kind=='linear':return raw
        if kind=='mean':return np.zeros((len(raw),1))
        v=raw@self.w+self.b
        if kind=='tanh':return np.tanh(v)
        x=.40-.27*np.tanh(v);wall=1.38*self.B/(1+x)
        return np.interp(1.38*self.B/wall-1,self.x,self.h[kind])


def get_scores(truth,pred):
    err=np.mean((truth-pred)**2,axis=1)
    u=truth-truth.mean(1,keepdims=True);v=pred-pred.mean(1,keepdims=True)
    den=np.linalg.norm(u,axis=1)*np.linalg.norm(v,axis=1)
    cor=np.full(len(err),np.nan);np.divide(np.sum(u*v,axis=1),den,out=cor,where=den>1e-10)
    return err,cor


def fit(args):
    out=args.out;d=np.load(args.panel);x=d['ecg'].astype('f8');y=d['ppg'].astype('f8')
    tr=np.flatnonzero(d['partition']==0);va=np.flatnonzero(d['partition']==1)
    table=json.loads(args.price.read_bytes());bank=Dictionary(table,args.seed)
    raw=sensors(x[tr],64);rawval=sensors(x[va],64)
    m=raw.mean(0);sd=np.maximum(raw.std(0),1e-6)
    raw=(raw-m)/sd;rawval=(rawval-m)/sd
    source=average(y[tr],64);val=average(y[va],64)
    trunk=basis(64,48)
    co=np.linalg.lstsq(trunk,source.T,rcond=1e-12)[0].T
    target=co-co.mean(0);weights={'sensor_mean':m,'sensor_std':sd};report={}
    for arm in ARMS:
        t=time.perf_counter();h=bank.features(raw,arm);v=bank.features(rawval,arm)
        hm=h.mean(0);hs=np.maximum(h.std(0),1e-8);h=(h-hm)/hs;v=(v-hm)/hs
        candidates=[];best=None
        for width in (WIDTHS if arm in ('native','brownian','tanh') else [h.shape[1]]):
            u,s,vt=np.linalg.svd(h[:,:width],full_matrices=False);uy=u.T@target
            for reg in (REGS if arm!='mean' else [1.]):
                w=vt.T@((s/(s*s+reg))[:,None]*uy)
                pred=(v[:,:width]@w+co.mean(0))@trunk.T;loss=float(get_scores(val,pred)[0].mean())
                candidates.append(dict(width=width,lambda_=reg,dev_MSE=loss))
                if best is None or loss<best[0]:best=(loss,width,reg,w.copy())
        mse,width,reg,w=best
        weights[arm+'_w']=w/hs[:width,None];weights[arm+'_b']=co.mean(0)-hm[:width]@weights[arm+'_w']
        report[arm]=dict(selected=dict(width=width,lambda_=reg,dev_MSE=mse),candidates=candidates,fit_seconds=time.perf_counter()-t)
    dest=out/f'{args.seed}.npz';np.savez_compressed(dest,**weights)
    meta=dict(seed=args.seed,train_n=len(tr),development_n=len(va),models=report,
              selected_sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
    (out/f'{args.seed}.dev.json').write_text(json.dumps(meta,indent=2)+'\n')

def test(args):
    out=args.out;d=np.load(args.panel);idx=np.flatnonzero(d['partition']==2)
    x=d['ecg'][idx].astype('f8');y=d['ppg'][idx].astype('f8')
    bank=Dictionary(json.loads(args.price.read_bytes()),args.seed)
    dest=out/f'{args.seed}.npz';dev=json.loads((out/f'{args.seed}.dev.json').read_bytes())
    assert hashlib.sha256(dest.read_bytes()).hexdigest()==dev['selected_sha256']
    w=np.load(dest);arrays={'subject':d['subject'][idx],'start':d['start'][idx],'record':d['record'][idx]};res={}
    for n in [32,64,128,256]:
        raw=(sensors(x,n)-w['sensor_mean'])/w['sensor_std']
        for arm in ARMS:
            W=w[arm+'_w'];h=bank.features(raw,arm)[:,:W.shape[0]]
            co=h@W+w[arm+'_b']
            for m in [64,93,256]:
                k=f'{arm}_{n}_{m}';pred=co@basis(m,48).T
                err,cor=get_scores(average(y,m),pred)
                arrays[k+'_mse']=err;arrays[k+'_cor']=cor
                res[k]=dict(MSE=float(err.mean()),mean_correlation=float(np.nanmean(cor)) if np.any(np.isfinite(cor)) else None,
                            defined_correlation=int(np.isfinite(cor).sum()))
                if n==64 and m==256 and arm=='native':arrays['held_pred_native_at256']=pred.astype('f4')
            # Coarse measurements of the *same predicted function* equal nested fine cell averages.
            fine=co@basis(256,48).T;coarse=co@basis(64,48).T
            res[f'{arm}_{n}_nested_error']=float(abs(average(fine,64)-coarse).max())
    np.savez_compressed(out/f'{args.seed}.pred.npz',**arrays)
    (out/f'{args.seed}.test.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for a in ['panel','price','out']:p.add_argument(a,type=Path)
    p.add_argument('seed',type=int);p.add_argument('stage',choices=['fit','test'])
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);(fit if a.stage=='fit' else test)(a)