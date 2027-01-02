"""Quadratic time, linear-memory held-wall implementation using shared kernels."""
import numpy as np
from scipy.signal import lfilter
from . import held as A,history as H


def apply(k,x):
    return np.stack([np.convolve(col,x)[:len(x)] for col in k.T],axis=1)


def transpose(k,y):
    return sum(np.convolve(col,z[::-1])[:len(y)][::-1] for col,z in zip(k.T,y.T))


def solver(a,x):
    return lfilter([1.],a,x)


def direct(k,f,a):
    j=solver(a,f[:,0])
    return np.c_[j,f[:,1:]+apply(k[:,1:],j)]


def spectral(k,f,a):
    j=A.convolve(A.inverse(a),f[:,0])
    j[0]=0.
    y=f+A.convolve(k,j)
    y[:,0]=j
    y[0]=f[0]
    return y


class Shared:
    def __init__(self,p,w,q,n,*,derivative=False):
        if n<2 or np.shape(w)!=(3,) or np.shape(p)!=(12,):raise ValueError('shape')
        dt=H.T/n
        if not (.25<p[4]<p[3] and p[0]>0 and p[1]>0 and p[5]>max(dt,H.COHORTS.max())
                and min(w)>=0 and sum(w)<=1):raise ValueError('domain')
        t=dt*np.arange(n+1)
        b,db=H.barrier(q)
        src=np.r_[1.-sum(w),w]
        M=A.start(t,dt,p,b)
        f=M@src
        k=A.kernel(n,dt,p,b,b)
        a=-k[:,0].copy()
        a[0]=1.
        self.y=direct(k,f,a)
        self.k,self.a,self.f=k,a,f
        self.J=self.y[:,0]
        self.db=db
        if not derivative:return
        h=1.e-27
        def physical(z):
            m=A.start(t,dt,z,b).imag/h
            h1=A.kernel(n,dt,z,b,b).imag/h
            return m@src+apply(h1,self.J)
        phys=[physical(p+1j*h*x) for x in H.EYE[:6]]
        mass=M[:,:,1:]-M[:,:,[0]]
        self.sens=np.concatenate((np.stack(phys,axis=2),mass),axis=2)
        current=A.start(t,dt,p,b+1j*h).imag/h
        direct_k=A.kernel(n,dt,p,b+1j*h,b).imag/h
        self.now=current@src+apply(direct_k,self.J)
        self.old=A.kernel(n,dt,p,b,b+1j*h).imag/h

    def jvp(self,dp,dw,dq):
        dB=self.db*dq
        local=self.sens@np.r_[dp[:6],dw]+self.now*dB[:,None]+apply(self.old,self.J*dB)
        dj=solver(self.a,local[:,0])
        return local+apply(self.k,dj)

    def vjp(self,bar):
        z=transpose(self.k,bar)
        b=bar.copy()
        b[:,0]+=solver(self.a,z[::-1])[::-1]
        g=np.einsum('ijk,ij->k',self.sens,b)
        db=np.sum(self.now*b,axis=1)+self.J*transpose(self.old,b)
        return g[:6],g[6:],self.db*db

