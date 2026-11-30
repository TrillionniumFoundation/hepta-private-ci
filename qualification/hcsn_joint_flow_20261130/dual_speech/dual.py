"""Matched 8-bit spoken-digit tests with actual finite-maturity equity and same-wall put."""
import argparse
from hashlib import sha256
import importlib.util
import json
from math import exp,expm1,sqrt
from pathlib import Path
import sys
from time import perf_counter
from zipfile import ZipFile

import numpy as np
from scipy.special import expit,ndtr
from threadpoolctl import threadpool_limits


def load(path):
    spec=importlib.util.spec_from_file_location('native_'+path.stem,path)
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    return mod


class Equity:
    """Vectorized exact Green and Gaussian moment evaluations on the baseline interval."""
    def __init__(self,pricing,put):
        self.ref=p=pricing.Prices(pricing.Contract());self.put=put
        self.F=p.terms(0.);self.G=p.terms(p.q)
        self.recovery=p.p.recovery*p.boundary/p.p.maturity-p.c/p.q
        self.k=(1-p.p.tax)*p.p.coupon-expm1(-p.q*p.p.maturity)*(p.par-p.c/p.q)
        self.m=self.gaussian(-p.gamma,0.)
        self.ends_e=self.equity(np.array([.01,.56]));self.ends_q=put(np.array([.01,.56]),p.boundary,p.gamma)
    def gaussian(self,s,x):
        p=self.ref
        def h(terms):
            total=0
            for b,a in terms:
                k=s+b;d=a-x;z=d/p.width
                if abs(k)<1e-13:
                    mom=d*ndtr(z)+p.width*np.exp(-.5*z*z)/np.sqrt(2*np.pi)
                else:
                    mom=(ndtr(z)-np.exp(-k*d+.5*(k*p.width)**2)*ndtr(z-k*p.width))/k
                total+=np.exp(-b*x)*mom
            return total
        return -p.A*h(self.F)+self.recovery*h(self.G)
    def equity(self,x):
        p=self.ref;v=p.gamma;u=p.eta
        px=p.p.payout*p.boundary
        left=px*np.exp(x)*(-np.expm1(-(v+1)*x))/(v+1)+self.k*np.expm1(-v*x)/v+np.exp(-v*x)*self.m-self.gaussian(-v,x)
        right=px*np.exp(x)/(u-1)-self.k/u+self.gaussian(u,x)
        return (left+right)/p.speed
    def normalized(self,x):
        c=self.equity(x);p=self.ref
        q=self.put(x,p.boundary,p.gamma)
        return (c-self.ends_e[0])/(self.ends_e[1]-self.ends_e[0]),(q-self.ends_q[1])/(self.ends_q[0]-self.ends_q[1])
    def check(self):
        p=self.ref
        x=np.r_[np.linspace(.01,.56,257),np.random.default_rng(131).uniform(.01,.56,255)]
        e=self.equity(x);reference=np.array([p.equity(a) for a in x])
        qc=self.put(x,p.boundary,p.gamma);qr=np.array([float(self.put(a,p.boundary,p.gamma)) for a in x])
        return dict(count=len(x),boundary=p.boundary,max_abs_equity=float(abs(e-reference).max()),
                    max_abs_put=float(abs(qc-qr).max()),equity_minmax=self.ends_e.tolist(),put_values_at_endpoints=self.ends_q.tolist())


def matrix(data,mu,sd,kind,curve):
    n=len(data);out=np.empty((n,260));t=np.geomspace(.01,1,5);sig=.23;drift=.08-.02-.5*sig**2
    for i in range(0,n,64):
        standardized=(data[i:i+64]-mu)/sd
        x=(.01+.55*expit(standardized)).reshape(-1,4,4,13).transpose(0,1,3,2)
        u=(x-.01)/.55
        if kind=="chebyshev5":
            v=2*u-1;prev=np.ones_like(v);cur=v;channels=[]
            for j in range(1,6):
                channels.append(.5*(cur+1));prev,cur=cur,2*v*cur-prev
            obs=np.stack(channels,axis=-1)
        else:
            times=t if kind=="cdf5" else t[[0,2,4]]
            a=drift*np.sqrt(times)/sig;z=x[...,None]/(sig*np.sqrt(times))
            observed=ndtr(-z-a)+np.exp(-2*z*a)*ndtr(-z+a)
            if kind=="cdf5":obs=observed
            else:
                if kind=="cdf3_zero":extras=(np.zeros_like(x),np.zeros_like(x))
                elif kind=="cdf3_power":extras=(u,u*u)
                elif kind=="cdf3_prices":extras=curve.normalized(x)
                elif kind.startswith("scaled_"):
                    extra=np.roll(standardized,-1,axis=2)
                    scale=(.75+.5*expit(extra)).reshape(-1,4,4,13).transpose(0,1,3,2)
                    wall=(scale-.75)/.5
                    if kind in ("scaled_prices","scaled_wall_put"):
                        ref=curve.ref; q=scale*curve.put(x,ref.boundary,ref.gamma)
                        qlo=.75*curve.ends_q[1];qhi=1.25*curve.ends_q[0]
                        q=(q-qlo)/(qhi-qlo)
                        if kind=="scaled_prices":
                            e=scale*curve.equity(x);elo=.75*curve.ends_e[0];ehi=1.25*curve.ends_e[1]
                            extras=((e-elo)/(ehi-elo),q)
                        else:extras=(wall,q)
                    elif kind=="scaled_raw":extras=(wall,scale*u/1.25)
                    elif kind=="scaled_poly":extras=(scale*u*u/1.25,scale*(1-u)**2/1.25)
                    else:raise ValueError(kind)
                else:raise ValueError(kind)
                obs=np.concatenate((observed,np.stack(extras,axis=-1)),axis=-1)
        raw=obs.mean(axis=3)
        if raw.min() < -5e-12 or raw.max()>1+5e-12:raise ArithmeticError("unexpected normalized range")
        out[i:i+64]=np.rint(np.clip(raw,0,1)*255).reshape(len(standardized),260)/255
    return out


