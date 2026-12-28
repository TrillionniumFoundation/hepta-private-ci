"""Typed, bounded access to the shared query and concentration library."""
import ctypes as c
from hashlib import sha256
from lineage_source import check
from reg49_native import U,IN,PTR,LOSS,QUANT,WIDTH,INVALID

STATE=64
SIZE=276
OUTPUT=U*SIZE
HISTORY=U*STATE


class Driver:
    def __init__(self,path,sig,callbacks=None):
        check(path.is_file() and not path.is_symlink() and sha256(path.read_bytes()).hexdigest()==sig)
        self.lib=c.CDLL(str(path.resolve()),mode=c.RTLD_LOCAL)
        self.external=self.lib.reg49_meter
        self.external.argtypes=[IN,c.c_size_t,c.c_size_t,c.c_size_t]
        self.external.restype=U
        if callbacks is not None:
            loss,step,quant=callbacks
            self.fn=self.lib.reg50_batch
            self.fn.argtypes=[IN,c.c_size_t,PTR,c.c_size_t,PTR,c.c_size_t,LOSS,QUANT,QUANT]
            self.fn.restype=U
            self.callbacks=c.cast(loss,LOSS),c.cast(step,QUANT),c.cast(quant,QUANT)

    def measure(self,data,i,j):
        check(type(data) is c.c_uint16*WIDTH and 0<=i<10 and 0<=j<6)
        v=self.external(data,WIDTH,i,j)
        check(v!=INVALID)
        return v

    def run(self,data,history):
        check(type(data) is c.c_uint16*WIDTH and len(history)<=3)
        check(all(len(r)==21 and all(type(z) is int and 0<=z<=216*1024**2 for z in r) for r in history))
        state=HISTORY(len(history),*(z for row in history for z in row))
        seq=OUTPUT()
        check(self.fn(data,WIDTH,state,STATE,seq,SIZE,*self.callbacks)==1)
        return [[i//6,i%6,z] for i,z in enumerate(seq[:60])],seq[60:81],seq[81:84],seq[84:]
