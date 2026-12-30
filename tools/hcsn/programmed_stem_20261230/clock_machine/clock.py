"""Finite-clock executable weights and versioned per-column ternary histories."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import base64,zlib
import numpy as np

HERE=Path(__file__).resolve().parent
H=10
def start(age):return (3**age-1)//2
TOTAL=start(H+1)

def require(ok):
    if not ok:raise ValueError('invalid finite clock input')

def pack(levels):
    require(len(levels)==H+1)
    for k,g in enumerate(levels):
        require(g.shape==(3**k,) and g.dtype.kind=='u' and g.max()<=65536)
    allg=np.concatenate(levels)
    return allg.astype('<u2').tobytes()+np.packbits((allg>>16).astype('u1'),bitorder='little').tobytes()

def encode(data):
    return base64.b64encode(zlib.compress(data,9))+b'\n'

def decode(b,digest,split=False):
    require(type(b) is bytes and b.endswith(b'\n') and len(b)<=300000)
    z=zlib.decompressobj()
    raw=z.decompress(base64.b64decode(b[:-1],validate=True),2*TOTAL+(TOTAL+7)//8+1)
    require(z.eof and not z.unused_data and not z.unconsumed_tail)
    require(sha256(raw).hexdigest()==digest)
    return SplitBank(raw) if split else Bank(raw)

@dataclass(frozen=True)
class Bank:
    raw:bytes
    def __post_init__(self):
        require(type(self.raw) is bytes and len(self.raw)==2*TOTAL+(TOTAL+7)//8)
        low=np.frombuffer(self.raw,'<u2',TOTAL)
        hi=np.frombuffer(self.raw,'u1',offset=2*TOTAL)
        require(not low[0] and not (hi[0]&1))
        bits=np.unpackbits(hi,bitorder='little')
        require(not bits[TOTAL:].any() and not low[bits[:TOTAL].astype(bool)].any())
        object.__setattr__(self,'low',low)
        object.__setattr__(self,'hi',hi)
    def open(self,n):
        require(type(n) is int and n>0)
        return Track(self,0,bytes(n*2))
    def lookup(self,age,ids):
        a=ids.astype('<u4')+start(age)
        hi=((self.hi[a>>3]>>(a&7))&1).astype('<u4')
        return self.low[a].astype('<u4')+(hi<<16)
    def levels(self):
        v=self.low.astype('<u4')+(np.unpackbits(self.hi,bitorder='little')[:TOTAL].astype('<u4')<<16)
        return [v[start(k):start(k+1)] for k in range(H+1)]

def load_dense():
    raw=pack(load().levels())
    require(sha256(raw).hexdigest()==(HERE/'TABLE.sha256').read_text('ascii').strip())
    return Bank(raw)

@dataclass(frozen=True)
class Track:
    """History plus age. rollback and historical edits require no per-step journal."""
    bank:object
    age:int
    raw:bytes
    def __post_init__(self):
        require(type(self.bank) in (Bank,SplitBank) and type(self.age) is int and 0<=self.age<=H)
        require(type(self.raw) is bytes and len(self.raw)>0 and len(self.raw)%2==0)
        require(self.ids().max()<3**self.age)
    def ids(self):
        return np.frombuffer(self.raw,'<u2')
    def gain(self):
        return self.bank.lookup(self.age,self.ids())
    def step(self,counts):
        require(self.age<H)
        x=np.array(counts,copy=True)
        require(x.shape==self.ids().shape and x.dtype.kind in 'ui' and x.min()>=0 and x.max()<=2)
        # Largest legal index is 59048 at age 10. No uint16 overflow.
        return Track(self.bank,self.age+1,(3*self.ids()+x.astype('<u2')).tobytes())
    def undo(self,steps=1):
        require(type(steps) is int and 0<=steps<=self.age)
        return Track(self.bank,self.age-steps,(self.ids()//(3**steps)).astype('<u2').tobytes())
    def change(self,column,at,value):
        """Rebind one observation, retaining every other input, including the later ones."""
        require(type(column) is int and 0<=column<len(self.raw)//2)
        require(type(at) is int and 1<=at<=self.age and type(value) is int and 0<=value<=2)
        ids=self.ids().copy()
        base=3**(self.age-at)
        old=int(ids[column])
        ids[column]=old+(value-(old//base)%3)*base
        return Track(self.bank,self.age,ids.tobytes())
    def history(self):
        return tuple((self.ids()//(3**(self.age-k)))%3 for k in range(1,self.age+1))

def minimize(levels):
    """Return the canonical labelled finite tree in age-specific layers."""
    child=None
    out=[]
    for g in reversed(levels):
        signature=g[:,None] if child is None else np.column_stack((g,child.reshape(-1,3)))
        records,inv=np.unique(signature,return_inverse=True,axis=0)
        child=inv.reshape(-1).astype('<u4')
        require(np.array_equal(records[child],signature))
        out.append((records,child))
    return out[::-1]

def compact(levels):
    """Shared table of actual minimal offsets, state readout weights and successors."""
    require(len(levels)==H+1)
    layers=minimize(levels)
    require(all(len(r)<=65536 for r,_ in layers))
    offsets=np.cumsum([0]+[len(r) for r,_ in layers[:-1]],dtype='<u4')
    gain=np.concatenate([r[:,0] for r,_ in layers]).astype('<u4')
    move=np.concatenate([r[:,1:] for r,_ in layers[:-1]]).astype('<u2')
    for i,(r,inv) in enumerate(layers):
        require(np.array_equal(gain[offsets[i]+inv],levels[i]))
        if i<H:require(np.array_equal(move[offsets[i]+inv].reshape(-1),layers[i+1][1]))
    return offsets,gain,move

def handover(track,backend='hia'):
    """Recover a full Q24 state, for continuations beyond the compiled horizon."""
    require(type(track) is Track and backend in ('hia','q24'))
    import sys
    sys.path.insert(0,str(HERE.parent))
    from hia_theta import ThetaMemory
    m=ThetaMemory(backend=backend)
    for u in track.history():
        y=m.step(u*.5,dt=.27)
    if track.age:require(np.array_equal(np.rint(np.minimum(y*2,1.)*65536),track.gain()))
    return m

HALF=5
WIDTH=start(HALF+1)
B=3**HALF
@dataclass(frozen=True)
class SplitBank:
    """Executable half-prefix and suffix weights plus exact one-bit residuals."""
    raw:bytes
    def __post_init__(self):
        require(type(self.raw) is bytes and len(self.raw)==8*WIDTH+(TOTAL+7)//8)
        for prop,offset in [('prefix',0),('suffix',WIDTH*4)]:
            v=np.frombuffer(self.raw,'<u4',count=WIDTH,offset=offset)
            require(v.max()<=1<<22 and not v[0])
            object.__setattr__(self,prop,v)
        mask=np.frombuffer(self.raw,'u1',offset=8*WIDTH)
        require(not (mask[0]&1) and not np.unpackbits(mask,bitorder='little')[TOTAL:].any())
        object.__setattr__(self,'mask',mask)
    def open(self,n):
        require(type(n) is int and n>0)
        return Track(self,0,bytes(2*n))
    def lookup(self,age,ids):
        v=ids.astype('<u4')
        a=start(age)+v
        p=self.prefix[start(max(0,age-HALF))+v//B]
        s=self.suffix[start(min(age,HALF))+v%B]
        corr=(self.mask[a>>3]>>(a&7))&1
        return np.minimum(65536,((p+s+7)>>4)+corr)
    def levels(self):
        return [self.lookup(i,np.arange(3**i,dtype='<u4')) for i in range(H+1)]

def load():
    return decode((HERE/'SPLIT.z.base64').read_bytes(),(HERE/'SPLIT.sha256').read_text('ascii').strip(),True)