def main():
    ap=argparse.ArgumentParser();ap.add_argument("convex",type=Path);ap.add_argument("finite",type=Path)
    ap.add_argument("archive",type=Path);ap.add_argument("pricing",type=Path);ap.add_argument("put",type=Path)
    ap.add_argument("kind",choices=("cdf5","cdf3_zero","cdf3_power","cdf3_prices","chebyshev5","scaled_prices","scaled_wall_put","scaled_raw","scaled_poly"))
    ap.add_argument("--out",type=Path,default=Path("results"));args=ap.parse_args()
    out=args.out;out.mkdir(parents=True,exist_ok=True)
    for p in (args.convex,args.finite):sys.path.insert(0,str(p.resolve()))
    from compare import load_rows,metrics,calibration
    from fit_head import updates
    for file,digest in ((args.pricing,"fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35"),
                        (args.put,"f95f801fb0f80933bd3058ced4f40f1aafe9c8f9e5a0b0daabd843d53960c7ac"),
                        (args.archive,"3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d")):
        if sha256(file.read_bytes()).hexdigest()!=digest:raise ValueError(f"hash mismatch {file}")
    curve=Equity(load(args.pricing),load(args.put).common_wall_put)
    validation=curve.check()
    if validation["max_abs_equity"]>2e-10:raise ArithmeticError(validation)
    with ZipFile(args.archive) as src:
        tr=load_rows(src,"Train_Arabic_Digit.txt",6600);te=load_rows(src,"Test_Arabic_Digit.txt",2200)
    mu=tr.mean(axis=(0,1));sd=tr.std(axis=(0,1));y=np.repeat(np.arange(10),660);yy=np.repeat(np.arange(10),220)
    rng=np.random.default_rng(734);v=np.concatenate([rng.choice(np.flatnonzero(y==k),132,replace=False) for k in range(10)])
    train=np.ones(len(y),bool);train[v]=False
    lams=(.01,1.,100.);budgets=(0,1,2,4,8,16);candidates=[]
    with threadpool_limits(limits=1):
        start=perf_counter();x=matrix(tr,mu,sd,args.kind,curve);feature_s=perf_counter()-start
        test=matrix(te,mu,sd,args.kind,curve)
        start=perf_counter()
        for lam in lams:
            path,_=updates(x[train],y[train],lam,max(budgets),calibration,budgets)
            for t,(w,b,seconds) in path.items():
                score=x[v]@w+b; scale=calibration(score,y[v]);m=metrics(score,y[v],scale)
                candidates.append(dict(lam=lam,t=t,scale=scale,validation=m,training_s=seconds))
        search_s=perf_counter()-start
        choose=lambda cs:min(cs,key=lambda r:(r['validation']['ce'],r['t'],r['lam']))
        selected={'direct':choose([r for r in candidates if r['t']==0]),'finite':choose(candidates)}
        results={};weights={'mean':mu,'sd':sd}
        # Refit both reported heads with their selected settings.
        for name,r in selected.items():
            t0=perf_counter();path,_=updates(x,y,r['lam'],r['t'],calibration,{r['t']})
            w,b,_=path[r['t']];a=r['scale'];elapsed=perf_counter()-t0
            score=test@w+b;m=metrics(score,yy,a)
            results[name]=dict(selection=r,held=m,final_refit_s=elapsed)
            weights[name+'_w']=w;weights[name+'_b']=b;weights[name+'_scale']=a
            weights[name+'_held_predictions']=(score.argmax(axis=1)).astype('u1')
            weights[name+'_held_true_log_probability']=a*score[np.arange(len(yy)),yy]-np.logaddexp.reduce(a*score,axis=1)
    wp=out/(args.kind+'.npz');np.savez_compressed(wp,**weights)
    report=dict(kind=args.kind,source_hash=sha256(Path(__file__).read_bytes()).hexdigest(),weight_hash=sha256(wp.read_bytes()).hexdigest(),
                 finance_validation=validation,source_feature_s=feature_s,complete_search_s=search_s,
                 finite_total_s=feature_s+search_s+results['finite']['final_refit_s'],candidates=candidates,results=results)
    (out/(args.kind+'.json')).write_text(json.dumps(report,indent=2)+"\n")
    print(args.kind,results['direct']['held'],results['finite']['held'],flush=True)


if __name__=="__main__":main()
