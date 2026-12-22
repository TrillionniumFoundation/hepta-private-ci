"""Real labels, fixed dictionaries, scalar equilibrium. Run as python -m label_boundary.study DATA_DIR."""
from pathlib import Path
import json, math, time, sys, hashlib, re
import numpy as np
import scipy
from scipy.special import expit, ndtr
from scipy.linalg import solve_triangular
from scipy.optimize import minimize
from hx_direct_gain_edit.feedback import FixedFeedback
from hx_direct_gain_edit.qp import solve_gain_qp
from finite_renewal.renewal import Model, evaluate
out=Path(__file__).resolve().parent
base=out.parent
lam=.001
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def data(root):
    ha=re.findall('[a-f0-9]{64}',(out/'PROTOCOL.md').read_text())
    pieces=[]
    for i,(name,n) in enumerate([('training',7494),('public_test',3498)]):
        p=root/name
        assert [digest(p/f) for f in ['inputs.bin','labels.u8']]==ha[2*i:2*i+2]
        x=np.fromfile(p/'inputs.bin',dtype='u1',offset=12).reshape(n,16)
        y=np.fromfile(p/'labels.u8',dtype='u1').reshape(n)
        assert x.max()<=100 and y.max()<10
        pieces.append((x,y))
    split=np.r_[(np.arange(7494)%5==0).astype(int),np.full(3498,2)]
    return np.vstack([p[0] for p in pieces]),np.hstack([p[1] for p in pieces]),split

def features(x,fit,rec):
    X=x/100.
    idx=np.random.default_rng(20261210).choice(np.where(fit)[0],192,replace=False)
    rec['centers']=idx.tolist()
    t0=time.perf_counter()
    s=(X*X).mean(1)
    D=np.maximum(0.,s[:,None]+s[idx]-X@X[idx].T/8)
    lifts={'raw':None,'rbf':np.exp(-6*D)}
    mu=-1/64
    count=0.
    for k in range(5):
        z=.04+D+.2*k
        t=.5-.1*k
        sig=.25*math.sqrt(t)
        count=count+ndtr((-z-mu*t)/sig)+np.exp(-2*mu*z/.25**2)*ndtr((mu*t-z)/sig)
        if k==0:lifts['hit']=count
    lifts['renewal']=count
    rec['lift_build_seconds']=time.perf_counter()-t0
    rec['renewal_err']=max(float(abs(evaluate(Model(mu,.25,.04+D[j,j],.2,.1),[.5])['count'][0]-count[j,j])) for j in range(40))
    assert rec['renewal_err']<1e-12
    for name,L in lifts.items():
        H=np.c_[X,L] if L is not None else X
        mean=H[fit].mean(0)
        sd=H[fit].std(0)
        assert sd.min()>0
        yield name,np.c_[(H-mean)/sd,np.ones(len(X))],mean,sd

def phys():
    cfg=json.loads((base/'hx_cost_boundary/cases.json').read_text())
    cfg['base_parameters'].update(r=.09375,delta=.078125,sigma=.25,recovery=.1)
    return FixedFeedback(cfg,json.loads((base/'hx_direct_gain_edit/ROSTER.json').read_text()))

