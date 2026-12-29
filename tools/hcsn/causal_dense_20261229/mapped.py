"""Read-only execution from a dense F32 stream. No model generator at inference."""
import ctypes as C
import hashlib
from pathlib import Path
import json
import numpy as np
import sys
ROOT=Path(__file__).resolve().parent
STEM=ROOT.parent/'causal_stem_20261229'
sys.path.insert(0,str(STEM))
from stem import F, Stem, SIZES, check


class Device:
    def __init__(self, lib):
        self.calls=0
        self.f=C.CDLL(str(Path(lib).resolve())).evaluate
        self.f.argtypes=[C.c_void_p]*3+[C.c_int]*3
        self.f.restype=C.c_int
    def __call__(self,x,w):
        a=np.ascontiguousarray(x,dtype='<f4')
        b=np.ascontiguousarray(w,dtype='<f4')
        check(a.ndim>=2 and b.ndim==2 and a.shape[-1]==b.shape[-1],'matmul')
        c,d=b.shape
        n=a.size//d
        y=np.empty((*a.shape[:-1],c),dtype='<f4')
        err=self.f(a.ctypes.data,b.ctypes.data,y.ctypes.data,n,d,c)
        check(err==0,f'CUDA or BLAS failure {err}')
        self.calls+=1
        return y


class RHS:
    """Represent a transposed read-only device operand for NumPy's @."""
    __array_priority__=10000
    def __init__(self,w,mul):
        self.w,self.mul=w,mul
    @property
    def T(self):
        return self
    def __rmatmul__(self,a):
        return self.mul(a,self.w)


def verify(path, manifest):
    check(sys.byteorder=='little','little endian host required')
    check(manifest['bytes']==path.stat().st_size==manifest['weights']*4,'length')
    data=np.memmap(path,mode='r',dtype='<f4')
    full=hashlib.sha256()
    tensors={}
    offset=0
    for name,shape,count,h in manifest['tensors']:
        check(name not in tensors and np.prod(shape)==count,'manifest entry')
        t=data[offset:offset+count].reshape(shape)
        buf=memoryview(t).cast('B')
        check(hashlib.sha256(buf).hexdigest()==h,name)
        full.update(buf)
        offset+=count
        tensors[name]=t
    check(full.hexdigest()==manifest['sha256'] and offset==data.size,'wrong digest')
    return tensors


class Mapped(Stem):
    def __init__(self,size,weights,gpu=None):
        self.preset=size
        self.layers,self.d=SIZES[size]
        self.gain=F(.25)
        self.gpu=gpu
        self.weights=weights
        self.input=self.wrap(weights['input'])
        self.head=weights['head']
        check(len(weights)==self.layers*8+2,'layout')
    def wrap(self,x):
        return x if self.gpu is None else RHS(x,self.gpu)
    def matrix(self,layer,site):
        return self.wrap(self.weights[f'block.{layer}.{site}.W'])
    def bias(self,layer,site):
        return self.weights[f'block.{layer}.{site}.bias']
    def predict(self,keys):
        return (keys@self.wrap(self.head).T).reshape(*keys.shape[:-1],7,4)


def open_model(path,size):
    chk=json.loads((STEM/'results'/size/'manifest.json').read_bytes())
    return verify(path,chk),chk['sha256']
