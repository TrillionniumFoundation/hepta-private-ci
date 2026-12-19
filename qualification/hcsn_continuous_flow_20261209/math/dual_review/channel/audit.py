"""Independent bisection of physical controls, Cholesky projection, code replay."""
import os
os.sched_setaffinity(0,{0})
from pathlib import Path
import json,hashlib,sys,itertools
import numpy as np
from scipy.spatial.distance import pdist
from hidden_solve.audio.run import data
from hidden_solve.audit import setup
from ..check import oracle,sha,read

here=Path(__file__).resolve().parent

class Monetary:
    def __init__(self):
        o=oracle()
        self.b=float(o.b)
        self.neg,self.pos,self.F,self.K0=map(float,(o.negative,o.positive,o.f_minus/o.r,o.s*o.reset_equity))
        self.r=float(o.s)
        self.a=float(o.a)
        self.B0=self.b*np.exp(-.016)
        self.B1=self.b*np.exp(-.004)
        self.u,self.z0=self.field(-.016)
        self.d,self.z1=self.field(-.004)
    def field(self,c):
        x=self.b*np.exp(c)
        y=self.neg*np.exp(-1.5*c)
        z=self.pos*np.exp(2*c)
        marginal=x-1.5*y+2*z
        U=x+y+z+self.F
        K=self.K0-U-marginal*(1.-self.r*np.exp(1.5*(c-self.a)))/1.5
        return K,marginal*np.exp(1.5*c)/1.5
    def coords(self,c):
        cost,z=self.field(c)
        j=(self.u-cost)/(self.u-self.d)
        l=(z-self.z0)/(self.z1-self.z0)
        return j,l
    def solve(self,k,scaled):
        left=np.full_like(k,-.016)
        right=np.full_like(k,-.004)
        x=.036-np.log(k)/1.5
        def risk(z):return (6*np.exp(-1.5*z)-1.5*np.exp(-6*z))/4.5
        for _ in range(46):
            c=(left+right)*.5
            j,l=self.coords(c)
            gain=1.
            if scaled:
                q=(self.b*np.exp(c)-self.B0)/(self.B1-self.B0)
                gain=j/((1.5*np.exp(1.5*(c+.004))-.5*l)*q)
            A=l*np.exp(-1.5*(x-.036))
            R=(12./7*risk(x-c+np.log(2.)/1.5)-3./28*risk(x-c))*np.exp(.06)
            f=j+gain*(.5*A-1.5*R)
            left=np.where(f<=0,c,left)
            right=np.where(f>=0,c,right)
        return self.b*np.exp((left+right)*.5)
    def decode(self,b):
        c=np.log(b/self.b)
        j,l=self.coords(c)
        return j/(1.5*np.exp(1.5*(c+.004))-.5*l)

def replay(path):
    cfg=read(here/'SOURCE_MANIFEST.json')
    report=read(here/'RESULT.json')
    assert sha(here/'SOURCE_MANIFEST.json')==report['manifest']
    for p,h in cfg['files'].items():assert sha(here.parent.parent/p)==h
    raw,y,g=data(path,cfg)
    raw=raw.reshape(len(raw),96)
    _,phys=setup()
    m=Monetary()
    hashes={}
    err=0.
    def normalize(x):return x/np.sqrt(np.sum(x*x,axis=1))[:,None]
    tests=('norm_0_4','norm_0_8','norm_10_4','norm_10_8','money_10_8')
    for fold,groups in enumerate(itertools.combinations(range(8),4)):
        train=np.isin(g,groups)
        t=y[train]
        Z=(raw-raw[train].mean(0))/raw[train].std(0)
        X=Z[train]
        means=lambda z:np.stack([z[t==j].mean(0) for j in range(10)])
        center=means(X)
        S=np.cov(X-center[t],rowvar=False,bias=True)
        L=np.linalg.cholesky(S+np.eye(96)*np.trace(S)/96.)
        U=np.linalg.solve(L,(center-X.mean(0)).T)
        M=np.linalg.solve(L.T,U)
        A=normalize(Z@M)
        C=normalize(means(A[train]))
        gamma=1./np.median(pdist(A[train],'sqeuclidean'))
        def evaluate(h):return np.exp(gamma*(h@C.T-1.))
        K=evaluate(A[train])
        R=np.linalg.cholesky(evaluate(C))
        Phi=np.linalg.solve(R,K.T).T
        Y=np.where(t[:,None]==np.arange(10),*phys['targets'][::-1])
        W=np.linalg.solve(R.T,np.linalg.solve(Phi.T@Phi+.48*np.eye(10),Phi.T@Y))
        k=evaluate(A[~train])
        k0=np.exp(-2*gamma)
        B=m.solve(k,False)
        scaled=m.solve(k,True)
        span=m.B1-m.B0
        err=max(err,float(abs((scaled-m.B0)/span-k).max()),float(abs(m.decode(B)-k).max()))
        left=m.solve(np.array([k0]),False)[0]
        minimum=raw[train].min(0)
        width=np.ptp(raw[train],axis=0)
        signals={'zero':(B,0.,m.B1),'span':(B,m.B0,span),'range':(B,left,m.B1-left),
            'scaled':(scaled,m.B0+k0*span,(1.-k0)*span),'sphere':(scaled,m.B0+k0*span,(1.-k0)*span),
            'fisher':(A[~train],-1.,2.),'kernel':(k,k0,1.-k0),
            'raw96':(np.clip((raw[~train]-minimum)/width,0.,1.),0.,1.)}
        noise=np.random.default_rng(417030+fold).random((480,96))*2-1
        for test in tests:
            category,level,bits=test.split('_')
            levels=2**int(bits)
            for method,ref in report['results'][test].items():
                signal,a,s=signals[method]
                perturb=(float(level)*.001)*noise[:,:signal.shape[1]]*(s if category=='norm' else 1.)
                code=np.clip(np.floor(levels*(signal+perturb-a)/s),0,levels-1)
                value=a+(code+.5)*(s/levels)
                if method=='kernel':rec=value
                elif method=='fisher':rec=evaluate(normalize(value))
                elif method=='raw96':
                    z=(value*width+minimum-raw[train].mean(0))/raw[train].std(0)
                    rec=evaluate(normalize(z@M))
                elif method in ('scaled','sphere'):
                    rec=(value-m.B0)/span
                    if method=='sphere':
                        z=np.linalg.lstsq(C,(1+np.log(rec)/gamma).T,rcond=1.e-10)[0].T
                        rec=evaluate(normalize(z))
                else:rec=m.decode(np.clip(value,left,m.B1))
                pred=np.argmax(rec@W,axis=1)
                assert (pred==y[~train]).sum()==ref['counts'][fold]
                hashes.setdefault((test,method),hashlib.sha256()).update(pred.astype('u1').tobytes())
        if fold%20==0:print(fold,flush=True)
    for (test,method),h in hashes.items():assert h.hexdigest()==report['results'][test][method]['hash']
    assert err<1.e-10
    return dict(script=sha(Path(__file__)),source=sha(here/'RESULT.json'),max_scalar_error=err,
                matched_tests=tests,hashes_matched=len(hashes),predictions_matched=len(hashes)*70*480)

if __name__=='__main__':
    r=replay(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:json.dump(r,f,indent=2)
