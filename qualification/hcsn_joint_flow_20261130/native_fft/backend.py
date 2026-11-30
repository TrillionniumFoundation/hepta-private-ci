"""Python and C++ double-precision 110-bin recurrent encoders with shared configurable gains."""
import ctypes
import threading
from pathlib import Path
import numpy as np
from fast import transition
from resolution import grid,M,A

def ptr(x):return x.ctypes.data_as(ctypes.POINTER(ctypes.c_double))
class Native:
    def __init__(self,so,b,variant=(4,2.06)):
        self.lib=ctypes.CDLL(str(Path(so).resolve()))
        fp=ctypes.POINTER(ctypes.c_double);self.lib.hepta_create.argtypes=[ctypes.c_int,ctypes.c_int,fp,fp,fp]
        self.lib.hepta_create.restype=ctypes.c_void_p
        self.lib.hepta_encode.argtypes=[ctypes.c_void_p,fp,ctypes.c_int,ctypes.c_int,fp,fp]
        self.lib.hepta_encode.restype=ctypes.c_int
        self.lib.hepta_destroy.argtypes=[ctypes.c_void_p];self.lib.hepta_destroy.restype=None
        self.lock=threading.Lock();g=grid(*variant);e,q=b.values(g);reset=np.argmin(abs(g-.26))
        self.handle=self.lib.hepta_create(len(g),int(reset),ptr(g),ptr(e),ptr(q))
        if not self.handle:raise RuntimeError("FFTW workspace creation failed")
    def close(self):
        with self.lock:
            if self.handle:self.lib.hepta_destroy(self.handle);self.handle=None
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def __call__(self,x,gain):
        x=np.ascontiguousarray(x,dtype=float);gain=np.ascontiguousarray(gain,dtype=float)
        if gain.shape==(3,):gain=np.tile(gain,2)
        if x.ndim!=3 or x.shape[1]!=20 or not x.shape[2] or gain.shape!=(6,):raise ValueError("expected x[samples,20,channels] and 3 or 6 gains")
        if not np.isfinite(x).all() or not np.isfinite(gain).all():raise ValueError("nonfinite input")
        out=np.empty((len(x),20*x.shape[2]))
        with self.lock:
            if not self.handle:raise RuntimeError("closed native encoder")
            err=self.lib.hepta_encode(self.handle,ptr(x),len(x),x.shape[2],ptr(gain),ptr(out))
        if err:raise ValueError("native population propagation failed")
        return out

class Python:
    def __init__(self,b,variant=(4,2.06)):
        self.g=grid(*variant);self.r=np.argmin(abs(self.g-.26));self.e,self.q=b.values(self.g)
    def __call__(self,x,gains):
        gain=np.asarray(gains).reshape(-1,3);g=self.g;ix=self.r;be=self.e;bq=self.q
        def cell(p,held,old,eo,qo,drive,wall,gn):
            mu=M+gn[0]*drive+gn[1]*(be[ix]-eo)+gn[2]*(bq[ix]-qo)
            pn,hit,neg=transition(p,mu,wall-old,g);pn[...,ix]+=held
            e=(pn@be)*np.exp(wall);q=(pn@bq)*np.exp(wall)
            ports=np.stack([hit,(pn@g)/.56,(wall/A+1)/2,e/np.exp(A),q/np.exp(A)],axis=-1)
            return (pn,hit,wall,e,q),ports
        out=[]
        for lo in range(0,len(x),32):
            z=np.tanh(x[lo:lo+32]);shape=z[:,0].shape;p=np.zeros(shape+(len(g),));p[...,ix]=1.
            first=(p,np.zeros(shape),np.zeros(shape),np.full(shape,be[ix]),np.full(shape,bq[ix]))
            second=first;hist=[]
            for t in range(20):
                o=(z[:,t-1] if t else np.zeros(shape)) if shape[1]==1 else np.roll(z[:,t],-1,axis=1)
                first,h=cell(*first,z[:,t],A*o,gain[0])
                u=np.tanh(2*(h[...,0]-.10)+h[...,1]-.45+h[...,3]-h[...,4])
                wall=A*np.tanh(.75*(2*h[...,2]-1)+h[...,0]-.10)
                second,h=cell(*second,u,wall,gain[-1]);hist.append(h)
            f=np.stack(hist,axis=1).reshape(shape[0],4,5,shape[1],5).mean(axis=2)
            out.append(f.reshape(shape[0],-1))
        return np.concatenate(out)
