"""One full 504-row B panel. Read the same raw rows for any GEPA query."""
from array import array
import ctypes as c
from hashlib import sha256

from lineage_source import check
from metro_mix import SUPPORT

WIDTH=1656
END=714
N=462
U=c.c_uint64
PTR=c.POINTER(U)
IN=c.POINTER(c.c_uint16)
OUT=U*END
PRIOR=U*N
MASS=c.CFUNCTYPE(U,U)
QUANT=c.CFUNCTYPE(U,U,U)
LOSS=c.CFUNCTYPE(U,U,U,U)
INVALID=2**64-1


def pack(heads,days):
    check(tuple(heads)==SUPPORT and len(days)==21 and all(len(day)==24 for day in days))
    raw=array("H")
    for p in heads.values():
        check(len(p)==6 and min(p)>=0 and max(p)<=1024)
        raw.extend(p)
    for d,day in enumerate(days):
        for j,(h,b,x,z,y) in enumerate(day):
            check(h==j and b==int(d%7>=5) and x in (0,1) and z in (0,1) and y in (0,1))
            raw.append(8*h+4*b+2*x+z+256*y)
    check(raw.itemsize==2 and len(raw)==WIDTH)
    return (c.c_uint16*WIDTH).from_buffer(raw)


class Driver:
    def __init__(self,path,sig,loss,mass,quant):
        check(path.is_file() and not path.is_symlink() and sha256(path.read_bytes()).hexdigest()==sig)
        self.lib=c.CDLL(str(path.resolve()),mode=c.RTLD_LOCAL)
        self.meter=self.lib.reg49_meter
        self.meter.argtypes=[IN,c.c_size_t,c.c_size_t,c.c_size_t]
        self.meter.restype=U
        self.batch=self.lib.reg49_batch
        self.batch.argtypes=[IN,c.c_size_t,PTR,c.c_size_t,PTR,c.c_size_t,LOSS,MASS,QUANT]
        self.batch.restype=U
        self.callbacks=c.cast(loss,LOSS),c.cast(mass,MASS),c.cast(quant,QUANT)

    def measure(self,data,i,j):
        check(type(data) is c.c_uint16*WIDTH and 0<=i<10 and 0<=j<6)
        v=self.meter(data,WIDTH,i,j)
        check(v!=INVALID)
        return v

    def run(self,data,prior):
        check(type(data) is c.c_uint16*WIDTH and len(prior)==N)
        check(all(type(x) is int and 0<=x<=576*6144**2 for x in prior))
        out=OUT()
        check(self.batch(data,WIDTH,PRIOR(*prior),N,out,END,*self.callbacks)==1)
        return [[i//6,i%6,m] for i,m in enumerate(out[:60])],out[60:522],out[522:]