class Field:
    def __init__(self,x):
        self.f=f=phys()
        p=f.cell
        assert (p.gamma,p.eta)==(1.5,2.)
        self.L,self.d=f.cost_low,f.delta_cost
        self.s=.75/(self.d/4*f.bounds['N_max'])
        self.t=.75/(self.d/4*f.bounds['M_N'])
        self.x=.03+.001*x[:,0]
        self.e=np.array([p.extension(.03+.001*j)[0] for j in range(101)])[x[:,0],None]
        self.h=np.exp(-1.5*self.x[:,None])
        self.m=m=4096
        sols=[p.solve_stationary(self.L+self.d*i/m) for i in range(m+1)]
        self.z=self.s*np.array([q.coefficient for q in sols])
        self.n=-self.t*np.array([math.exp(1.5*q.threshold)/q.rho for q in sols])
        self.q=max(abs(np.diff(a)).max()*m for a in (self.z,self.n))*.875/4
        assert self.q<1
        self.iz,self.inn=[np.r_[0.,np.cumsum((a[1:]+a[:-1])/(2*m))] for a in (self.z,self.n)]
        self.b=p.boundary
        self.D=p.positive_homogeneous
        self.T=math.exp(-p.r*p.tau-1.5*p.a)
        self.k0=p.matched_cost

    def table(self,a,u,sel,y=None):
        # Solve t=a+u.B(sigmoid t). Exact primitive on each linear segment.
        h=self.h[sel]
        a0=a+self.s*self.e[sel]*u[0]
        t=a0+h*(u[0]*self.z[2048]+u[1]*self.n[2048])
        for _ in range(10):
            v=expit(t)
            l=v*self.m
            i=np.minimum(l.astype(int),self.m-1)
            w=l-i
            j=i+1
            z,n=self.z[i],self.n[i]
            dz,dn=self.z[j]-z,self.n[j]-n
            slope=h*(u[0]*dz+u[1]*dn)
            res=t-a0-h*(u[0]*z+u[1]*n)-slope*w
            if np.max(abs(res))<2e-12:break
            t=t-res/(1-v*(1-v)*slope*self.m)
        else:raise ArithmeticError('table convergence')
        if y is None:return v
        r=v-y
        de=self.s*self.e[sel]*r+h*(self.iz[i]+w/self.m*(z+.5*w*dz)-y*self.iz[-1])
        dn=h*(self.inn[i]+w/self.m*(n+.5*w*dn)-y*self.inn[-1])
        # Evaluate entropy stably, including rounded endpoints.
        obj=np.logaddexp(0.,t)-v*t+a*r+u[0]*de+u[1]*dn
        return obj,r,np.stack([de.mean(0),dn.mean(0)])

    def values(self,c,sel):
        ec=np.exp(1.5*c)
        rho=1-self.T*ec
        Z=(self.b*np.expm1(2.5*c)+2*self.D*np.expm1(3.5*c))/1.5
        K=self.k0+(-2.5*self.b*np.expm1(c)-3.5*self.D*np.expm1(2*c)+1.5*self.T*Z)/1.5
        U=self.s*(self.e[sel]+self.h[sel]*Z)
        N=-self.t*self.h[sel]*ec/rho
        return K,U,N,rho

    def exact(self,a,u):
        c=np.full_like(a,-.01)
        for _ in range(10):
            k,E,N,rho=self.values(c,slice(None))
            v=expit(a+u[0]*E+u[1]*N)
            res=k-self.L-self.d*v
            if abs(res).max()<2e-12:break
            kc=-rho*(2.5*self.b*np.exp(c)+7*self.D*np.exp(2*c))/1.5
            c=c-res/(kc-self.d*v*(1-v)*(u[0]*self.s*N/self.t*kc+u[1]*N*1.5/rho))
        else:raise ArithmeticError('exact convergence')
        _,U,N,_=self.values(self.f.cell.solve_stationary(self.L+.5*self.d).threshold,slice(None))
        return v,c,a+u[0]*U+u[1]*N,float(abs(res).max())

def solve(H,Y,method,field,fit):
    n,d=H.shape
    if method=='RIDGE':
        return np.linalg.solve(H.T@H+n*lam*np.eye(d),H.T@(2*Y-1)),np.zeros((2,10)),{}
    if method=='QP':
        codes=2*Y-1
        p=field.f.cell
        cuts=[p.solve_stationary(field.L+field.d*expit(q)).threshold for q in (-1.,1.)]
        _,U,N,_=field.values(np.where(Y>0,cuts[1],cuts[0]),fit)
        rows=[solve_gain_qp(H,np.c_[U[:,j],N[:,j]],codes[:,j],n*lam) for j in range(10)]
        return np.array([r['w'] for r in rows]).T,np.array([r['u'] for r in rows]).T,dict(active=[r['active_constraints'] for r in rows])
    # Right whitening affects the solver only; the penalty is in original coordinates.
    R=solve_triangular(np.linalg.cholesky(.06*(H.T@H)/n+lam*np.eye(d)).T,np.eye(d))
    P=H@R
    fy=method=='FY'
    nfree=d*10
    def function(q,report=False):
        beta=q[:nfree].reshape(d,10)
        W=R@beta
        a=P@beta
        if fy:
            u=q[nfree:].reshape(2,10)
            obj,r,gu=field.table(a,u,fit,Y)
            gu+=lam*u
        else:
            obj=np.logaddexp(0,a)-Y*a
            u=np.zeros((2,10))
            r=expit(a)-Y
            gu=np.zeros_like(u)
        value=obj.sum()/n+.5*lam*((W*W).sum()+(u*u).sum())
        if report:
            stationarity=max(abs(H.T@r/n+lam*W).max(),abs(np.clip(u-gu,1/16,7/16)-u).max() if fy else 0)
            return W,u,dict(projected_max=float(stationarity),objective=float(value),kkt_pass=bool(stationarity<=1e-5))
        gw=P.T@r/n+lam*R.T@W
        grad=np.r_[gw.ravel(),gu.ravel()] if fy else gw.ravel()
        return value,grad
    init=np.zeros(nfree)
    bounds=None
    if fy:
        init=np.r_[init,np.full(20,.25)]
        bounds=[(None,None)]*nfree+[(1/16,7/16)]*20
    opt=minimize(function,init,jac=True,method='L-BFGS-B',bounds=bounds,
        options=dict(maxiter=350,maxcor=25,gtol=2e-8,ftol=1e-14,maxls=35))
    W,u,diag=function(opt.x,True)
    diag.update(success=bool(opt.success),message=str(opt.message),iterations=int(opt.nit),evaluations=int(opt.nfev))
    return W,u,diag

