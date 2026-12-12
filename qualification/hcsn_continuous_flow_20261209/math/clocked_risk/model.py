"""Reward maximization and loss minimization on the same moving renewal wall."""
from dataclasses import dataclass
from functools import cached_property
import numpy as np
from scipy.special import hyp1f1


def moment(m,u,lam):
    """Signed primitive of s^m exp(-lam*s) from 0 to u, including u<0."""
    u=np.asarray(u)
    return u**(m+1)*hyp1f1(m+1,m+2,-lam*u)/(m+1)


@dataclass(frozen=True)
class Problem:
    D:float=.35
    r:float=.4
    c:float=.9
    L:float=1.1
    a:float=.74
    d:float=.16
    lower:float=-.15
    upper:float=.05
    speed:float=.315
    order:int=3
    lam:float=4.

    def __post_init__(self):
        if not (self.D>0 and self.r>0 and self.d>0 and self.lower<self.upper<self.a<self.L
                and self.speed>=0 and self.order>=1 and self.order%2 and self.lam>0):
            raise ValueError('positive model, ordered guard and odd contact order required')
        if self.bounds['stop_margin']<0:raise ValueError('insufficient left-tail decay')

    @property
    def eta(self):return np.exp(-self.r*self.d)

    @property
    def k(self):return np.sqrt(self.r/self.D)

    def primitive(self,b,x):
        m,lam=self.order,self.lam
        u=x-b
        z=self.L-b
        I=moment(m,u,lam)
        h=u**m*np.exp(-lam*u)
        V=z*I-moment(m+1,u,lam)
        dx=(self.L-x)*h
        db=-dx-I
        dxx=np.exp(-lam*u)*u**(m-1)*((m-lam*u)*(self.L-x)-u)
        return V,dx,db,dxx

    @cached_property
    def bounds(self):
        m,lam,V=self.order,self.lam,self.speed
        Z=self.L-self.lower
        M=(m+1)/(self.a-self.upper)+1/(self.L-self.a)
        Nmin=self.primitive(self.upper,self.a)[0]
        Fmax=self.primitive(self.lower,self.L)[0]/Nmin
        w=min(m/lam,Z)
        G=w**m*np.exp(-lam*w)
        Fb=(Z*G+moment(m,Z,lam))/Nmin+M*Fmax
        Fxx=(1+lam*Z)*G/Nmin
        B=self.r*Fmax+V*Fb+self.D*Fxx
        epsilon=.8*self.r/B
        return dict(M=M,Nmin=Nmin,Fmax=Fmax,Fb_abs=Fb,negative_Fxx=Fxx,
             stop_margin=self.D*lam**2-V*lam-self.r-V*M,epsilon=epsilon,
             min_P=1-epsilon*Fmax,min_running=self.r-epsilon*B)

    @property
    def eps(self):return self.bounds['epsilon']

    @property
    def costs(self):
        return np.array([self.eta,1-self.eta*(1-self.eps)])

    @property
    def reset(self):return np.array([1.,1.-self.eps])

    @property
    def jump(self):
        """Add signed charge to discounted future reset pair."""
        return self.costs*np.array([-1.,1.])

    def original(self,b,x):
        k=self.k
        return (x-self.c+np.sinh(k*(.5*(b+self.L)-x))/(k*np.cosh(.5*k*(self.L-b))))/self.r

    def equity(self,b,x,v):
        k=self.k
        x=np.asarray(x)
        positive=x>b
        site=np.maximum(x,b)
        U0=self.original(b,b)
        N=self.original(b,self.a)-U0
        if np.min(N)<=0:raise ValueError('invalid normalized equity denominator')
        F=(self.original(b,site)-U0)/N
        slope=(1-np.cosh(k*(.5*(b+self.L)-site))/np.cosh(.5*k*(self.L-b)))/(self.r*N)
        sensitive=.5/(self.r*np.cosh(.5*k*(self.L-b))**2)
        phi=lambda y:np.cosh(k*(self.L-y))
        db=sensitive*(phi(site)-phi(b)-F*(phi(self.a)-phi(b)))/N
        reward=(x-self.c-self.r*U0)/N-v*db
        return np.where(positive,F,0.),np.where(positive,slope,0.),np.where(positive,db,0.),reward

    def risk(self,b,x,v):
        x=np.asarray(x)
        F,dx,db,dxx=self.primitive(b,x)
        N,_,dN,_=self.primitive(b,self.a)
        normal=F/N
        partial=(db-normal*dN)/N
        loss=self.r+self.eps*(self.D*dxx/N+v*partial-self.r*normal)
        return (np.where(x>b,1-self.eps*normal,1.),
            np.where(x>b,-self.eps*dx/N,0.),np.where(x>b,-self.eps*partial,0.),loss)

    def evaluate(self,b,x,v):
        if not (self.lower-1e-12<=b<=self.upper+1e-12 and abs(v)<=self.speed+1.e-12
                and np.max(x)<=self.L+1.e-12):
            raise ValueError('outside wall or velocity bounds')
        return tuple(np.stack(items,axis=-1) for items in zip(self.equity(b,x,v),self.risk(b,x,v)))


def schedule(t):
    return -.05+.10*np.sin(np.pi*t),.10*np.pi*np.cos(np.pi*t)

