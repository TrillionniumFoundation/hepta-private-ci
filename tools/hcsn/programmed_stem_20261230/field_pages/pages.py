"""Immutable verified base plus four sparse row overrides. No concatenation on bind."""
from pathlib import Path
from threading import RLock,Lock
from dataclasses import dataclass
from weakref import WeakKeyDictionary
from collections import defaultdict
import ctypes as C
import sys,hashlib
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'field_rows'),str(D.parent/'field_matrix')]
if hashlib.sha256((D.parent/'field_rows/rows.py').read_bytes()).hexdigest()!='1ac4afd5950972999d57f9118034548e7ebe65ef64952de13936684f16c5c5a0':
    raise ValueError('edit verifier mismatch')
from rows import Matrix,Shelf,Session,OUT,U64,EXTENT,_unpack
from matrix import Builder
from kernel import build

def entry(data,i):return U64.unpack_from(data,i*8)[0]
def body(data,r):return data[2*(r&0xfffff):2*((r>>20)&0xfffff)]
def overridden(data,key):
    i,j=1,entry(data,0)+1
    while i<j:
        m=(i+j)//2
        r=entry(data,m)
        if (r>>40)==key:return body(data,r)
        if (r>>40)<key:i=m+1
        else:j=m
    return None
def unfold(data):
    for i in range(1,entry(data,0)+1):
        r=entry(data,i)
        yield r>>40,body(data,r)
def emit(mapping):
    length=8*(len(mapping)+1)+sum(map(len,mapping.values()))+6
    if length>EXTENT:raise ValueError('shard full')
    out=bytearray(length)
    U64.pack_into(out,0,len(mapping))
    offset=(len(mapping)+1)*4
    for i,key in enumerate(sorted(mapping),1):
        raw=mapping[key]
        end=offset+len(raw)//2
        U64.pack_into(out,8*i,(key<<40)|(end<<20)|offset)
        out[offset*2:end*2]=raw
        offset=end
    return bytes(out)
EMPTY=emit({})

@dataclass(frozen=True,slots=True)
class _State:
    base:Matrix
    parts:tuple
    @property
    def n(self):return self.base.n
    @property
    def buffers(self):return self.base.buffers+self.parts
    def initial(self,u,p):
        d=entry(self.base.directory,u)
        for i in range(d&0xffffffff,d>>32):
            r=entry(self.base.rows,i)
            if r>>48==p:
                return self.base.targets[2*(r&0xffffff):2*((r>>24)&0xffffff)]
        return b''
    def values(self,u,p):
        v=overridden(self.parts[u&3],(u<<5)|p)
        return self.initial(u,p) if v is None else v
    def overlay(self,records):
        parts=list(self.parts)
        touched={}
        for u,p,raw in records:
            h,key=u&3,(u<<5)|p
            if h not in touched:touched[h]=dict(unfold(self.parts[h]))
            if raw==self.initial(u,p):touched[h].pop(key,None)
            else:touched[h][key]=raw
        for h,rows in touched.items():parts[h]=emit(rows) if rows else EMPTY
        info=dict(reissued_shards=len(touched),override_count=sum(entry(data,0) for data in parts),
                  emitted_bytes=sum(len(parts[h]) for h in touched if parts[h] is not EMPTY),
                  directory_bytes=sum(8*(entry(data,0)+1) for data in parts),
                  borrowed_patch_bytes=sum(map(len,parts)))
        return _State(self.base,tuple(parts)),info
    def flatten(self):
        # Explicit export for auditing. A valid seven-buffer state need not fit the three-buffer ABI.
        changes=defaultdict(dict)
        for part in self.parts:
            for key,raw in unfold(part):changes[key>>5][key&31]=_unpack(raw)
        b=Builder(self.n)
        for a in range(1,self.n+1):
            cols=self.base.columns(a)
            if a in changes:cols.update(changes[a])
            if cols:b.append(a,cols)
        return b.freeze()

class Kernel:
    def __init__(self,deps):
        self.fn,self.receipt=build(deps)
class _Snapshot(Session):
    def __init__(self,fn,state):
        self.matrix=state
        self.fn=fn
        self.work=(C.c_uint64*OUT)()
        self.arguments=tuple(k for b in state.buffers for k in (C.c_char_p(b),len(b)))+(self.work,C.sizeof(self.work))
        self.guard=Lock()
class Book(Shelf):
    def __init__(self,program,weights):
        if type(program)!=Kernel or type(weights)!=Matrix:raise ValueError('sealed program and immutable root required')
        captured=Matrix(*weights.buffers)
        self.admission=captured.audit()
        self._native=program.fn
        self._lock=RLock()
        self._live=WeakKeyDictionary()
        self._history=[]
        self._seq=-1
        self._publish(_State(captured,(EMPTY,)*4))
    def bind(self,token):
        with self._lock:state=self._get(token)
        return _Snapshot(self._native,state)
