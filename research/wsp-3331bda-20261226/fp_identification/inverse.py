"""Finite CTMC inversion. No file I/O or access to a reference archive."""
import os
for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[variable]='1'
from dataclasses import dataclass
import numpy as np
from scipy.linalg import expm, expm_frechet
from scipy.special import ndtr, expit, logit
from scipy.optimize import brentq, least_squares


# Quotient coordinates in order: total jump rate, right jump fraction for d=0,+1,
# recovery rate, normalized reset means (-,+), shared normalized reset width.
CUTS=np.arange(-29,30,2)/32
ANCHOR=(14,15)
REFERENCE_TIME=1.5
RECOVERY_TIME=.75
TOL=1e-9
GRID=np.linspace(.06,.12,17)
LOW=np.array([256*(.35/1.2)**2,.43,.15,.25,-.6,-.6,.06])
HIGH=np.array([256,.57,.85,2.,.6,.6,.12])
U=np.r_[np.arange(-15,16)/16.,-1.,1.]
MASK=(U[:,None]>np.array([-.5,0,.5])).astype(float)


def checked(values,n):
    a=np.asarray(values,dtype=float)
    if a.shape!=(n,) or not np.isfinite(a).all():
        raise ValueError('invalid shape or value')
    return a


def quotient(raw):
    x=checked(raw,8)
    b=.8+.4*expit(x[0])
    k=(16*(.35+.45*expit(x[1]))/b)**2
    z=8/(b*k)
    p0=.5+z*.2*np.tanh(x[3])
    p1=p0+z*.9*np.tanh(x[2])
    return np.array([k,p0,p1,.25+1.75*expit(x[6]),.6*np.tanh(x[5]),
                     .6*np.tanh(x[4]),.06+.06*expit(x[7])])


def scale_interval(theta):
    k,p0,p1,r,l,h,w=checked(theta,7)
    if np.any(theta<=LOW) or np.any(theta>=HIGH):
        raise ValueError('outside physical envelope')
    sd=np.sqrt(k)/16
    gain=(p1-p0)*k/8
    bias=(p0-.5)*k/8
    lo=max(.8,.35/sd)
    hi=min(1.2,.8/sd,.9/abs(gain) if gain else 1.2,.2/abs(bias) if bias else 1.2)
    if not lo<hi:
        raise ValueError('no admissible units')
    return float(lo),float(hi)


def lift(theta,boundary=None):
    lo,hi=scale_interval(theta)
    b=(lo+hi)/2 if boundary is None else float(boundary)
    if not lo<b<hi:
        raise ValueError('inconsistent boundary')
    k,p0,p1,r,l,h,w=theta
    return checked([logit((b-.8)/.4),logit((b*np.sqrt(k)/16-.35)/.45),
                    np.arctanh(b*k*(p1-p0)/(.9*8)),np.arctanh(b*k*(p0-.5)/(.2*8)),
                    np.arctanh(h/.6),np.arctanh(l/.6),logit((r-.25)/1.75),
                    logit((w-.06)/.06)],8)


R=np.zeros((33,33))
L=R.copy()
ii=np.arange(31)
R[ii,np.where(ii==30,32,ii+1)]=1
L[ii,np.where(ii==0,31,ii-1)]=1
R[ii,ii]=L[ii,ii]=-1


def first(k,p,jac=False):
    A=k*(p*R+(1-p)*L)*REFERENCE_TIME
    y=expm(A)[15,31:]
    if not jac:
        return y
    partial=[expm_frechet(A,H,compute_expm=False)[15,31:]
             for H in (A/k,k*(R-L)*REFERENCE_TIME)]
    return y,np.column_stack(partial)


def cdf(c,m,w):
    a=ndtr((-1-m)/w)
    return (ndtr((c-m)/w)-a)/(ndtr((1-m)/w)-a)


def cdf_derivatives(c,m,w):
    def f(x):
        z=(x-m)/w
        dm=-np.exp(-.5*z*z)/(np.sqrt(2*np.pi)*w)
        return ndtr(z),dm,z*dm
    a,am,aw=f(-1)
    b,bm,bw=f(1)
    v,vm,vw=f(c)
    y=(v-a)/(b-a)
    return y,((vm-am)-y*(bm-am))/(b-a),((vw-aw)-y*(bw-aw))/(b-a)


