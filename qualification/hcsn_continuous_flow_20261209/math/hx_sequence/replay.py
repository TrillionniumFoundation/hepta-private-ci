"""Independent reconstruction via scalar inverse and Picard map in normalized cost."""
from pathlib import Path
import hashlib,json,sys,math,os,time
import numpy as np
from scipy.optimize import brentq
from scipy.special import ndtr,expit
from scipy.interpolate import CubicSpline
from numpy.polynomial.chebyshev import Chebyshev
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from hx_exact_reference import Parameters, boundary, equity
from label_audit.audit import raw_data
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

class Reference:
    def __init__(self):
        P=read(ROOT/'hx_cost_boundary/cases.json')
        p=Parameters(**dict(P['base_parameters'],r=3/32,delta=5/64,sigma=.25,recovery=.1,maturity=1,liquidity=.01))
        b,g,e=boundary(p),p.gamma,p.eta
        self.g=g
        self.eq=Chebyshev.interpolate(lambda x:np.array([equity(t,p,b) for t in x]),16,domain=(.03,.13))
        self.eq_error=max(abs(self.eq(t)-equity(t,p,b)) for t in np.linspace(.03,.13,65))
        assert self.eq_error<1e-9
        z=math.exp(-p.r/10)
        k0=z*equity(.2,p,b)
        C=(p.recovery*b-(1-p.tax)*p.coupon-p.p)/p.r
        A=((1-e)*b-e*C)/(g+e)
        D=(-(1+g)*b-g*C)/(g+e)
        def value(c):
            u,v,w=b*np.exp(c),A*np.exp(-g*c),D*np.exp(e*c)
            derivative=u-g*v+e*w
            rho=1-z*np.exp(-g*(.2-c))
            return k0-(C+u+v+w)-rho*derivative/g,derivative*np.exp(g*c)/g,-np.exp(g*c)/rho
        L=value(-.004)[0]
        span=value(-.016)[0]-L
        grid=np.linspace(0,1,2049)
        c=np.array([brentq(lambda t:value(t)[0]-L-q*span,-.0160001,-.0039999,xtol=1e-16) for q in grid])
        _,u,v=value(c)
        self.inv=CubicSpline(grid,np.column_stack([(-.01-c)/.006,u,v]))
        c0=-.002
        rho=1-z*math.exp(-g*(.2-c0))
        qmin=(1+g)*b*math.exp(-.018)/2
        nm=2*math.exp(-g*(.03-c0))/rho
        self.se=3/(span*nm)
        self.sn=3/(span*(2*g*g*nm/(rho*rho*qmin)))
        self.mid=self.inv(.5)
        self.peak=0.
        self.steps=0

    def forward(self,arm,X,P):
        if len(X)>1024:return np.vstack([self.forward(arm,X[i:i+1024],P) for i in range(0,len(X),1024)])
        ug=self.se*(.0625+.375*expit(P['ug'])) if 'ug' in P and arm not in ('Risk','NoPrice') else 0.
        wg=self.sn*(.0625+.375*expit(P['wg'])) if 'wg' in P and arm not in ('Equity','NoPrice') else 0.
        outputs=[]
        state=np.zeros((len(X),26))
        available=np.ones_like(state)
        for obs in X.transpose(1,0,2):
            z,q=np.split(P['b']+obs@P['w']+state@P['rec'],2,axis=1)
            if arm=='Gate':
                message=np.tanh(z/2)
                prob=expit(-q)
            else:
                x=.03+.1*expit(q)
                h=np.exp(-self.g*x)
                r=z+ug*self.eq(x)
                v=expit(r+h*(ug*self.mid[1]+wg*self.mid[2]))
                if arm not in ('Mid','NoPrice'):
                    for j in range(32):
                        yz=self.inv(v)
                        nextv=expit(r+h*(ug*yz[:,:,1]+wg*yz[:,:,2]))
                        err=float(np.max(abs(nextv-v)))
                        if err<2e-13:break
                        v=nextv
                    else:raise ArithmeticError(err)
                    self.peak=max(self.peak,err)
                    self.steps=max(self.steps,j+1)
                    message=yz[:,:,0]
                else:
                    message=self.inv(v)[:,:,0]
                gap=x+.010+.006*message
                tau=.1
                sig=.25*math.sqrt(tau)
                prob=ndtr((-gap+tau/64)/sig)+np.exp(.5*gap)*ndtr((-gap-tau/64)/sig)
            fired=prob*available
            state=(1-fired)*state+fired*message
            available=1-fired if arm!='NoWait' else 1.
            outputs.append(state)
        return np.column_stack(outputs)@P['out']+P['intercept']

def assess(data,folder):
    x,y,split=raw_data(data)
    x=x.reshape(-1,8,2)/50.-1.
    m=split==2
    out=read(folder/'RESULT.json')
    for key,h in out['evidence'].items():assert sha(folder/key)==h,key
    res={}
    r=Reference()
    weight=np.load(folder/'WEIGHTS.npz')
    scores=np.load(folder/'SCORES.npz')
    clocks=np.load(folder/'CLOCKS.npz')
    for name,row in out['models'].items():
        rng=np.random.default_rng(row['seed'])
        stream=hashlib.sha256()
        for _ in range(32):stream.update(rng.permutation(5995).astype('<i8').tobytes())
        assert stream.hexdigest()==row['stream_sha256']
        t=np.cumsum(clocks[name][:,0])
        assert row['stops']['wall']['updates']==int(np.searchsorted(t,1e9,side='right'))
        assert row['stops']['updates']['wall_ns']==int(t[1503])
        for budget in ['updates','wall']:
            tag=name+'_'+budget
            P={k[len(tag)+1:]:weight[k] for k in weight if k.startswith(tag+'_')}
            arm=row['model']
            A=r.forward(arm,np.concatenate([x,x[m,::-1]]),P)
            target=np.concatenate([scores[tag],scores[tag+'_reversed_public']])
            err=float(abs(A-target).max())
            winner=A.argmax(1)
            delta=int((winner!=target.argmax(1)).sum())
            real=y[m]
            guess=winner[:len(x)][m]
            assert err<2e-6 and delta==0,(tag,err,delta)
            assert int((guess==real).sum())==row['stops'][budget]['public']['correct']
            stat=dict(max_logit_error=err,winner_diff=delta)
            if arm=='Flow' and budget=='updates':
                def interventions(pred):
                    ok=pred==real
                    old=guess==real
                    return dict(flips=int((pred!=guess).sum()),correct=int(ok.sum()),won=int((ok&~old).sum()),lost=int((old&~ok).sum()))
                effects={}
                for k in ['NoWait','Mid','NoPrice','NoRec','Last','Interior']:
                    alt=P if k!='NoRec' else dict(P,rec=np.zeros_like(P['rec']))
                    subset=x[m]
                    if k=='Last':subset=np.repeat(subset[:,-1:],8,axis=1)
                    if k=='Interior':subset=subset[:,[0,6,5,4,3,2,1,7]]
                    effects[k]=interventions(r.forward(k,subset,alt).argmax(1))
                stat['frozen_intervention']=effects
            res[tag]=stat
            print(tag,err,flush=True)
    summary=dict(scores=res,peak=max(m['max_logit_error'] for m in res.values()),
                  files_sha256=sha(folder/'RESULT.json'),eq_err=r.eq_error,
                  fixed_residual=r.peak,worst_iterations=r.steps,passed=True)
    return summary
if __name__=='__main__':
    v=assess(Path(sys.argv[1]),Path(sys.argv[2]))
    with (HERE/'AUDIT.json').open('x') as f:json.dump(v,f,indent=2)

