"""Image-caption factorization of genuine fixed-wall equity composition."""
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace
from hashlib import sha256
import argparse,json,sys
from time import perf_counter
import numpy as np
from scipy.special import expit
from threadpoolctl import threadpool_limits
KS=(.25,.5,1.,2.);ALPHA=(0.,.25,.5,.75,1.)
PANELS={'dev':('train_dev.npz',2048,2304,'ac9d7ec456849d1820e398a14c1485e9c4b96b26c36a8272d6924b98f6cf7d20'),
        'first':('cohort.npz',2304,2816,'e0f1abbbd30cc641590258f49144be41877d4cf4e5b014dc0d1a8567d06e79f8'),
        'second':('external_512.npz',0,512,'f79669ef522ce5e6b3664d41255a3c15adb7cf4eaa6fac27fad44211725bfee0'),
        'third':('../wallonly/working/third_512.npz',0,512,'e5bca20409f308541fa31069020259069bc36563d8884e89f7e1cc99574eef5d')}
def digest(p):return sha256(p.read_bytes()).hexdigest()
def norm(z):return z/np.maximum(np.linalg.norm(z,axis=1,keepdims=True),1e-12)
class Pricing:
    def __init__(self,a):
        sys.path[:0]=[str(a.dual.resolve()),str(a.isowall.resolve())]
        from dual import load,Equity
        from experiment import settings
        self.m=m=load(a.pricing);put=load(a.put).common_wall_put;p=m.Contract()
        base,probe,_,_,self.rho=settings(m,put,p)
        v0=Equity(m,put);v1=Equity(SimpleNamespace(Prices=m.Prices,Contract=lambda:probe.p),put)
        self.grid=np.linspace(.01,.91,4097);self.response=v1.equity(self.grid)-v0.equity(self.grid)
        mid=(self.grid[1:]+self.grid[:-1])/2
        self.max_interp_error=float(abs(np.interp(mid,self.grid,self.response)-(v1.equity(mid)-v0.equity(mid))).max())
        self.inf=(-(1-p.tax)+(1/base.q-self.rho)*(-np.expm1(-base.q*p.maturity))/p.maturity)/p.r
        self.rat_width=.26**2*(self.inf/(probe.equity(.26)-base.equity(.26))-1.)
        rng=np.random.default_rng(54295);errs=[]
        for z,y in zip(rng.normal(size=200),rng.uniform(-3,3,200)):
            xp=.01+.9*expit(z);xm=.01+.9*expit(-z)
            actual=m.Prices(replace(p,coupon=p.coupon+y,principal=p.principal+self.rho*y))
            diff=(actual.equity(xp)-base.equity(xp))-(actual.equity(xm)-base.equity(xm))
            est=y*(np.interp(xp,self.grid,self.response)-np.interp(xm,self.grid,self.response));errs.append(abs(diff-est))
        self.max_contract_error=max(errs)
    def features(self,z,k,arm):
        u=k*np.sqrt(z.shape[1])*z;t=norm(np.tanh(u))
        if arm=='tanh':f=t
        else:
            p=.01+.9*expit(u);m=.01+.9*expit(-u)
            if arm=='equity':f=norm(np.interp(p,self.grid,self.response)-np.interp(m,self.grid,self.response))
            elif arm=='rational':
                shape=lambda x:self.inf*x*x/(x*x+self.rat_width)
                f=norm(shape(p)-shape(m))
            else:raise ValueError(arm)
        return f,t
def metrics(S,o):
    n=len(S);rows=np.arange(n);target=S[o,np.arange(len(o))]
    best=np.full(n,-np.inf);np.maximum.at(best,o,target)
    high=(S>best[:,None]).sum(axis=1);eq=(S==best[:,None]).sum(axis=1)
    pos=np.bincount(o,weights=(target==best[o]),minlength=n)
    tx_g=(S>target[None,:]).sum(axis=0);tx_t=(S==target[None,:]).sum(axis=0)
    denom=np.bincount(o,minlength=n);vals=[]
    for k in [1,5,10]:
        draws=np.clip(k-high,0,eq);miss=np.ones(n)
        for i in range(k):
            used=draws>i
            miss[used]*=np.maximum(0.,eq[used]-pos[used]-i)/(eq[used]-i)
        tx=np.bincount(o,weights=np.clip((k-tx_g)/tx_t,0.,1.),minlength=n)/denom
        vals.append(((1-miss)+tx)/2.)
    return np.column_stack(vals)
