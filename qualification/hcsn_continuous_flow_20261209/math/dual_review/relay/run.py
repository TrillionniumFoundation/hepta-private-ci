"""Dual equilibrium with physically transmitted boundaries and exact scalar kernel decoding."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
from threadpoolctl import threadpool_info
import itertools,sys,json,hashlib,tempfile
import numpy as np
from scipy.special import expit
from scipy.spatial.distance import pdist,cdist
from hidden_solve.cross.run import standardized,encode,discriminant,targets
from hidden_solve.radial.run import grouped
from hidden_solve.run import normal,digest
from hidden_solve.audio.run import data
from hidden_solve.deep.run import append,cast32,mx
from hidden_solve.deploy import Lean
from hidden_solve.table import library,approximate
here=Path(__file__).resolve().parent
base=here.parent.parent
lo=-.016
hi=-.004
guard=.04
alpha=1.5
shift=np.log(2.)/alpha
x0=hi+guard

class Relay:
    def __init__(self,cell):
        self.b=cell.b
        self.D=cell.D
        self.K0=cell.k0
        self.T=cell.T
        self.B0=cell.b*np.exp(lo)
        self.B1=cell.b*np.exp(hi)
        self.Khigh,self.Z0,_,_=self.shape(lo)
        self.Klow,self.Z1,_,_=self.shape(hi)
        self.span=self.Khigh-self.Klow
    def shape(self,c):
        z=(self.b*np.expm1(2.5*c)+2*self.D*np.expm1(3.5*c))/alpha
        K=self.K0-(2.5*self.b*np.expm1(c)+3.5*self.D*np.expm1(2*c))/alpha+self.T*z
        Q=2.5*self.b*np.exp(c)+7*self.D*np.exp(2*c)
        return K,z,-Q/alpha*(1-self.T*np.exp(alpha*c)),Q/alpha*np.exp(alpha*c)
    def geometry(self,c):
        k,z,kp,zp=self.shape(c)
        return (self.Khigh-k)/self.span,(z-self.Z0)/(self.Z1-self.Z0),-kp/self.span,zp/(self.Z1-self.Z0)
    @staticmethod
    def risk(d,confluent=False):
        e=np.exp(-alpha*d)
        if confluent:
            return (1+alpha*d)*e,-alpha**2*d*e
        a=e**4
        return (4*e-a)/3,2*(a-e)
    def probe(self,d,mode):
        if mode=='single':
            p,dp=self.risk(d)
            norm=self.risk(guard)[0]
            return p/norm,dp/norm
        limit=mode=='limit'
        p,dp=self.risk(d,limit)
        q,dq=self.risk(d+shift,limit)
        m,n=(2./np.log(2.),-1./np.log(2.)) if limit else (12./7.,-3./28.)
        scale=np.exp(alpha*guard)
        return (m*q+n*p)*scale,(m*dq+n*dp)*scale
    def equation(self,c,x,mode):
        a=.5 if mode in ('pair','limit') else 0.
        j,l,jp,lp=self.geometry(c)
        # Difference of stationary A values at the same observation x.
        A=np.exp(-alpha*(x-x0))
        p,dp=self.probe(x-c,mode)
        return j+a*A*l-(1+a)*p,jp+a*A*lp+(1+a)*dp
    def emit(self,x,mode):
        c=np.full_like(x,(lo+hi)*.5)
        for _ in range(5):
            residual,J=self.equation(c,x,mode)
            assert J.min()>0 and np.min(x-c)>0
            c-=residual/J
        residual,J=self.equation(c,x,mode)
        assert mx(residual)<1e-10 and c.min()>lo-1e-11 and c.max()<hi+1e-11
        return self.b*np.exp(c),mx(residual),float(J.min())
    def decode(self,b):
        c=np.log(b/self.b)
        j,l,_,_=self.geometry(c)
        return j/(1.5*np.exp(alpha*(c-hi))-.5*l)
    def normalized(self,b):return (b-self.B0)/(self.B1-self.B0)
    def unbracketed(self,x):
        d=x-x0
        return int((1+.5*np.exp(-alpha*d)-1.5*self.probe(x-hi,'single')[0]<-1e-12).sum())

def device(m):
    u=np.r_[0.,np.geomspace(1.e-12,24.,4096),np.linspace(.0001,4.,4096)]
    x=x0+u
    ref=np.exp(-alpha*u)
    out=dict(grid_rows=len(x),invalid_single_with_A=m.unbracketed(x))
    for mode in ('pair','limit','no_A','single'):
        B,err,slope=m.emit(x,mode)
        r=dict(root_residual=err,min_slope=slope,min_transmitted=float(B.min()),max_transmitted=float(B.max()))
        if mode in ('pair','limit'):
            r.update(kernel_error=mx(m.decode(B)-ref),f32_error=mx(m.decode(cast32(B))-ref))
            z=x0+np.linspace(.001,3.,512)
            eps=1e-5
            actual=(m.emit(z+eps,mode)[0]-m.emit(z-eps,mode)[0])/(2*eps)
            b=m.emit(z,mode)[0]
            c=np.log(b/m.b)
            j=m.geometry(c)[0]
            analytic=-alpha*j*b/m.equation(c,z,mode)[1]
            r['sensitivity_error']=mx(analytic-actual)
        out[mode]=r
    return out

def score_fold(x,q,T,y,m,apply,V):
    n=len(x)
    def unit(z):
        norm=np.linalg.norm(z,axis=1,keepdims=True)
        assert norm.min()>1.e-12
        return z/norm
    X=unit(x)
    Q=unit(q)
    C=unit(grouped(X,y))
    gamma=.5/np.median(pdist(X,'cosine'))
    Z=np.vstack((X,Q))
    d=gamma*cdist(Z,C,'cosine')
    K=np.exp(-d)
    G=np.exp(-gamma*cdist(C,C,'cosine'))
    W=np.linalg.solve(K[:n].T@K[:n]/n+.001*G,K[:n].T@T/n)
    predictions={}
    def record(name,scores):
        v=apply(scores,V)
        predictions[name]=v.argmax(1)
        assert np.array_equal(predictions[name],scores.argmax(1))
    def ridge(name,h):
        h=(h-h[:n].mean(0))/h[:n].std(0)
        B,grad=normal(append(h[:n]),T)
        assert grad<1.e-10
        record(name,append(h[n:])@B)
    obs=x0+d/alpha
    ref=K[n:]@W
    record('teacher',ref)
    ridge('kernel_ridge_features',K)
    ridge('sigmoid',expit(-d))
    info=dict(invalid_single_with_A=m.unbracketed(obs),sample_prototype_pairs=int(obs.size),
              max_gamma=float(gamma),min_gap=float(obs.min()-hi))
    for mode in ('pair','limit','no_A','single'):
        B,e,slope=m.emit(obs,mode)
        info['root_'+mode]=e
        info['slope_'+mode]=slope
        ridge(mode+'_affine',m.normalized(B))
        if mode in ('pair','limit'):
            arrangements={'double':B,'raw32':cast32(B),'center32':m.B0+cast32(B-m.B0)}
            for key,value in arrangements.items():
                k=m.decode(value[n:])
                scores=k@W
                info['max_score_'+mode+'_'+key]=mx(scores-ref)
                info['max_kernel_'+mode+'_'+key]=mx(k-K[n:])
                record(mode+'_'+key,scores)
    return predictions,info

def run(zipfile,work):
    pin=here/'SOURCE_MANIFEST.json'
    cfg=json.loads(pin.read_bytes())
    for p,h in cfg['files'].items():assert digest(base/p)==h,p
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    raw,y,g=data(zipfile,cfg)
    cell=Lean()
    m=Relay(cell)
    ap=library(work)
    _,V,_=approximate(cell)
    output=dict(manifest=digest(pin),constants={k:float(v) for k,v in vars(m).items()},device=device(m),studies={})
    for rep,block in [('flat',raw),('centered',raw-raw.mean(1,keepdims=True))]:
        Z=block.reshape(len(raw),-1)
        for variant in ('fisher','discriminant'):
            models={}
            metrics={}
            for fold,idx in enumerate(itertools.combinations(range(8),4)):
                fit=np.isin(g,idx)
                t=y[fit]
                X,Q=standardized(Z[fit],Z[~fit])
                U,A,_=encode(X,t)
                P=A if variant=='fisher' else discriminant(U,A)
                pred,r=score_fold(X@P,Q@P,targets(cell,t),t,m,ap,V)
                for name,val in r.items():
                    if name in ('sample_prototype_pairs','invalid_single_with_A'):
                        metrics[name]=metrics.get(name,0)+val
                    elif name.startswith(('min','slope')):
                        metrics[name]=min(metrics.get(name,np.inf),val)
                    else:metrics[name]=max(metrics.get(name,0.),val)
                for key,w in pred.items():
                    if key not in models:
                        models[key]=dict(counts=[],winner_hash=hashlib.sha256(),flips=0,groups=np.zeros(8,dtype=int))
                    item=models[key]
                    ok=w==y[~fit]
                    item['counts'].append(int(ok.sum()))
                    item['groups']+=np.bincount(g[~fit][ok],minlength=8)
                    item['flips']+=int((pred['teacher']!=w).sum())
                    item['winner_hash'].update(w.astype('u1').tobytes())
                if fold%20==0:print(rep,variant,fold,flush=True)
            for k,w in models.items():
                w['winner_hash']=w['winner_hash'].hexdigest()
                w['groups']=w['groups'].tolist()
                w['accuracy']=sum(w['counts'])/(480*70)
            output['studies'][rep+'_'+variant]=dict(models=models,metrics=metrics)
    return output
if __name__=='__main__':
    out=Path(sys.argv[2]) if len(sys.argv)>2 else here/'RESULT.json'
    with tempfile.TemporaryDirectory(dir=here) as temp:r=run(Path(sys.argv[1]),Path(temp))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)

