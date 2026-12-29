"""Structured CPU operators for the exact released book and its analytic cosine source."""
from pathlib import Path
import sys
import math
import numpy as np

HERE = Path(__file__).resolve().parent
STEM = HERE.parent/"causal_stem_20261229"
sys.path.insert(0,str(STEM))
from stem import Stem,F,codebook,basis,SIZES,check,Q,digest
from native import Native


class Cosine:
    """Analytic orthonormal DCT via one real FFT per vector."""
    def __init__(self,book,d):
        check(np.array_equal(book,codebook(d)) and d%2==0,"analytic cosine requires the canonical book")
        self.d = d
        self.norm = np.full(d,math.sqrt(2/d))
        self.norm[0] = 1/math.sqrt(d)
        self.phase = np.exp(-.5j*np.pi*np.arange(d//2+1)/d)
        self.bytes = self.norm.nbytes+self.phase.nbytes

    def apply(self,x,transpose):
        d = self.d
        m = d//2
        if transpose:
            f = np.concatenate((x[:,::2],x[:,::-2]),axis=1).astype("d",copy=False)
            a = np.fft.rfft(f)*self.phase
            y = np.empty(x.shape,dtype="d")
            y[:,:m+1] = a.real
            y[:,m+1:] = -a[:,m-1:0:-1].imag
            return y*self.norm
        f = x/self.norm
        a = np.empty((len(x),m+1),dtype=np.complex128)
        a.real = f[:,:m+1]
        a[:,0].imag = 0
        a[:,1:].imag = -f[:,:m-1:-1]
        u = np.fft.irfft(a*self.phase.conj(),n=d)
        y = np.empty_like(u)
        y[:,::2] = u[:,:m]
        y[:,1::2] = u[:,:m-1:-1]
        return y


def units(n):
    # The three released widths require only factors 2 and 5, with at most one 5.
    z = n//5 if n%5==0 else n
    check(z >= 1 and (z&(z-1))==0,"unsupported divisor")
    if z==1:
        a = np.array([0],dtype="i8")
    elif z==2:
        a = np.array([1],dtype="i8")
    else:
        v = np.array([pow(5,j,z) for j in range(z//4)],dtype="i8")
        a = np.stack((v,-v))%z
    if n!=z:
        k = np.array([1,2,4,3],dtype="i8").reshape((4,)+(1,)*a.ndim)
        a = a+z*((k-a)*pow(z,-1,5)%5)
    check(len(np.unique(a))==a.size and np.gcd(a,n).min()==1,"index enumeration")
    return a


class Scatter:
    def __init__(self,index,address,length):
        self.index,self.address,self.length = index,address,length
        self.unique = len(np.unique(address))==len(address)
        if not self.unique:
            order = np.argsort(address,kind="stable")
            self.src = index[order]
            self.dst,self.starts = np.unique(address[order],return_index=True)
        self.bytes = sum(x.nbytes for x in vars(self).values() if isinstance(x,np.ndarray))

    def expand(self,x):
        u = np.zeros((len(x),self.length))
        if self.unique:
            u[:,self.address] = x[:,self.index]
        else:
            u[:,self.dst] = np.add.reduceat(x[:,self.src],self.starts,axis=1)
        return u


class Indexed:
    """Real-valued matrix product using the stored FP32 entries, including edits."""
    def __init__(self,book,d):
        self.dc = float(book[-1])
        M = 4*d
        rows,cols = 2*np.arange(d)+1,np.arange(1,d)
        self.parts = []
        self.bytes = 8
        self.positions = 0
        for a0 in np.unique(np.gcd(rows,M)):
            a = int(a0)
            sub = M//a
            row_idx = np.flatnonzero(np.gcd(rows,M)==a)
            factors = np.gcd(cols,sub)
            for b0 in np.unique(factors):
                b = int(b0)
                n = sub//b
                col_idx = cols[factors==b]
                ids = units(n)
                inv = np.full(n,-1,dtype=np.int64)
                inv[ids.ravel()] = np.arange(ids.size)
                r = inv[(rows[row_idx]//a)%n]
                c = inv[(col_idx//b)%n]
                check(r.min()>=0 and c.min()>=0,"uncovered address")
                src = Scatter(col_idx,c,ids.size)
                dst = Scatter(row_idx,r,ids.size)
                spec = np.fft.rfftn(book[a*b*ids].astype("d"))
                self.parts.append((src,dst,ids.shape,spec))
                self.bytes += src.bytes+dst.bytes+spec.nbytes
                self.positions += ids.size

    def apply(self,x,transpose):
        x = x.astype("d",copy=False)
        y = np.zeros_like(x)
        if transpose:
            y[:,0] = x.sum(axis=1)*self.dc
        else:
            y[:] = x[:,:1]*self.dc
        for left,right,shape,spec in self.parts:
            src,dst = (right,left) if transpose else (left,right)
            u = src.expand(x).reshape((len(x),)+shape)
            axes = tuple(range(1,u.ndim))
            z = np.fft.rfftn(u,axes=axes)
            a = np.fft.irfftn(z.conj()*spec,s=shape,axes=axes).reshape(len(x),-1)
            y[:,dst.index] += a[:,dst.address]
        return y


class Product:
    __array_priority__ = 10000
    def __init__(self,op,phase,s,site):
        self.op = op
        self.col = np.roll(phase,-7*s)
        self.row = np.roll(phase,13*s)
        self.first,self.second = 17*s+1,31*s+3
        self.transpose = site==3
        self.scale = (.25,.125,.25,1.)[site]

    def __rmatmul__(self,x):
        u = np.roll(x*self.col,-self.second,axis=1)
        y = self.op.apply(u,self.transpose)
        return (np.roll(y,self.first,axis=1)*self.row*self.scale).astype(F)


class Virtual:
    def __init__(self,product):
        self.T = product


class Structured(Stem):
    """Shares the released run(), bias(), predict() and integer-update path."""
    def __init__(self,source,kind):
        with np.load(source,allow_pickle=False) as w:
            check(int(w["version"])==1,"version")
            preset,gain,book,head = str(w["preset"]),F(w["gain"]),w["book"],w["head"]
        self.preset,self.gain = preset,gain
        self.layers,self.d = SIZES[preset]
        d = self.d
        check(0<gain<=2 and book.shape==(4*d+1,) and head.shape==(28,d+1) and
              book.dtype==head.dtype==F and np.isfinite(book).all() and np.isfinite(head).all(),"weights")
        self.book,self.head = book,head
        self.book.flags.writeable=False
        rows = np.arange(d,dtype=np.int32)
        self.phase = np.where(((rows*73+rows**2*17)%199)<99,1,-1).astype(F)
        idx = ((2*rows[:,None]+1)*np.arange(32,dtype=np.int32))%(4*d)
        idx[:,0] = 4*d
        self.input = np.ascontiguousarray(book[idx]*self.phase[:,None]*F(math.sqrt(d)/4))
        self.op = {"cos":Cosine,"table":Indexed}[kind](book,d)
        self.products = tuple(Virtual(Product(self.op,self.phase,i+1,i%4)) for i in range(4*self.layers))
        self.array_bytes = (book.nbytes+head.nbytes+self.input.nbytes+self.phase.nbytes+self.op.bytes+
                            sum(p.T.col.nbytes+p.T.row.nbytes for p in self.products))

    def matrix(self,layer,site):
        return self.products[4*layer+site]

    def run(self,*args,**kwargs):
        check(kwargs.get("trace") is None,"use the original dense model for matrix tracing")
        return super().run(*args,**kwargs)

    def dense(self):
        return Stem(self.preset,self.gain,dict(book=self.book,head=self.head))

    def materialize(self,path=None):
        return self.dense().materialize(path)

    def tensors(self):
        yield from self.dense().tensors()
