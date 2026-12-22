"""Moving absorbing/reflecting population with full physical tangent and adjoint.

Use double precision on moderate widths. States are cell masses, waiting
masses by remaining time, a guarded coordinate and a lagged event rate.
The operator differentiates analytic local maps, then solves tridiagonal
systems in forward or transpose order. No dense state Jacobian is stored.
"""
from dataclasses import dataclass
import numpy as np
from scipy.special import expit
from scipy.linalg import solve_banded

PHYS=('D','r','c','L','a','d')
PARAMS=PHYS+('tau','beta','gain_b','gain_C','gain_N','gain_flux')
OUTPUT=('b','rate','U','C','h','N','K')
DEFAULT=np.array([.35,.4,.9,1.1,.74,.166,.36,-.1,.35,.44,-.12,.09])
I7=np.eye(7)

@dataclass(frozen=True)
class Mesh:
    n:int=20
    m:int=12
    dt:float=.025
    ell:float=-.35
    upper:float=.25

    @property
    def size(self):
        return self.n+self.m+2

    @property
    def centers(self):
        return (np.arange(self.n)+.5)/self.n

    @property
    def times(self):
        return self.dt*np.arange(1,self.m+1)

    def check(self,p):
        if not (self.n>=4 and self.m>=3 and self.dt>0 and self.ell<self.upper):
            raise ValueError('invalid mesh')
        if np.shape(p)!=(len(PARAMS),) or not np.isfinite(p).all():
            raise ValueError('finite model vector required')
        D,r,c,L,a,d,T=p[:7]
        if not (min(D,r,d,T)>0 and self.upper<a<L):
            raise ValueError('positive parameters and strict guard needed')
        if not (1.5<d/self.dt<self.m-.5):
            raise ValueError('insufficient delay slots')
        if min((a-self.upper)/(L-self.upper),(L-a)/(L-self.ell))<=1/self.n:
            raise ValueError('reset requires one-cell clearance at both walls')
        if not (.1<np.sqrt(r/D)*(L-self.upper) and np.sqrt(r/D)*(L-self.ell)<20):
            raise ValueError('use this implementation for moderate kZ')

    def wall(self,q):
        s=expit(q)
        return self.ell+(self.upper-self.ell)*s,(self.upper-self.ell)*s*(1-s)


def spline(offset):
    """Centered cardinal B2 and derivative wrt its argument."""
    a=np.abs(offset)
    tail=np.maximum(1.5-a,0.)
    return (np.where(a<.5,.75-offset*offset,.5*tail**2),
            np.where(a<.5,-2*offset,-np.sign(offset)*tail))


def waiting(g,p):
    weights,prime=spline(np.arange(1,g.m+1)-p[5]/g.dt)
    return weights,-prime/g.dt


def fields(g,p,b):
    """C,N readouts use the same rounded law as the waiting register.

    Jacobian last axis is D,r,c,L,a,d,b. Sites are fixed ALE or a or b.
    """
    D,r,c,L,a,d=p[:6]
    eD,er,ec,eL,ea,ed,eb=I7
    t=g.times
    w,dw=waiting(g,p)
    discounts=np.exp(-r*t)
    eta=w@discounts
    deta=(dw@discounts)*ed-(w@(t*discounts))*er
    k=np.sqrt(r/D)
    dk=.5*k*(er/r-eD/D)
    Z=L-b
    dZ=eL-eb
    x=g.centers
    y=np.r_[b+x*Z,a,b]
    dy=np.vstack([eb+x[:,None]*dZ,ea,eb])
    mid=.5*(b+L)
    z=k*(mid-y)
    dz=(mid-y)[:,None]*dk+k*(.5*(eb+eL)-dy)
    W=k*Z
    dW=Z*dk+k*dZ
    f=np.sinh(z)/np.cosh(.5*W)
    df=(np.cosh(z)/np.cosh(.5*W))[:,None]*dz-.5*f[:,None]*np.tanh(.5*W)*dW
    U=(y-c+f/k)/r
    dU=(dy-ec+df/k-f[:,None]*dk/k**2-U[:,None]*er)/r
    zL=k*(L-y)
    dzL=(L-y)[:,None]*dk+k*(eL-dy)
    h=np.cosh(zL)/np.cosh(W)
    dh=h[:,None]*(np.tanh(zL)[:,None]*dzL-np.tanh(W)*dW)
    rho=1-eta*h[-2]
    if rho<=0:raise ArithmeticError('renewal denominator')
    drho=-h[-2]*deta-eta*dh[-2]
    K=eta*U[-2]-U[-1]
    dK=deta*U[-2]+eta*dU[-2]-dU[-1]
    if K<=0:raise ValueError('positive cost family required')
    # Remaining time is independent of d at fixed mesh. Release weights vary.
    fu=np.r_[U[:-2],discounts*U[-2]]
    dfu=np.vstack((dU[:-2],discounts[:,None]*(dU[-2]-t[:,None]*U[-2]*er)))
    fh=np.r_[h[:-2],discounts*h[-2]]
    dfh=np.vstack((dh[:-2],discounts[:,None]*(dh[-2]-t[:,None]*h[-2]*er)))
    tab=np.stack([fu,fu-U[-1],fh,fh/rho],axis=1)
    jac=np.stack([dfu,dfu-dU[-1],dfh,dfh/rho-fh[:,None]*drho/rho**2],axis=1)
    return tab,jac,K,dK


