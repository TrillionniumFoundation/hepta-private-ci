"""Smooth reset-age derivative in finite-time moment control.

The base history kernel has an explicit first derivative jump at u=0.
Subtract the non-smooth part before trapezoidal sampling, and integrate
that part analytically against the piecewise-linear flux history.
"""
import numpy as np
from . import history as H
from .history import COHORTS,T,MAX,Trace,barrier


def scaled(z,power):
    """Integral [0,1] x^power (exp(z x)-1) dx for power 0 or 1."""
    out=np.zeros_like(z)
    mask=np.abs(z)<.1
    part=z[mask]
    term=np.ones_like(part)
    for j in range(1,16):
        term*=part/j
        out[mask]+=term/(j+power+1)
    arg=z[~mask]
    if power==0:out[~mask]=np.expm1(arg)/arg-1
    else:out[~mask]=(arg*np.exp(arg)-np.expm1(arg))/arg**2-.5
    return out


def integrate(i,dt,r,d):
    # Integrate over each segment, from t_j to min(t_{j+1},t_i-d).
    # Return coefficients on J_1...J_{i-1}. J_0 vanishes, d>dt.
    v=dt*np.arange(i,0,-1)-d
    length=np.where(v.real>0.,np.where(v.real<dt,v,dt),0.)
    rv=r*v
    u=-r*length
    base=np.expm1(rv)
    zeroth=length/r*(base+np.exp(rv)*scaled(u,0))
    first=length**2/r*(.5*base+np.exp(rv)*scaled(u,1))
    right=first/dt
    return (zeroth-right)[1:]+right[:-1]


def correction(i,dt,p):
    r,c,a,d=p[[1,2,4,5]]
    v=dt*np.arange(i-1,0,-1)-d
    trapezoid=dt*np.where(v.real>1.e-12,np.expm1(r*v)/r,0.)
    return (a-c)*(trapezoid-integrate(i,dt,r,d))


def row(i,dt,p,b,hist):
    M=H.row(i,dt,p,b,hist)
    if i>1:M[2,4:]+=correction(i,dt,p)
    return M


def local(i,dt,p,b,hist,source):
    y,op=H.local(i,dt,p,b,hist,source)
    if i>1:
        delta=correction(i,dt,p)
        y=row(i,dt,p,b,hist)@source
        op[1][2]+=delta
        for j in [1,2,4,5]:
            h=1.e-27
            delta=correction(i,dt,p+1j*h*H.EYE[j]).imag/h
            op[4][2,j]+=delta@source[4:]
    return y,op

def simulate(p,w,q0,x,*,prescribed=False,derivative=True):
    n=len(x)
    dt=T/n
    D,r,c,L,a,d,tau,beta,gb,gC,gN,gJ=p
    if not (.25<a<L and D>0 and r>0 and d>COHORTS.max() and tau>0 and
            min(w)>=0. and sum(w)<=1. and d>dt):
        raise ValueError('domain')
    alpha=np.exp(-dt/tau)
    u=np.array([gJ,0.,gC,gN])
    q=np.zeros(n+1)
    q[0]=q0
    y=np.zeros((n+1,4))
    b=np.zeros_like(q)
    db=np.zeros_like(q)
    init=np.r_[1.-sum(w),w]
    coeff=[]
    rule=[]
    for i in range(n+1):
        b[i],db[i]=barrier(q[i])
        source=np.r_[init,y[1:i,0]]
        hist=b[1:i]
        if derivative:
            y[i],op=local(i,dt,p,b[i],hist,source)
            coeff.append(op)
        else:y[i]=row(i,dt,p,b[i],hist)@source
        if i==n:continue
        if prescribed:
            q[i+1]=x[i]
            rule.append(None)
            continue
        R=x[i]+beta+(gb-1)*b[i]+u@y[i]
        target=MAX*np.tanh(R/MAX)
        q[i+1]=alpha*q[i]+(1-alpha)*target
        gain=(1-alpha)*(1-(target/MAX)**2)
        g=np.zeros(12)
        g[6]=(q[i]-target)*alpha*dt/tau**2
        g[7:]=gain*np.r_[1.,b[i],y[i,[2,3,0]]]
        rule.append((alpha+gain*(gb-1)*db[i],gain*u,g,gain))
    return Trace(y,q,db,coeff,rule,prescribed)

