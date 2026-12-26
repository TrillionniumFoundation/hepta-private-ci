"""Float32 CUDA prefill and a separate host implementation. These are fixed, tiny decoder configs."""
import ctypes as ct
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

LAYOUT = ("input_layernorm","self_attn.q_proj","self_attn.k_proj","self_attn.v_proj",
          "self_attn.o_proj","post_attention_layernorm","mlp.gate_proj","mlp.up_proj",
          "mlp.down_proj","self_attn.q_norm","self_attn.k_norm")
BASE = Path(__file__).resolve().parent


def require(test,label):
    if not test:
        raise ValueError(label)


def body(x):
    return json.dumps(x,sort_keys=True,allow_nan=False,separators=(",",":")).encode()


@dataclass(frozen=True)
class Shape:
    d:int
    heads:int
    kv:int
    width:int
    ff:int
    layers:int
    qk:bool
    eps:float
    theta:int

    def __post_init__(self):
        require(0<self.d<=2048 and 0<self.heads<=32 and 0<self.kv<=self.heads and
                self.heads%self.kv==0 and self.width in (16,64,128) and
                0<self.ff<=8192 and 0<self.layers<=40 and
                0<self.eps<1 and self.theta>1,"config")

    def sizes(self):
        q,k,d,f,r = self.heads*self.width,self.kv*self.width,self.d,self.ff,self.width
        return ((d,),(q,d),(k,d),(k,d),(d,q),(d,),(f,d),(f,d),(d,f),(r,),(r,))[:11 if self.qk else 9]

    def params(self):
        for i in range(self.layers):
            for j,size in enumerate(self.sizes()):
                yield 11*i+j,f"model.layers.{i}.{LAYOUT[j]}.weight",size
        yield self.layers*11,"model.norm.weight",(self.d,)


def array(a,size):
    z = np.asarray(a,dtype=np.float32,order="C")
    require(z.shape==size and np.isfinite(z).all(),"array")
    return z


def table(shape,n):
    frequency = shape.theta**(-np.arange(0,shape.width,2,dtype=np.float64)/shape.width)
    t = np.arange(n,dtype=np.float64)[:,None]*frequency
    return np.ascontiguousarray(np.concatenate((np.cos(t),np.sin(t)),axis=1),np.float32)


class Engine:
    def __init__(self,lib,shape,weights):
        c = self.c = ct.CDLL(str(Path(lib).resolve(strict=True)))
        p,i = ct.c_void_p,ct.c_int
        c.create_model.argtypes = [i]*7+[ct.c_float]
        c.create_model.restype = p
        c.upload.argtypes = [p,i,p,i]
        c.upload.restype = i
        c.prefill.argtypes = [p,i,p,p,p]
        c.prefill.restype = i
        c.release.argtypes = [p]
        c.release.restype = None
        self.shape = shape
        self.obj = c.create_model(shape.d,shape.heads,shape.kv,shape.width,shape.ff,shape.layers,
                                  int(shape.qk),shape.eps)
        require(self.obj,"GPU allocation")
        try:
            for slot,key,size in shape.params():
                x = array(weights(key),size)
                require(c.upload(self.obj,slot,x.ctypes.data,x.size)==0,"upload")
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.obj:
            self.c.release(self.obj)
            self.obj = None

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()

    def prefill(self,emb):
        require(self.obj and 0<len(emb)<=512,"length or engine")
        x = array(emb,(len(emb),self.shape.d))
        y = np.empty_like(x)
        rope = table(self.shape,len(x))
        ret = self.c.prefill(self.obj,len(x),x.ctypes.data,rope.ctypes.data,y.ctypes.data)
        require(ret==0 and np.isfinite(y).all(),f"prefill {ret}")
        return y

def reference(shape,weights,emb,dtype=np.float64):
    """Host oracle, explicit KV-head repeat, complex RoPE, dense causal softmax."""
    s,n = shape,len(emb)
    x = np.asarray(emb,dtype)
    require(0<n<=512 and x.shape==(n,s.d),"host input")
    rot = (np.arange(n)[:,None]*np.exp(-np.log(s.theta)*np.arange(s.width//2)/(s.width//2)))
    unit = np.exp(1j*rot).astype(np.complex128 if dtype is np.float64 else np.complex64)

    def normalized(row,scale):
        return row*scale/np.sqrt(np.mean(row**2,axis=-1,keepdims=True)+s.eps)

    def rotated(row):
        a,b = np.split(row,2,axis=-1)
        u = (a+1j*b)*unit[:,None,:]
        return np.concatenate([u.real,u.imag],axis=-1)

    mask = np.triu(np.full((n,n),-np.inf,dtype=dtype),1)
    for i in range(s.layers):
        def weight(j):
            return np.asarray(weights(f"model.layers.{i}.{LAYOUT[j]}.weight"),dtype)

        z = normalized(x,weight(0))
        q,k,v = [(z@weight(j).T).reshape(n,-1,s.width) for j in (1,2,3)]
        if s.qk:
            q,k = normalized(q,weight(9)),normalized(k,weight(10))
        q = rotated(q).transpose(1,0,2)
        k = rotated(k).repeat(s.heads//s.kv,axis=1).transpose(1,2,0)
        v = v.repeat(s.heads//s.kv,axis=1).transpose(1,0,2)
        attn = (q@k)/np.sqrt(dtype(s.width))+mask
        prob = np.exp(attn-attn.max(axis=-1,keepdims=True))
        prob /= prob.sum(axis=-1,keepdims=True)
        mixed = (prob@v).transpose(1,0,2).reshape(n,-1)
        x = x+mixed@weight(4).T
        z = normalized(x,weight(5))
        gate,up = z@weight(6).T,z@weight(7).T
        x = x+((gate*np.exp(-np.logaddexp(0, -gate)))*up)@weight(8).T
    return normalized(x,np.asarray(weights("model.norm.weight"),dtype))


def mock(shape,rng):
    def make(size):
        if len(size)==1:
            return rng.uniform(.5,1.5,size).astype(np.float32)
        return rng.normal(0,.55/np.sqrt(size[-1]),size).astype(np.float32)
    return {key:make(size) for _,key,size in shape.params()}


def distance(a,b):
    size = np.linalg.norm(b.astype(np.float64),axis=-1)
    return float(np.max(np.linalg.norm(a.astype(np.float64)-b,axis=-1)/np.maximum(size,1e-9)))
