"""Held-wall solution of the exact discrete Volterra rule and its variations.

The operating wall is constant. Tangent and adjoint wall samples are
independent, because the historical and receiver kernel partials factor.
"""
import numpy as np
from scipy.fft import rfft,irfft,next_fast_len
from scipy.special import erf
from . import history as H,knot_v2 as K


def convolve(x,y):
    x=np.asarray(x)
    y=np.asarray(y)
    m=max(x.ndim,y.ndim)
    x=x.reshape(x.shape+(1,)*(m-x.ndim))
    y=y.reshape(y.shape+(1,)*(m-y.ndim))
    n=len(x)
    length=next_fast_len(len(x)+len(y)-1,real=True)
    z=irfft(rfft(x,n=length,axis=0)*rfft(y,n=length,axis=0),n=length,axis=0)
    return z[:n]


def inverse(a):
    v=np.array([1./a[0]])
    while len(v)<len(a):
        n=min(2*len(v),len(a))
        err=-convolve(a[:n],v)
        err[0]+=2.
        v=convolve(err,v)
    return v


def start(t,dt,p,b):
    """Coefficients on the active initial atom and waiting cohorts."""
    D,r,c,L,a,d=p[:6]
    k=np.sqrt(r/D)
    eta=np.exp(-r*d)
    z=L-a
    def g(x):return (x-c+np.sinh(k*(L-x))/k)/r
    def phi(x):return np.cosh(k*(L-x))
    B=phi(b)-eta*phi(a)
    alpha=-np.tanh(.5*k*(L-b))/(r*k)
    u=t[:,None]-np.r_[0.,H.COHORTS]
    now=u>1e-12
    lag=u[now]
    scale=2*np.sqrt(D*lag)
    J=np.zeros(u.shape,dtype=np.result_type(b,p,float))
    heat=(np.exp(-((b-a)/scale)**2)+np.exp(-((2*L-a-b)/scale)**2))/(np.sqrt(np.pi)*scale)
    J[now]=heat/((4/3)*np.sqrt(dt)/np.sqrt(4*np.pi*D))
    G=np.exp(r*u)*g(a)
    arg=z/scale
    m=L-c-z*erf(arg)-scale/np.sqrt(np.pi)*np.exp(-arg**2)
    sh=.5*np.exp(r*lag)*(np.exp(k*z)*erf(arg+.5*k*scale)+np.exp(-k*z)*erf(-arg+.5*k*scale))
    G[now]=(m+sh/k)/r
    G=G+.5*dt*(eta*g(a)-g(b))*J
    Z=np.exp(r*u)*phi(a)-.5*dt*B*J
    C=G+alpha*Z-(g(b)+alpha*phi(b))
    W=(u< -1.e-12).astype(float)+.5*dt*J
    return np.stack([J,W,C,Z/B],axis=1)




def kernel(n,dt,p,b,past):
    M=K.row(n,dt,p,b,np.full(n-1,past))
    return np.pad(M[:,4:][:,::-1].T,((1,1),(0,0)))


class Held:
    """Use held q for the base solution, any wall time series for jvp."""
    def __init__(self,p,w,q,n,*,derivative=False):
        if n<2 or np.shape(w)!=(3,) or np.shape(p)!=(12,):raise ValueError('shape')
        dt=H.T/n
        if not (.25<p[4]<p[3] and p[0]>0 and p[1]>0 and p[5]>max(dt,H.COHORTS.max())
                and min(w)>=0 and sum(w)<=1):raise ValueError('domain')
        t=dt*np.arange(n+1)
        b,db=H.barrier(q)
        src=np.r_[1.-sum(w),w]
        M=start(t,dt,p,b)
        f=M@src
        A=kernel(n,dt,p,b,b)
        a=-A[:,0].copy()
        a[0]=1.
        inv=inverse(a)
        J=convolve(inv,f[:,0])
        J[0]=0.
        y=f+convolve(A,J)
        y[:,0]=J
        y[0]=f[0]
        self.n=n
        self.inv=inv
        self.A=A
        self.y=y
        self.f=f
        self.a=a
        self.J=J
        self.db=db
        self.derivative=derivative
        if not derivative:return
        h=1.e-27
        def physical(z):
            m=start(t,dt,z,b).imag/h
            k=kernel(n,dt,z,b,b).imag/h
            return m@src+convolve(k,J)
        phys=[physical(p+1j*h*x) for x in H.EYE[:6]]
        mass=M[:,:,1:]-M[:,:,[0]]
        self.sens=np.concatenate((np.stack(phys,axis=2),mass),axis=2)
        current=start(t,dt,p,b+1j*h).imag/h
        direct=kernel(n,dt,p,b+1j*h,b).imag/h
        self.now=current@src+convolve(direct,J)
        self.old=kernel(n,dt,p,b,b+1j*h).imag/h

    def jvp(self,dp,dw,dq):
        if not self.derivative:raise ValueError('request derivative tape')
        if np.shape(dq)!=(self.n+1,):raise ValueError('one variation per wall node')
        dB=self.db*dq
        local=self.sens@np.r_[dp[:6],dw]+self.now*dB[:,None]+convolve(self.old,self.J*dB)
        dj=convolve(self.inv,local[:,0])
        dy=local+convolve(self.A,dj)
        return dy

    def vjp(self,bar):
        if not self.derivative:raise ValueError('request derivative tape')
        if bar.shape!=self.y.shape:raise ValueError('one bar per output')
        a=convolve(self.A,bar[::-1]).sum(1)
        b=bar.copy()
        b[:,0]+=convolve(self.inv,a)[::-1]
        g=np.einsum('ijk,ij->k',self.sens,b)
        db=np.sum(self.now*b,axis=1)+self.J*convolve(self.old,b[::-1]).sum(1)[::-1]
        return g[:6],g[6:],self.db*db