def read_panel(a,panel,head):
    name,lo,hi,want=PANELS[panel];path=a.coco/'working'/name
    assert digest(path)==want
    with np.load(path) as d:
        owners=d['owners'];mask=(owners>=lo)&(owners<hi);o=owners[mask]-lo
        image=d['images'][lo:hi].reshape(hi-lo,-1);tokens=d['captions'][mask].astype(int)
    I=norm(np.array(image,dtype=float)@head['wi']+head['bi'])
    # A linear head on token frequencies can be evaluated by summing embeddings.
    keep=tokens!=0;T=norm((head['wt'][tokens]*keep[...,None]).sum(1)/np.maximum(keep.sum(1,keepdims=True),1)+head['bt'])
    return I,T,o
def evaluate(a):
    bank=a.coco/'working/direct_heads/raw.npz';seal=json.loads((a.coco/'direct/head_seal.json').read_text())
    assert digest(bank)==seal['rows']['raw']['header_sha256']
    with np.load(bank) as d:head=dict(d)
    curve=Pricing(a);out=a.out;out.mkdir(parents=True,exist_ok=True)
    if a.mode=='select':panels=['dev'];chosen={}
    else:
        selection=json.loads((out/'selection.json').read_text());chosen=selection['selection'];panels=['first','second','third']
        assert selection['script_sha256']==digest(Path(__file__)) and selection['head_sha256']==digest(bank)
    for panel in panels:
        I,T,o=read_panel(a,panel,head);raw=I@T.T;per={'raw':metrics(raw,o)};tim={};allr={}
        for arm in ['equity','rational','tanh']:
            opts=KS if a.mode=='select' else sorted(set([chosen[arm]['k'],chosen[arm]['pure_k']]))
            grid=[]
            for k in opts:
                tic=perf_counter();fi,ti=curve.features(I,k,arm);ft,tt=curve.features(T,k,arm)
                left=np.concatenate([fi,ti],axis=1)/np.sqrt(2);right=np.concatenate([tt,ft],axis=1)/np.sqrt(2)
                score=left@right.T;tim[arm+'_'+str(k)]=perf_counter()-tic
                if a.mode=='select':
                    for alpha in ALPHA:
                        measure=metrics((1-alpha)*raw+alpha*score,o).mean(axis=0)
                        grid.append(dict(k=k,alpha=alpha,scores=measure.tolist()))
                else:
                    if k==chosen[arm]['k']:
                        alpha=chosen[arm]['alpha'];per[arm]=metrics((1-alpha)*raw+alpha*score,o)
                    if k==chosen[arm]['pure_k']:per[arm+'_pure']=metrics(score,o)
            if a.mode=='select':
                def key(row):return (-row['scores'][1],row['alpha'],row['k'])
                b=min(grid,key=key);pure=min((r for r in grid if r['alpha']==1.),key=key)
                chosen[arm]=dict(k=b['k'],alpha=b['alpha'],pure_k=pure['k']);allr[arm]=grid
        if a.mode=='select':
            (out/'selection.json').write_text(json.dumps(dict(selection=chosen,scores=allr,raw=per['raw'].mean(axis=0).tolist(),
                script_sha256=digest(Path(__file__)),head_sha256=digest(bank),max_psi_interpolation_error=curve.max_interp_error,
                random_direct_contract_error=curve.max_contract_error),indent=2)+"\n")
        else:
            with np.load(a.fusion/(panel+'-per-image.npz')) as prior:delta=float(abs(per['raw']-prior['raw']).max())
            assert delta<1e-11
            g=np.random.default_rng(8329);idx=g.integers(0,len(I),(5000,len(I)))
            paired={}
            for other in ['raw','rational','tanh','rational_pure','tanh_pure']:
                arm='equity_pure' if other.endswith('pure') else 'equity';change=per[arm][:,1]-per[other][:,1]
                paired[arm+'_minus_'+other]=dict(delta=float(change.mean()),ci=np.quantile(change[idx].mean(1),[.025,.975]).tolist())
            fp=out/(panel+'.npz');np.savez_compressed(fp,**per)
            report=dict(panel=panel,images=len(I),captions=len(T),source_sha256=PANELS[panel][3],
                scores={k:v.mean(axis=0).tolist() for k,v in per.items()},source_checks=digest(out/'selection.json'),
                raw_reference_replay_max_error=delta,per_image_sha256=digest(fp),paired=paired,seconds=tim)
            (out/(panel+'.json')).write_text(json.dumps(report,indent=2)+"\n")
        print(panel,chosen if panel=='dev' else {k:round(v[:,1].mean(),6) for k,v in per.items()},flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ['coco','fusion','isowall','dual','pricing','put']:p.add_argument(k,type=Path)
    p.add_argument('mode',choices=['select','test']);p.add_argument('--out',type=Path,default=Path('results'))
    with threadpool_limits(limits=1):evaluate(p.parse_args())
