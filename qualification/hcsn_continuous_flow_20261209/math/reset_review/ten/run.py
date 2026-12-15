"""Recovered two-link ten-class physical BP and frozen-weight evaluation."""
import os
os.sched_setaffinity(0,{0})
from pathlib import Path
import numpy as np,ctypes,sys,json,hashlib,tempfile,subprocess,time
from scipy.special import expit,softmax,logsumexp
from threadpoolctl import threadpool_info
from label_audit.audit import raw_data
from ..clock import sha,base,pin,wall,mx
from ..path_gradient.train import run as old
here=Path(__file__).resolve().parent
H=16
K=4
P=442
A=17*H
modes=('sampled','blend','expected','scaled_tanh','tanh')
MIX={'sampled':1.,'blend':.125,'expected':0.}
clock=time.perf_counter

def initialize(seed):
    gen=np.random.default_rng(seed)
    return np.r_[.3*gen.normal(size=16*H),np.zeros(H),.1*gen.normal(size=H*10),np.zeros(10)]

def cast(b,bits):
    if not bits:return b
    first=wall(.2)
    step=(wall(.5)-first)/(2**bits-1)
    return first+step*np.rint((b-first)/step)

def evaluate(X,Y,p,mode,L,U=None,bits=0,grad=False,direct=False):
    assert not (grad and bits)
    W=p[:A].reshape(17,H);V=p[A:].reshape(H+1,10)
    h=X@W
    pilot=None
    if mode in MIX:
        b,j=old.emit(h)
        b=cast(b,bits)
        a,da=old.decode(b)
        lam=MIX[mode] if U is not None else 0.
        if direct:
            value,dz=old.event_layer(b,U,lam)
            D=dz*j
        else:
            if lam<1.:
                G,T=old.exact(a)
            if lam:
                f,df,var=L.sample(a,U)
                pilot=float(np.mean(var)*lam**2/(U.shape[-2]*.05**2))
                if lam==1.:G,T=f,df
                else:G,T=(1-lam)*G+lam*f,(1-lam)*T+lam*df
            value=(G-old.exact(.35)[0])/.05
            D=T*da*j/.05
    else:
        scale=2. if mode=='scaled_tanh' else 1.
        t=np.tanh(h/scale)
        value=scale*t
        D=1.-t*t
    linear=value@V[:-1]+V[-1]
    if mode in MIX:
        b,j=old.emit(linear)
        f,df=old.output_layer(cast(b,bits))
        J=df*j
    elif mode=='scaled_tanh':
        t=np.tanh(.5*linear)
        f=2*t;J=1.-t*t
    else:f=linear;J=1.
    loss=float(np.mean(logsumexp(f,axis=1)-np.sum(f*Y,axis=1)))
    g=None
    if grad:
        r=(softmax(f,axis=1)-Y)*J/len(Y)
        dh=(r@V[:-1].T)*D
        g=np.r_[(X.T@dh).ravel(),(value.T@r).ravel(),r.sum(0)]
    return loss,f,g,value,pilot

def train(seed,mode,X,Y,L,epochs=6,batch=64,lr=.03):
    """Fresh reconstruction, with explicit schedule. No archived parameters loaded."""
    p=initialize(seed)
    rng=np.random.default_rng(10100+seed)
    paths=np.random.default_rng(10200+seed)
    m=np.zeros_like(p)
    v=np.zeros_like(p)
    n=0
    for _ in range(epochs):
        idx=rng.permutation(len(X))
        for start in range(0,len(X),batch):
            z=idx[start:start+batch]
            U=None if not MIX.get(mode,0.) else paths.random((len(z),16,4,K))
            g=evaluate(X[z],Y[z],p,mode,L,U,grad=True)[2]
            n+=1
            m=.9*m+.1*g
            v=.999*v+.001*g*g
            p-=lr*(m/(1.-.9**n))/(np.sqrt(v/(1.-.999**n))+1.e-8)
    return p,dict(updates=n,epochs=epochs,batch=batch,lr=lr)

class Lookup:
    def __init__(self,temp):
        start=clock()
        so=temp/'paths.so'
        subprocess.run(['cc','-O3','-fPIC','-std=c11','-shared',str(here/'paths.c'),'-o',str(so),'-lm'],check=True)
        self.lib=ctypes.CDLL(str(so))
        arr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
        self.lib.evaluate.argtypes=[ctypes.c_int]*5+[ctypes.c_double]*3+[arr]*6
        self.lib.evaluate.restype=ctypes.c_int64
        self.build=clock()-start
        self.tails=0
        self.draws=0
        self.na=65
        self.step=.02
        self.limit=24.
        self.nb=2405
        start=clock()
        grid=expit((np.arange(self.nb)-2)*self.step-self.limit)
        shape=(self.na,self.nb)
        u=np.broadcast_to(grid[None,:,None,None],shape+(1,2))
        a=np.broadcast_to(np.linspace(.2,.5,self.na)[:,None],shape)
        T,D=old.sample_times(a,u)
        self.data=np.ascontiguousarray(np.stack([
            np.stack([T[:,:,0,0],D[:,:,0,0]],axis=-1),
            np.stack([T[:,:,0,1]-T[:,:,0,0]-old.tau,D[:,:,0,1]-D[:,:,0,0]],axis=-1)]))
        self.setup=clock()-start
    def sample(self,a,U):
        v,d,r=np.empty((3,)+a.shape)
        n=self.lib.evaluate(a.size,U.shape[-2],U.shape[-1],self.na,self.nb,self.step,self.limit,
                            old.tau,self.data,np.ascontiguousarray(a),np.ascontiguousarray(U),v,d,r)
        assert n>=0
        self.tails+=int(n);self.draws+=U.size
        return v,d,r