def metrics(y,v,a,mid):
    guess=v.argmax(1)
    cm=np.bincount(10*y.astype(int)+guess,minlength=100).reshape(10,10)
    return dict(n=len(y),correct=int((guess==y).sum()),macro_f1=float(np.mean(2*cm.diagonal()/(cm.sum(0)+cm.sum(1)))),
                brier=float(np.sum((v-np.eye(10)[y])**2)/len(y)),affine_disagree=int((guess!=a.argmax(1)).sum()),
                middle_disagree=int((guess!=mid.argmax(1)).sum()))

def run(root):
    pin=out/'SOURCE_MANIFEST.json'
    for rel,expected in json.loads(pin.read_text())['files'].items():
        assert digest(base/rel)==expected,rel
    assert not (out/'saved.npz').exists() and not (out/'RESULT.json').exists()
    x,y,split=data(root)
    fit=split==0
    Y=np.eye(10)[y[fit]]
    field=Field(x)
    rec=dict(protocol_sha256=digest(pin),numpy=np.__version__,scipy=scipy.__version__,bounds=field.f.bounds,
             interpolant_contraction_max=float(field.q),models={})
    raw=dict(y=y,split=split)
    lists={k:[] for k in ('a','mid','v','c','u')}
    for name,H,mean,sd in features(x,fit,rec):
        raw['mean_'+name],raw['sd_'+name]=mean,sd
        for method in ['RIDGE','QP','BCE','FY']:
            tag=name+'_'+method
            start=time.perf_counter()
            W,u,d=solve(H[fit],Y,method,field,fit)
            d['fit_wall_seconds']=time.perf_counter()-start
            a=H@W
            if method in ('QP','FY'):
                v,c,mid,d['residual']=field.exact(a,u)
                test=field.table(a,u,slice(None))
                d['interpolation_error']=float(abs(v-test).max())
                d['interpolation_flips']=int((v.argmax(1)!=test.argmax(1)).sum())
                checks=[]
                for i in range(20):
                    j=i%10
                    k=i*547
                    p=field.f.solve_record(H[k],field.x[k],W[:,j],field.f.materialize_gains(u[:,j]))
                    checks.append(abs(p['returned_cost']-(field.L+field.d*v[k,j])))
                d['api_cost_diff']=max(checks)
                d['numerics_pass']=bool(d['residual']<1e-9 and d['interpolation_error']<1e-7 and d['api_cost_diff']<1e-9)
            else:
                v=expit(a)
                c=np.zeros_like(a)
                mid=a.copy()
            for k,Q in zip(lists,(a,mid,v,c,u)):
                assert np.isfinite(Q).all()
                lists[k].append(Q)
            raw['W_'+tag]=W
            d['gains']=u.tolist()
            for k,part in enumerate(['training','validation','public']):
                m=split==k
                d[part]=metrics(y[m],v[m],a[m],mid[m])
            rec['models'][tag]=d
            print(tag,d['validation']['correct'],d['public']['correct'],d.get('projected_max'),d.get('numerics_pass'),flush=True)
    np.savez_compressed(out/'saved.npz',**raw,**lists,names=list(rec['models']))
    rec['saved_sha256']=digest(out/'saved.npz')
    (out/'RESULT.json').write_text(json.dumps(rec,indent=2,allow_nan=False,default=float)+'\n')
if __name__=='__main__':run(Path(sys.argv[1]))
