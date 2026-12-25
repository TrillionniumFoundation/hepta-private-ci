"""Fixed-boundary Brownian first-passage writes with stopped-path EM.

This model resets each independent membrane episode at its specified clock start.
Only the stored symbol persists between episodes. It is not a moving-boundary
model and is not the earlier terminal Gaussian-score gate.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import erfcx

ROOT = math.sqrt(2*math.pi)
SMALL_HALF_WIDTH = .05
MAX_ODD_DERIVATIVE = 13
Z_MIN, Z_MAX, U_MAX = 1e-8, 12., 8.


def mills(t):
    """M(t)=Phi(-t)/phi(t), evaluated without a Gaussian-tail quotient."""
    return math.sqrt(math.pi/2)*erfcx(t/math.sqrt(2))


def mills_difference(center, half_width):
    """[M(c-h)-M(c+h)]/(2h), with its continuous h=0 limit.

    The narrow-interval branch retains odd derivatives through order 13.
    This is a qualified FP64 series evaluation, not a machine proof.
    """
    center, half_width = np.broadcast_arrays(
        np.asarray(center,dtype=np.float64), np.asarray(half_width,dtype=np.float64))
    h=np.abs(half_width)
    result=np.empty_like(center)
    small=h<=SMALL_HALF_WIDTH
    if np.any(small):
        c,hs=center[small],h[small]
        prev=mills(c)
        curr=c*prev-1
        value=-curr
        for order in range(2,MAX_ODD_DERIVATIVE+1):
            new=c*curr+(order-1)*prev
            if order%2:
                value-=new*np.power(hs,order-1)/math.factorial(order)
            prev,curr=curr,new
        result[small]=value
    if np.any(~small):
        c,hs=center[~small],h[~small]
        result[~small]=(mills(c-hs)-mills(c+hs))/(2*hs)
    if not np.isfinite(result).all() or np.any(result<=0):
        raise ArithmeticError("positive finite Mills divided difference required")
    return result


def kernel(distance, drift, sigma, window):
    """Analytic hit/survival probabilities and stopped-path sufficient moments.

    Returns unconditional hit_time=E[S*1(hit)] and
    survivor_displacement=E[(X_window-distance)*1(survival)],
    plus conditional means. All boundaries and other parameters are fixed.
    """
    x,nu,s,t=np.broadcast_arrays(*[
        np.asarray(v,dtype=np.float64) for v in (distance,drift,sigma,window)])
    if (not all(np.isfinite(v).all() for v in (x,nu,s,t))
            or np.any(x<=0) or np.any(s<=0) or np.any(t<=0)):
        raise ValueError("finite drift and strictly positive distance/sigma/window required")
    # Explicit physical scale and dimensionless qualification domain.
    if any(np.any((v<1e-12)|(v>1e8)) for v in (x,s,t)) or np.any(np.abs(nu)>1e12):
        raise ValueError("outside qualified physical scale range")
    root_t=np.sqrt(t)
    z=x/s/root_t
    u=nu/s*root_t
    if np.any((z<Z_MIN)|(z>Z_MAX)|(np.abs(u)>U_MAX)):
        raise ValueError("outside qualified 1e-8<=z<=12 and abs(u)<=8 domain")
    mminus,mplus=mills(z-u),mills(z+u)
    total=mminus+mplus
    dd_hit=mills_difference(z,u)
    dd_survival=mills_difference(-u,z)
    log_phi=-.5*np.square(z+u)-math.log(ROOT)
    raw_hit=log_phi+np.log(total)
    raw_survival=log_phi+np.log(2*z)+np.log(dd_survival)
    hit_smaller=raw_hit<=-math.log(2)
    # Compute the smaller probability directly; form the larger log with log1p.
    log_hit=np.empty_like(raw_hit)
    log_survival=np.empty_like(raw_survival)
    log_hit[hit_smaller]=raw_hit[hit_smaller]
    log_survival[hit_smaller]=np.log1p(-np.exp(raw_hit[hit_smaller]))
    log_survival[~hit_smaller]=raw_survival[~hit_smaller]
    log_hit[~hit_smaller]=np.log1p(-np.exp(raw_survival[~hit_smaller]))
    p,q=np.exp(log_hit),np.exp(log_survival)
    hit_mean=t*(2*z*dd_hit/total)
    survivor_mean=s*root_t*(u+mminus/dd_survival)
    if (not all(np.isfinite(v).all() for v in
                (log_hit,log_survival,hit_mean,survivor_mean))
            or np.any(log_hit>0) or np.any(log_survival>0)
            or np.any(hit_mean<=0) or np.any(hit_mean>t*(1+2e-12))
            or np.max(np.abs(p+q-1))>2e-14):
        raise ArithmeticError("first-passage probability or moment invariant failed")
    return dict(hit=p,survival=q,log_hit=log_hit,log_survival=log_survival,
                hit_mean_time=hit_mean,survivor_mean_displacement=survivor_mean,
                hit_time=p*hit_mean,survivor_displacement=q*survivor_mean,
                z=z,u=u)


@dataclass(frozen=True)
class Observation:
    features: np.ndarray
    distance: np.ndarray
    sigma: np.ndarray
    window: np.ndarray
    symbols: np.ndarray
    label: np.ndarray


class FirstPassageWrite:
    """Only drift weights are learned; no latent path or true weights are inputs."""
    def __init__(self, observation, lam=.2):
        x=np.array(observation.features,dtype=np.float64,copy=True)
        if x.ndim!=3 or min(x.shape)<1 or not np.isfinite(x).all():
            raise ValueError("finite N x K x d feature tensor required")
        n,k,d=x.shape
        symbols=np.array(observation.symbols,dtype=np.float64,copy=True)
        label=np.array(observation.label,dtype=np.float64,copy=True)
        if (symbols.shape!=(n,k+1) or label.shape!=(n,)
                or not np.isin(symbols,[-1.,1.]).all()
                or not np.isin(label,[-1.,1.]).all()):
            raise ValueError("binary symbols and terminal labels required")
        if not np.isfinite(lam) or lam<=0:
            raise ValueError("strictly positive ridge precision required")
        fixed=[]
        for a in (observation.distance,observation.sigma,observation.window):
            fixed.append(np.array(np.broadcast_to(np.asarray(a,dtype=np.float64),(n,k)),copy=True))
        kernel(fixed[0],np.zeros((n,k)),fixed[1],fixed[2])
        self.X,self.distance,self.sigma,self.window=x,*fixed
        self.symbols,self.y,self.lam=symbols,label,float(lam)
        self.n,self.steps,self.dim=n,k,d
        self.match=(symbols==label[:,None]).astype(np.float64)
        for a in (self.X,self.distance,self.sigma,self.window,self.symbols,self.y,self.match):
            a.setflags(write=False)

    def terms(self,w,moments=True):
        w=np.asarray(w,dtype=np.float64)
        if w.shape!=(self.dim,) or not np.isfinite(w).all():
            raise ValueError("finite drift weight vector required")
        nu=self.X@w
        values=kernel(self.distance,nu,self.sigma,self.window)
        p,q=values["hit"],values["survival"]
        forward=np.empty((self.steps+1,self.n,2))
        forward[0,:,1]=self.match[:,0]
        forward[0,:,0]=1-self.match[:,0]
        for j in range(self.steps):
            current=q[:,j,None]*forward[j]
            write=p[:,j]*forward[j].sum(1)
            current[:,1]+=write*self.match[:,j+1]
            current[:,0]+=write*(1-self.match[:,j+1])
            forward[j+1]=current
        evidence=forward[-1,:,1]
        if (not np.isfinite(evidence).all() or np.any(evidence<1e-200)
                or np.any(evidence>1+2e-12)):
            raise ArithmeticError("endpoint evidence outside qualified range")
        result=dict(evidence=evidence,drift=nu,kernel=values)
        if not moments:
            return result
        es,ed,hit=[np.empty((self.n,self.steps)) for _ in range(3)]
        future=np.zeros((self.n,2));future[:,1]=1
        for j in range(self.steps-1,-1,-1):
            m=self.match[:,j+1]
            chosen=m*future[:,1]+(1-m)*future[:,0]
            h1=forward[j].sum(1)*chosen
            h0=(forward[j]*future).sum(1)
            if np.max(np.abs((p[:,j]*h1+q[:,j]*h0)/evidence-1))>3e-11:
                raise ArithmeticError("endpoint posterior normalization failed")
            hit[:,j]=p[:,j]*h1/evidence
            es[:,j]=(values["hit_time"][:,j]*h1+
                     self.window[:,j]*q[:,j]*h0)/evidence
            ed[:,j]=(-self.distance[:,j]*p[:,j]*h1+
                     values["survivor_displacement"][:,j]*h0)/evidence
            future=q[:,j,None]*future+p[:,j,None]*chosen[:,None]
        if (not np.isfinite(es).all() or not np.isfinite(ed).all()
                or np.any(es<=0) or np.any(es>self.window*(1+3e-11))):
            raise ArithmeticError("stopped-path posterior moments invalid")
        return dict(result,expected_time=es,expected_displacement=ed,hit_posterior=hit)

    def objective(self,w):
        values=self.terms(w,moments=False)
        with np.errstate(over="ignore",invalid="ignore"):
            value=-np.log(values["evidence"]).sum()+.5*self.lam*(np.asarray(w)@w)
        if not np.isfinite(value):
            raise ArithmeticError("objective is non-finite")
        return float(value)

    def objective_gradient(self,w):
        values=self.terms(w)
        with np.errstate(over="ignore",invalid="ignore"):
            score=(values["drift"]*values["expected_time"]-values["expected_displacement"])/self.sigma**2
            gradient=np.einsum("nkd,nk->d",self.X,score)+self.lam*np.asarray(w)
            value=-np.log(values["evidence"]).sum()+.5*self.lam*(np.asarray(w)@w)
        if not np.isfinite(value):
            raise ArithmeticError("objective is non-finite")
        if not np.isfinite(gradient).all():
            raise ArithmeticError("objective gradient is non-finite")
        return float(value),gradient

    def em_step(self,w):
        values=self.terms(w)
        flat=self.X.reshape(-1,self.dim)
        weight=(values["expected_time"]/self.sigma**2).ravel()
        normal=flat.T@(weight[:,None]*flat)+self.lam*np.eye(self.dim)
        rhs=flat.T@(values["expected_displacement"]/self.sigma**2).ravel()
        factor=cho_factor(normal,lower=True,check_finite=True)
        proposal=cho_solve(factor,rhs,check_finite=True)
        # The unconstrained exact M step can leave the implementation's numeric domain.
        # In that case refuse; do not clip weights and call the result an exact M step.
        kernel(self.distance,self.X@proposal,self.sigma,self.window)
        return proposal
