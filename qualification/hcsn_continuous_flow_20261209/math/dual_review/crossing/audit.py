"""Independent quadrature of the source and the population with bracketed scalar roots."""
import os
os.sched_setaffinity(0,{0})
from pathlib import Path
import json,sys,numpy as np,mpmath as mp
from scipy.interpolate import CubicSpline
from scipy.integrate import cumulative_simpson,quad
from scipy.special import expit,ndtr,roots_legendre
from scipy.linalg import cho_solve,cho_factor
from hidden_solve.audio.run import data,sha
from hidden_solve.audit import setup
from ..check import oracle,debt,read,sha as digest,alpha,eta,D,a,r,s
here=Path(__file__).resolve().parent

star=-.01
u=.25*3/(3.073292719238651*7.105173036860523)
v=1.25*.25
def peak(x):return float(np.max(abs(x)))
class Independent:
    def __init__(self):
        o=oracle()
        self.b,self.R,self.P,self.N,self.f,self.K0=map(float,[o.b,o.cell.recovery,o.positive,o.negative,o.f_minus/o.r,o.s*o.reset_equity])
        l=np.linspace(0.,.55,8193)
        f=np.asarray([debt(q,self.b)-self.R for q in l])
        def kernel(j):
            return np.exp(j*l)*cumulative_simpson(f*np.exp(-j*l),x=l,initial=0)
        self.correct=CubicSpline(l,(kernel(-alpha)-kernel(eta))/(D*(alpha+eta)))
        self.C0=float(o.cost(-.004,'stationary'))
        self.width=float(o.cost(-.016,'stationary'))-self.C0
        w=(float(o.cost(star,'stationary'))-self.C0)/self.width
        self.bias=np.log(w/(1.-w))-u*float(o.boundary_value(mp.mpf(star)))+v
        self.base=self.b*np.exp(star)
        self.nodes=roots_legendre(40)
        self.equity_error=max(abs(self.ext(t)-float(o.extension(mp.mpf(t)))) for t in [.0001,.012,.08,.15,.31,.48])
    def ext(self,y):
        return self.b*np.exp(y)+self.N*np.exp(-alpha*y)+self.P*np.exp(eta*y)+self.f+self.correct(np.maximum(0,y))
    def geometry(self,c):
        E=self.b*np.exp(c)+self.N*np.exp(-alpha*c)+self.P*np.exp(eta*c)+self.f
        Ep=self.b*np.exp(c)-alpha*self.N*np.exp(-alpha*c)+eta*self.P*np.exp(eta*c)
        cost=self.K0-E-Ep*(1.-s*np.exp(alpha*(c-a)))/alpha
        return E+Ep/alpha,Ep*np.exp(alpha*c)/alpha,cost
    def nodes_for(self,l,h):
        z,w=self.nodes
        mid=(l+h)*.5
        d=(h-l)*.5
        t=mid[:,None]+d[:,None]*z
        return t,np.exp(-t*t*.5)*w*d[:,None]/np.sqrt(2*np.pi)
    def risk(self,d,b):
        if b==alpha:return (1+alpha*d)*np.exp(-alpha*d)
        return (b*np.exp(-alpha*d)-alpha*np.exp(-b*d))/(b-alpha)
    def common(self,x,b,width):
        # Evaluate the positive-side correction by a separate physical quadrature.
        x=np.asarray(x,dtype=float)
        if width:
            t,w=self.nodes_for(np.clip(-x/width,-11,11),np.full_like(x,11.))
            corr=np.sum(w*self.correct(np.maximum(0,x[:,None]+width*t)),axis=1)
        else:E=self.ext(x)
        left=np.full_like(x,-.016)
        right=np.full_like(x,-.004)
        for _ in range(44):
            c=(left+right)/2
            stop,Z,K=self.geometry(c)
            if width:
                t,w=self.nodes_for(np.clip((c-x)/width,-11.,11.),np.full_like(x,11.))
                y=x[:,None]+width*t
                d=y-c[:,None]
                e=self.b*np.exp(y)+self.P*np.exp(eta*y)+self.f+np.exp(-alpha*y)*(self.N+Z[:,None])
                payoff=stop+np.sum(w*(e-stop[:,None]),axis=1)+corr
                risk=1.+np.sum(w*(self.risk(d,b)-1.),axis=1)
            else:
                payoff=np.where(x<=c,stop,E+Z*np.exp(-alpha*x))
                risk=self.risk(np.maximum(x-c,0.),b)
            err=(K-self.C0)/self.width-expit(self.bias+u*payoff-v*risk)
            left=np.where(err>0,c,left)
            right=np.where(err<=0,c,right)
        c=(left+right)/2
        if not width:c=np.where(x<=star,star,c)
        return self.b*np.exp(c)-self.base,c
    def table(self,b):
        subs=[]
        for grid in [np.linspace(star,0.,1001),np.linspace(0.,.5,25001)]:
            q,_=self.common(grid,b,0.)
            subs.append(CubicSpline(grid,q))
        return subs
    def individual(self,x,width,table):
        y=np.zeros_like(x)
        t=np.clip((star-x)/width,-11,11)
        z=np.clip(-x/width,t,11.)
        for top,fn in [(z,table[0]),(np.full_like(x,11.),table[1])]:
            p,w=self.nodes_for(t,top)
            y+=np.sum(w*fn(x[:,None]+width*p),axis=1)
            t=top
        return y

