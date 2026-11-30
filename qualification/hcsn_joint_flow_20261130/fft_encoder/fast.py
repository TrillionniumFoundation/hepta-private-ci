"""Batched transition of a uniform moving-wall frame via Toeplitz/Hankel products."""
import numpy as np
from scipy.fft import rfft,irfft,next_fast_len
from scipy.special import ndtr
from resolution import grid, W, S, DT, M, A, Basis

def transition(p,mu,delta,g):
    h=g[1]-g[0];n=len(g);shape=p.shape
    z=np.arange(1-n,n)*h;z0=np.arange(2*n-1)*h
    step=mu[...,None]*DT;d=delta[...,None]
    x=g-d;active=x>0;x=np.maximum(x,0)
    c=np.exp(-2*mu[...,None]*x/(S*S))
    # Total image mass above zero can be computed before FFT. Discard only
    # contributions smaller than 2e-17 per row to control dynamic range.
    image_total=c*ndtr((-x+step)/W)
    pa=p*active
    # Exponential balancing removes the growing reflected-row weight for
    # negative drifts before FFT. c_i b_(j+i) = c_i exp(-ai)
    # times exp(a(j+i)) b_(j+i), followed by exp(-aj).
    a=np.maximum(-2*mu*h/(S*S),0.)[...,None]
    idx=np.arange(n)
    pi=np.where(image_total>2e-17,pa*c*np.exp(-a*idx),0.)
    def band(u):
        z=-np.abs(u/W);width=h/(2*W)
        return ndtr(z+width)-ndtr(z-width)
    aa=band(z+d-step)
    bb=band(z0+2*g[0]-d-step)*np.exp(a*np.arange(2*n-1))
    m=next_fast_len(3*n-2,real=True)
    am=rfft(pa,m,axis=-1)*rfft(aa,m,axis=-1)
    bi=rfft(pi[...,::-1],m,axis=-1)*rfft(bb,m,axis=-1)
    main=irfft(am,m,axis=-1)[...,n-1:2*n-1]
    image=irfft(bi,m,axis=-1)[...,n-1:2*n-1]*np.exp(-a*idx)
    new=main-image
    first=(g[1]+g[0])/2;last=(g[-1]+g[-2])/2
    al=ndtr((-x-step)/W);bl=ndtr((x-step)/W)
    # First edge is at zero; final bin includes the entire upper tail.
    def cdf_diff(lo,hi):
        return np.where(lo+hi>0,ndtr(-lo)-ndtr(-hi),ndtr(hi)-ndtr(lo))
    k0=cdf_diff((-x-step)/W,(first-x-step)/W)-c*cdf_diff((x-step)/W,(first+x-step)/W)
    kn=ndtr((x+step-last)/W)-c*ndtr((-last-x+step)/W)
    new[...,0]=np.sum(pa*k0,axis=-1);new[...,-1]=np.sum(pa*kn,axis=-1)
    f=np.where(active,al+image_total,1.);hit=np.sum(p*f,axis=-1)
    return np.maximum(new,0.),hit,float(max(-new.min(),0.))

class Frozen:
    def __init__(self,b,refine,cap,shape):
        self.b=b;self.g=grid(refine,cap);self.ix=np.argmin(abs(self.g-.26))
        self.p=np.zeros(shape+(len(self.g),));self.p[...,self.ix]=1.;self.r=np.zeros(shape);self.l=np.zeros(shape)
        self.e,self.q=b.values(self.g)
        self.E=np.full(shape,b.e26);self.Q=np.full(shape,b.q26)
        self.max_negative=0.;self.max_mass=0.
    def step(self,d,w):
        mu=M+.20*d-.14*(self.E-self.b.e26)-.14*(self.Q-self.b.q26)
        p,hit,neg=transition(self.p,mu,w-self.l,self.g)
        p[...,self.ix]+=self.r;self.p=p;self.r=hit;self.l=w
        self.max_negative=max(neg,self.max_negative)
        self.max_mass=max(self.max_mass,float(abs(p.sum(axis=-1)+hit-1).max()))
        self.E=(p@self.e)*np.exp(w);self.Q=(p@self.q)*np.exp(w)
        return np.stack([hit,(p@self.g)/.56,(w/A+1)/2,self.E/np.exp(A),self.Q/np.exp(A)],axis=-1)

def encode(x,b,settings,return_first=False):
    out=[];max_mass=0.;max_neg=0.;first=None
    for i in range(0,len(x),32):
        z=np.tanh(x[i:i+32]);shape=z[:,0].shape
        one=Frozen(b,*settings,shape);two=Frozen(b,*settings,shape);ports=[];tr=[]
        for t in range(20):
            if shape[1]==1:driver=z[:,t-1] if t else np.zeros(shape)
            else:driver=np.roll(z[:,t],-1,axis=1)
            h=one.step(z[:,t],A*driver)
            u=np.tanh(2*(h[...,0]-.10)+(h[...,1]-.45)+h[...,3]-h[...,4])
            w=A*np.tanh(.75*(2*h[...,2]-1)+(h[...,0]-.10))
            v=two.step(u,w);ports.append(v)
            if return_first and i==0:tr.append(np.r_[h[0,0],v[0,0]])
        if return_first and i==0:first=np.stack(tr)
        max_mass=max(max_mass,one.max_mass,two.max_mass);max_neg=max(max_neg,one.max_negative,two.max_negative)
        f=np.stack(ports,axis=1).reshape(shape[0],4,5,shape[1],5).mean(axis=2)
        out.append(f.reshape(shape[0],-1))
    return np.concatenate(out),dict(mass=max_mass,clipped_negative=max_neg),first