def renewal(theta,d,jac=False):
    k,p0,p1,r,l,h,w=theta
    p=p0+(p1-p0)*d
    A=k*(p*R+(1-p)*L)
    if jac:
        J=np.zeros((7,33,33))
        J[0]=A/k
        J[1]=k*(1-d)*(R-L)
        J[2]=k*d*(R-L)
    for j,m in enumerate((l,h)):
        if jac:
            ps,dm,dw=cdf_derivatives(CUTS,m,w)
            J[j+4,31+j,:31]=r*np.diff(np.r_[0,dm,0])
            J[6,31+j,:31]=r*np.diff(np.r_[0,dw,0])
        else:
            ps=cdf(CUTS,m,w)
        row=np.diff(np.r_[0,ps,1])
        A[j+31,:31]=r*row
        A[j+31,j+31]=-r
        if jac:
            J[3,j+31,:31]=row
            J[3,j+31,j+31]=-1
    return (A,J) if jac else A


def response(theta,cut,jac=False):
    """Six reference readings and one adaptively chosen landing probability."""
    k,p0,p1,r,l,h,w=theta
    if jac:
        both,j0=first(k,p0,True)
        upper,j1=first(k,p1,True)
        J=np.zeros((7,7))
        J[:2,:2]=j0
        J[2,[0,2]]=j1[1]
    else:
        both=first(k,p0)
        upper=first(k,p1)
    y=np.empty(7)
    y[:2]=both
    y[2]=upper[1]
    y[3]=np.exp(-RECOVERY_TIME*r)
    if jac:
        J[3,3]=-RECOVERY_TIME*y[3]
    for i,(side,index) in enumerate([(0,ANCHOR[0]),(1,ANCHOR[1]),cut],4):
        m=(l,h)[side]
        if jac:
            y[i],J[i,4+side],J[i,6]=cdf_derivatives(CUTS[index],m,w)
        else:
            y[i]=cdf(CUTS[index],m,w)
    return (y,J) if jac else y


def root(f,a,b):
    return brentq(f,a,b,xtol=2e-15,rtol=1e-15,maxiter=120)


class Profile:
    """Identified one-dimensional set from six measurements."""
    def __init__(self,six):
        v=checked(six,6)
        if not ((v>0)&(v<1)).all() or v[0]+v[1]>=1:
            raise ValueError('invalid first-passage signal')
        self.six=v.copy()
        p0=expit((np.log(v[1])-np.log(v[0]))/16)
        k=root(lambda k:first(k,p0).sum()-v[0]-v[1],LOW[0],HIGH[0])
        p1=root(lambda u:first(k,u)[1]-v[2],LOW[2],HIGH[2])
        rate=-np.log(v[3])/RECOVERY_TIME
        self.fixed=(k,p0,p1,rate)
        self.grid=np.stack([self.at(w) for w in GRID])

    def at(self,w):
        m=[root(lambda m:cdf(CUTS[j],m,w)-self.six[4+i],-.85,.85)
           for i,j in enumerate(ANCHOR)]
        return np.array([*self.fixed,*m,w])

    def row(self,cut,theta):
        s,i=cut
        return float(cdf(CUTS[i],theta[s+4],theta[6]))

    def select(self):
        rows=np.array([cdf(CUTS[None,:],t[4:6,None],t[-1]) for t in self.grid])
        scores=slopes(rows)
        scores[np.arange(2),ANCHOR]=-np.inf
        choice=np.unravel_index(np.argmax(scores),scores.shape)
        if scores[choice]<=1e-10:
            raise ValueError('insufficient reset separation')
        return tuple(map(int,choice)),float(scores[choice])

    def solve(self,fn,y):
        if not np.isfinite(y):
            raise ValueError('nonfinite reference')
        w=root(lambda w:fn(self.at(w))-y,GRID[0],GRID[-1])
        theta=self.at(w)
        lift(theta)
        if abs(fn(theta)-y)>TOL:
            raise ValueError('unresolved reference')
        return theta

    def landing(self,cut,y):
        side,i=cut
        if side not in (0,1) or not 0<=i<len(CUTS) or i==ANCHOR[side]:
            raise ValueError('duplicate or invalid landing reference')
        return self.solve(lambda theta:self.row(cut,theta),y)