def run(path):
    ref=read(here/'RESULT.json')
    pin=read(here/'SOURCE_MANIFEST.json')
    assert digest(here/'SOURCE_MANIFEST.json')==ref['source']
    for name,h in pin['files'].items():assert digest(here.parent.parent/name)==h
    raw,y,g=data(path,pin)
    o=Independent()
    report=dict(source=digest(here/'RESULT.json'),script=digest(Path(__file__)),equity_source_error=o.equity_error,
        bias_difference=abs(o.bias-ref['checks']['bias']),checks={},audio={})
    for b in [1.5,6.]:
        table=o.table(b)
        comp=ref['checks']['roster'][str(b)]
        records={'value':[],'stop':[],'x':[],'beta':[]}
        for w in (.005,.02):
            x=star+w*np.array([-2.,0.,2.])
            for name in ('individual','common'):
                def signal(x,b):
                    if name=='individual':return o.individual(x,w,table if b in (1.5,6.) else o.table(b)),ndtr((star-x)/w)
                    value,c=o.common(x,b,w)
                    return value,ndtr((c-x)/w)
                v,p=signal(x,b)
                h=1.e-6
                dx=(signal(x+h,b)[0]-signal(x-h,b)[0])/(2*h)
                k=1.e-3
                db=(signal(x,b+k)[0]-signal(x,b-k)[0])/(2*k)
                expected=[r for r in comp['population'] if r['model']==name and r['width']==w]
                for code,measured,key in [('value',v,'delta'),('stop',p,'stop'),('x',dx,'xgrad'),('beta',db,'beta_grad')]:
                    records[code].append(peak(measured-np.array([r[key] for r in expected])))
        report['checks'][str(b)]={k:max(v) for k,v in records.items()}
        print(b,report['checks'][str(b)],flush=True)
    # The same held-out winner hashes are checked using a separate training implementation.
    _,p=setup()
    Z=raw.reshape(960,96)
    X=(Z-Z[:480].mean(0))/Z[:480].std(0)
    means=lambda f:np.vstack([f[:480][y[:480]==i].mean(0) for i in range(10)])
    U=means(X)
    S=np.cov(X[:480]-U[y[:480]],rowvar=False,bias=True)
    P=cho_solve(cho_factor(S+np.eye(96)*np.trace(S)/96.),(U-X[:480].mean(0)).T)
    unit=lambda v:v/np.sqrt(np.sum(v**2,axis=1,keepdims=True))
    A=unit(X@P)
    q=A@unit(means(A)).T
    T=np.where(y[:480,None]==np.arange(10),*p['targets'][::-1])
    def score(v):
        a=v.reshape(960,10)
        sd=a[:480].std(0)
        use=sd>1e-13
        H=np.c_[(a[:,use]-a[:480,use].mean(0))/sd[use],np.ones(960)]
        Q,R=np.linalg.qr(np.vstack((H[:480],np.eye(H.shape[1])*np.sqrt(.48))),mode='reduced')
        W=np.linalg.solve(R,Q[:480].T@T)
        winners=(H[480:]@W).argmax(1) if use.any() else np.zeros(480,dtype=int)
        return sha(winners.astype('u1').tobytes())
    grid=np.linspace(star-.041,star+.041,2051)
    for w in [0.,.005,.02]:
        if w:
            v,c=o.common(grid,6.,w)
            fn=CubicSpline(grid,v)
            cutoff=CubicSpline(grid,c)
        for name,offset in [('mixed',-.04*q),('stopped',-.02*(1.+q))]:
            x=star+offset.ravel()
            target=ref['audio'][name]
            assert int((x<=star).sum())==target['deterministic_stop']
            for mode in (['individual','common'] if w else ['deterministic']):
                if mode=='individual':
                    value=o.individual(x,w,table)
                    prob=ndtr((star-x)/w)
                elif mode=='common':
                    value=fn(x)
                    prob=ndtr((cutoff(x)-x)/w)
                else:
                    value,_=o.common(x,6.,0.)
                    prob=(x<=star).astype(float)
                row=target['arms'][mode+'_'+str(w)]
                report['audio'][name+'_'+mode+'_'+str(w)]=dict(
                    message=score(value)==row['message']['winner_hash'],
                    frequency=score(prob)==row['frequency']['winner_hash'])
        print('audio',w,flush=True)
    # Quantify genuine underflow and finite-population failure.
    with mp.workdps(100):
        probability=mp.erfc(40/mp.sqrt(2))/2
        conditional=1-mp.mpf(1024)*probability
        report['tail40_active_mass']=mp.nstr(probability,30)
        report['tail40_any_active_upper_1024']=mp.nstr(probability*1024,30)
    return report

if __name__=='__main__':
    r=run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:json.dump(r,f,indent=2)

