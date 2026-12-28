"""Explicit differential of the jointly pasted contract in its maturity.

All derivatives in this file hold log distance fixed. Not a derivative in V.
"""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"debt_put"))
from solution import HX,contract,pair

class Priced:
    def __init__(self,m,alpha=.9,liquidity=.03):
        h,q=contract(m=m,alpha=alpha,liquidity=liquidity)
        if h.P!=1 or not h.R>h.r:raise ValueError("positive extra rate, unit principal")
        self.h,self.q=h,q
        k,R,r=h.kappa,h.R,h.r
        g=h._terms(0.,R)[1]
        fx=np.exp(-.5*(h.a*h.s)**2)/(h.s*m*np.sqrt(2*np.pi))
        e=np.exp(-R*m)
        dq=fx*(1-q*e)/g
        z=q*e
        dz=(dq-R*q)*e
        tail=h._tail(0.)
        j0,jR=(h._resolvent(0.,s,tail)[1] for s in (0.,R))
        J=j0-q*jR
        Jm=(1-z)*tail[1]-dq*jR
        b1=(1-h.tax)*R*k/r/(1+k)
        b0=((1-e)*k/r+e*J)/m/(1+k)
        db0=(e*(R*k/r+Jm-R*J)/(1+k)-b0)/m
        u=alpha*b0-z
        v=1-alpha*b1
        assert u>0 and v>0
        y=u/(u+v)
        dy=v*(alpha*db0-dz)/(u+v)**2
        assert abs(h.B-((1-y)*b0+y*b1))<4e-14 and abs(h.C-R*y)<4e-14
        self.dq=dq
        self.dy=dy
        self.dB=(1-y)*db0+(b1-b0)*dy
        self.dD=-h.D*(R+1/m)-e*dy/m
        self.dK=(1-h.tax)*R*dy+(1-y)*R*e/m-(dy+(1-y)/m)*(1-e)/m
        self.minimum_alpha=z/b0
    def forces(self,x,mixed=False):
        h,q,m=self.h,self.q,self.h.m
        c,p,cx,px=pair(h,q,x)
        y=np.maximum(x,0.)
        tail=h._tail(y)
        (J0,J0x),(Jr,Jrx)=(h._resolvent(y,s,tail) for s in (0.,h.R))
        expm1=np.expm1(-h.kappa*y)
        J=J0-q*Jr
        e=np.exp(-h.R*m)
        dJ=(1-q*e)*tail[0]-self.dq*Jr
        dE=self.dB*(np.expm1(y)-expm1)+self.dK/h.r*expm1-self.dD*J-h.D*dJ
        cm=(1-c)*((1-c)*dE-c*self.dB)/h.B
        f=y*np.exp(-.5*(y/h.s+h.a*h.s)**2)/(m*h.s*np.sqrt(2*np.pi))
        FG=h._terms(y,0.)[0]-h._terms(y,h.R)[0]
        pm=(1-q*e)*f/(1-q)+self.dq*FG/(1-q)**2
        rows=(c,p,cx,px,np.where(y>0,cm,0.),np.where(y>0,pm,0.))
        if mixed:
            L=np.exp(-h.kappa*y)
            dEx=self.dB*(np.exp(y)+h.kappa*L)-self.dK/h.r*h.kappa*L
            dEx-=self.dD*(J0x-q*Jrx)+h.D*((1-q*e)*tail[1]-self.dq*Jrx)
            cxm=(1-c)**2*dEx/h.B-cx*(2*cm/(1-c)+self.dB/h.B)
            fx=(1-y*(y/h.s**2+h.a))*np.exp(-.5*(y/h.s+h.a*h.s)**2)/(m*h.s*np.sqrt(2*np.pi))
            pxm=(1-q*e)*fx/(1-q)+self.dq*(h._terms(y,0.)[1]-h._terms(y,h.R)[1])/(1-q)**2
            rows+= (np.where(y>0,cxm,0.),np.where(y>0,pxm,0.))
        return np.stack(rows,-1)

def risk(m,x,R=.11):
    """Closed risk expression also defined outside the feasible coupon set."""
    h=HX(m=float(m),liquidity=R-.08,alpha=.9)
    a=h._terms(0.,0.)[1]
    b=h._terms(0.,R)[1]
    F=h.hit(x)
    G=h.hit(x,R)
    return (b*F-a*G)/(b-a)

def recover(x,t,alpha=.9,domain=(1.,10.)):
    from scipy.optimize import brentq
    if not x>0: raise ValueError("maturity not identifiable on the absorbing side")
    lo,hi=domain
    if not (risk(lo,x)<=t<=risk(hi,x)):raise ValueError("outside reachable risk range")
    m=brentq(lambda z:risk(z,x)-t,lo,hi,xtol=2e-13)
    obj=Priced(m,alpha)
    d=obj.forces(x)[-1]
    if not d>0:raise ArithmeticError("insufficient precision to invert")
    return m,obj.h.B,1/d

class Fast:
    """C1 tensor product lookup. Return values and partials of *the same* polynomial."""
    def __init__(self,rate=256,nm=64):
        from scipy.interpolate import CubicHermiteSpline
        self.rate=rate
        self.rm=nm/np.log(10.)
        x=np.arange(5*rate+1)/rate
        knots=np.linspace(0.,np.log(10.),nm+1)
        val=[];der=[]
        for m in np.exp(knots):
            r=Priced(m).forces(x,mixed=True)
            val.append(CubicHermiteSpline(x,r[:,:2],r[:,2:4]).c)
            der.append(CubicHermiteSpline(x,m*r[:,4:6],m*r[:,6:8]).c)
        self.table=np.ascontiguousarray(CubicHermiteSpline(knots,val,der).c.transpose(1,3,0,2,4))
    def prepare(self,b):
        # Each column has a log-maturity b. Collapse the b polynomial once per update.
        if not np.all((b>=0)&(b<=np.log(10))):raise ValueError("outside the calibrated horizon")
        i=np.minimum((b*self.rm).astype(int),len(self.table)-1)
        return i,b-i/self.rm
    def at(self,x,p):
        i,t=p
        y=np.maximum(x,0.)
        if not np.all(y<5.):raise ValueError("outside distance grid")
        j=(y*self.rate).astype(int)
        h=self.table[i,j]
        t=t[...,None,None]
        a,b,c,d=np.moveaxis(h,-3,0)
        v=((a*t+b)*t+c)*t+d
        dm=(3*a*t+2*b)*t+c
        e=(y-j/self.rate)[...,None]
        def poly(coef):
            u,v,w,z=np.moveaxis(coef,-2,0)
            return ((u*e+v)*e+w)*e+z
        u,vv,w,_=np.moveaxis(v,-2,0)
        return poly(v), (3*u*e+2*vv)*e+w, poly(dm)