def observe(g,p,s):
    b,db=g.wall(s[-2])
    tab,jac,K,dK=fields(g,p,b)
    y=np.r_[b,s[-1],s[:-2]@tab,K]
    h=np.zeros((len(y),g.size+6))
    h[0,g.size-2]=db
    h[1,g.size-1]=1.
    h[2:6,:g.size-2]=tab.T
    du=np.vstack((np.einsum('i,ijk->jk',s[:-2],jac),dK))
    h[2:,g.size-2]=du[:,6]*db
    h[2:,g.size:]=du[:,:6]
    return y,h


def bernoulli(z):
    """z/expm1(z), with a series near zero."""
    out=np.empty_like(z)
    jac=np.empty_like(z)
    i=np.abs(z)<.01
    v=z[i]
    out[i]=1-.5*v+v*v*(1/12+v*v*(-1/720+v*v/30240))
    jac[i]=-.5+v*(1/6+v*v*(-1/180+v*v/5040))
    v=z[~i]
    den=np.expm1(v)
    out[~i]=v/den
    jac[~i]=(den-v*np.exp(v))/den**2
    return out,jac


def geometry(g,p,b,b1):
    """Return implicit band matrix, source, flux coefficient and partials.

    Local partial coordinates D,L,a,b,b_next.
    """
    eD,eL,ea,eb,eb1=np.eye(5)
    D,L,a=p[[0,3,4]]
    Z=L-.5*(b+b1)
    dZ=eL-.5*(eb+eb1)
    speed=(b1-b)/g.dt
    ds=(eb1-eb)/g.dt
    H=1/g.n
    coef=D/(Z*H)**2
    dcoef=coef*(eD/D-2*dZ/Z)
    face=np.arange(1,g.n)*H
    pe=-H*(1-face)*speed*Z/D
    if not np.max(abs(pe))<60:raise ValueError('Peclet domain exceeded')
    dpe=-H*(1-face[:,None])/D*(speed*dZ+Z*ds-speed*Z*eD/D)
    vr,dvr=bernoulli(-pe)
    vl,dvl=bernoulli(pe)
    right,left=coef*vr,coef*vl
    dr=vr[:,None]*dcoef-coef*dvr[:,None]*dpe
    dl=vl[:,None]*dcoef+coef*dvl[:,None]*dpe
    lam=2*coef
    dlam=2*dcoef
    # Site at midpoint b, new release enters this interval's implicit balance.
    xa=(a-.5*(b+b1))/Z
    dxa=(ea-.5*(eb+eb1)-xa*dZ)/Z
    src,dsrc=spline((g.centers-xa)*g.n)
    dsrc=-g.n*dsrc[:,None]*dxa
    A=np.zeros((3,g.n))
    A[1]=1.
    A[1,:-1]+=g.dt*right
    A[1,1:]+=g.dt*left
    A[1,0]+=g.dt*lam
    A[0,1:]=-g.dt*left
    A[2,:-1]=-g.dt*right
    return A,src,lam,dsrc,dlam,dr,dl


def transpose_bands(A):
    B=np.zeros_like(A)
    B[1]=A[1]
    B[0,1:]=A[2,:-1]
    B[2,:-1]=A[0,1:]
    return B


@dataclass
class Tape:
    g:Mesh
    A:np.ndarray
    rho:np.ndarray
    lam:float
    dl:np.ndarray
    dR:np.ndarray
    w:np.ndarray
    wd:np.ndarray
    db:float
    db1:float
    qr:np.ndarray

    def jvp(self,ds,dp,dx,*,drop_delay=False):
        """One direction, including source and waiting derivatives."""
        n,g=self.g.n,self.g
        dq=self.qr@np.r_[ds,dp,dx]
        dgeo=np.r_[dp[[0,3,4]],self.db*ds[-2],self.db1*dq]
        rhs=ds[:n]+ds[n]*self.rho+self.dR@dgeo
        dm=solve_banded((1,1),self.A,rhs)
        dE=g.dt*self.lam*dm[0]+self.dl@dgeo
        dr=np.r_[ds[n+1:-2],0.]+dE*self.w
        if not drop_delay:dr+=self.wd*dp[5]
        return np.r_[dm,dr,dq,dE/g.dt]

    def vjp(self,bar):
        """Adjoint of a step. No dense trajectory Jacobian."""
        n,g=self.g.n,self.g
        dv=np.zeros_like(self.qr)
        dE=self.w@bar[n:-2]+bar[-1]/g.dt
        dv[g.size+5]=self.wd@bar[n:-2]
        dv[n+1:g.size-2]=bar[n:-3]
        rhs=bar[:n].copy()
        rhs[0]+=g.dt*self.lam*dE
        ds=solve_banded((1,1),transpose_bands(self.A),rhs)
        dv[:n]=ds
        dv[n]=self.rho@ds
        geo=self.dR.T@ds+self.dl*dE
        dv[g.size+np.array([0,3,4])]+=geo[:3]
        dv[g.size-2]+=self.db*geo[3]
        dv+=(self.db1*geo[4]+bar[-2])*self.qr
        return dv[:g.size],dv[g.size:-1],dv[-1]