def slopes(values):
    rates=np.diff(values,axis=0)/(GRID[1]-GRID[0])
    return np.maximum(rates.min(0),-rates.max(0))


@dataclass
class Roots:
    """Known prompts and frozen first layer only. No transition tables or raw weights."""
    prior: np.ndarray
    schedule: tuple
    base: np.ndarray
    projection: np.ndarray

    def predict(self,theta,jac=False):
        tables={}
        gens={d:renewal(theta,d,jac) for d in (-1,0,1)}
        banks=[]
        diff=[]
        for mass,schedule in zip(self.prior,self.schedule,strict=True):
            future=mass.copy()
            if jac:
                dmass=np.zeros((7,33))
            readings=[]
            delta=[]
            for tick,(t,d) in enumerate(schedule,1):
                if (t,d) not in tables:
                    if jac:
                        a,da=gens[d]
                        G=t*a
                        tables[t,d]=expm(G),np.array([expm_frechet(G,t*v,compute_expm=False)
                                                      for v in da])
                    else:
                        tables[t,d]=expm(t*gens[d])
                if jac:
                    mat,dmat=tables[t,d]
                    dmass=dmass@mat+future@dmat
                else:
                    mat=tables[t,d]
                future=future@mat
                if tick in (1,2,6):
                    readings.append(future@MASK)
                    if jac:
                        delta.append(dmass@MASK)
            banks.append(np.concatenate(readings))
            if jac:
                diff.append(np.column_stack(delta).T)
        bank=np.array(banks)
        h=np.tanh(self.base+bank@self.projection.T)
        if jac:
            db=np.array(diff)
            dh=(1-h*h)[:,:,None]*(self.projection@db)
            return h,bank,dh,db
        return h

    def select(self,profile):
        score=slopes(np.array([self.predict(t) for t in profile.grid]))
        ix=np.unravel_index(score.argmax(),score.shape)
        if score[ix]<=1e-10:
            raise ValueError('no separating hidden response')
        return tuple(map(int,ix)),float(score[ix])


def gradient(readings,cut,damaged,n_starts=4):
    """Bounded multi-start trust-region least squares with an exact Jacobian."""
    y=checked(readings,7)
    best=np.inf
    nfev=njev=0
    sol=None
    starts=[damaged,[80,.5,.5,1.,0.,0.,.09],[45,.492,.462,1.5,-.14,.14,.078],
            [145,.506,.524,.72,.14,-.14,.105]]
    losses=[]
    for x0 in starts[:n_starts]:
        state=[None,None]
        def value(x):
            if state[0] is None or not np.array_equal(x,state[0]):
                state[:]=x.copy(),response(x,cut,True)
            return state[1]
        result=least_squares(lambda x:value(x)[0]-y,x0,jac=lambda x:value(x)[1],
                             method='trf',bounds=(LOW,HIGH),ftol=1e-14,xtol=1e-14,
                             gtol=1e-14,x_scale='jac',max_nfev=256)
        nfev+=result.nfev
        njev+=result.njev
        losses.append(float(2*result.cost))
        try:
            lift(result.x)
        except ValueError:
            continue
        if result.cost<best:
            best=result.cost
            sol=result.x.copy()
    if sol is None:
        raise ValueError('no realizable fit')
    return sol,dict(residuals=losses,nfev=int(nfev),njev=int(njev))


def guarded(six,roots,landing_read,hidden_read):
    """Return a candidate only on two consistent measurements. Not a provenance test."""
    if landing_read is None or hidden_read is None:
        return None,dict(status='insufficient_reference')
    try:
        path=Profile(six)
        where,_=path.select()
        selected,_=roots.select(path)
        y=landing_read(where)
        h=hidden_read(selected)
        theta=path.landing(where,y)
        mismatch=float(abs(roots.predict(theta)[selected]-h))
        fit=float(np.max(abs(response(theta,where)-np.r_[six,y])))
        if not np.isfinite([mismatch,fit]).all() or max(mismatch,fit)>TOL:
            return None,dict(status='inconsistent',hidden_error=mismatch if np.isfinite(mismatch) else None)
        return theta,dict(status='consistent',hidden_error=mismatch,physical_error=fit)
    except (ValueError,ArithmeticError,RuntimeError):
        return None,dict(status='inadmissible')