def step(g,p,s,x,obs,*,prescribed=False):
    y,H=obs
    b,db=g.wall(s[-2])
    n,N=g.n,g.size
    qr=np.zeros(N+len(p)+1)
    if prescribed:
        q1=x
        qr[-1]=1.
    else:
        jj=[0,3,5,1]
        w=p[8:].copy()
        w[0]-=1.
        ratio=g.dt/p[6]
        drive=x+p[7]+w@y[jj]
        q1=s[-2]+ratio*drive
        qr[:N+6]=ratio*(w@H[jj])
        qr[N-2]+=1
        qr[N+6]=-ratio*drive/p[6]
        qr[N+7]=ratio
        qr[N+8:-1]=ratio*y[jj]
        qr[-1]=ratio
    b1,db1=g.wall(q1)
    A,rho,lam,drho,dlam,dr,dl=geometry(g,p,b,b1)
    u=solve_banded((1,1),A,s[:n]+rho*s[n])
    E=g.dt*lam*u[0]
    w,dw=waiting(g,p)
    r=np.r_[s[n+1:-2],0.]+w*E
    # dR evaluated at fixed new mass u. Includes dA times u and reset motion.
    dR=s[n]*drho
    flux=g.dt*(u[:-1,None]*dr-u[1:,None]*dl)
    dR[:-1]-=flux
    dR[1:]+=flux
    de=g.dt*u[0]*dlam
    dR[0]-=de
    st=np.r_[u,r,q1,E/g.dt]
    if np.any(st[:-2]<0) or not np.isfinite(st).all():
        raise ArithmeticError('invalid state, no clipping')
    return st,Tape(g,A,rho,lam,de,dR,w,dw*E,db,db1,qr)


@dataclass
class Path:
    states:np.ndarray
    values:np.ndarray
    obs:list
    maps:list

    def jvp(self,initial,dp,dx,*,drop_delay=False):
        if np.shape(dx)!=(len(self.maps),):raise ValueError('one direction per input')
        ds=[np.asarray(initial)]
        for op,d in zip(self.maps,dx):
            ds.append(op.jvp(ds[-1],dp,d,drop_delay=drop_delay))
        dy=[H@np.r_[d,dp[:6]] for H,d in zip(self.obs,ds)]
        return np.array(ds),np.array(dy)

    def vjp(self,state_bars,value_bars):
        if state_bars.shape!=self.states.shape or value_bars.shape!=self.values.shape:
            raise ValueError('cotangent shapes')
        g=np.zeros(self.states.shape[1])
        dp=np.zeros(len(PARAMS))
        dx=np.empty(len(self.maps))
        for t in range(len(self.maps),-1,-1):
            h=self.obs[t].T@value_bars[t]
            g+=state_bars[t]+h[:-6]
            dp[:6]+=h[-6:]
            if t:
                g,local,dx[t-1]=self.maps[t-1].vjp(g)
                dp+=local
        return g,dp,dx


def rollout(g,p,s,x,*,prescribed=False):
    """Prescribed mode uses each input as the next protected coordinate."""
    g.check(p)
    x=np.asarray(x,dtype=float)
    s=np.asarray(s,dtype=float)
    if (s.shape!=(g.size,) or not np.isfinite(s).all() or np.any(s[:-2]<0)
        or x.ndim!=1 or not np.isfinite(x).all()):
        raise ValueError('invalid initial state or drive')
    states=[s]
    vals=[]
    jac=[]
    tape=[]
    for xt in x:
        out,H=observe(g,p,states[-1])
        st,op=step(g,p,states[-1],xt,(out,H),prescribed=prescribed)
        states.append(st)
        vals.append(out)
        jac.append(H)
        tape.append(op)
    out,H=observe(g,p,states[-1])
    vals.append(out)
    jac.append(H)
    return Path(np.array(states),np.array(vals),jac,tape)


def equilibrium(g,p,q):
    """Direct stationary solution for a held q, unit total mass."""
    g.check(p)
    b,_=g.wall(q)
    A,rho,lam,*_=geometry(g,p,b,b)
    Q=A.copy()
    Q[1]-=1.
    u=solve_banded((1,1),Q,g.dt*rho)
    w,_=waiting(g,p)
    R=g.dt*np.cumsum(w[::-1])[::-1]
    gain=1/(u.sum()+R.sum())
    return np.r_[gain*u,gain*R,q,gain]

