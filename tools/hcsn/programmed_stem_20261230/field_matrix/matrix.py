"""Sparse immutable weight snapshots, host-side coordinate writes and a private HIA scratch area."""
from pathlib import Path
import sys,ctypes as C,struct,threading
from dataclasses import dataclass
from collections import defaultdict
from itertools import groupby
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from program import MAX,VALID,FIRST,SECOND,OUT,sha
from compiled import build
U64=struct.Struct('<Q')
U16=struct.Struct('<H')
TRIPLE=struct.Struct('<IBI')
REV=(1,2,3,7)

def vertex(a,n):
    if type(a)!=int or not 1<=a<=n:raise ValueError('vertex outside fixed vocabulary')
def encode(plan):
    if type(plan) not in (tuple,list) or len(plan)>3 or any(type(p)!=int or p not in VALID for p in plan):
        raise ValueError('relation program')
    return sum(p<<(5*j) for j,p in enumerate(plan))
def directional(edge,n):
    a,p,b=edge
    vertex(a,n)
    vertex(b,n)
    if type(p)!=int or not 1<=p<=9:raise ValueError('forward coordinate required')
    yield a,p,b
    if p in REV:yield b,p+10,a

class Builder:
    def __init__(self,n,source=None):
        vertex(n,MAX)
        self.n=n
        if source is None:
            self.directory=bytearray(8*(n+1))
            self.rows=bytearray(8)
            self.targets=bytearray(2)
        else:
            self.directory=bytearray(source.directory)
            self.rows=bytearray(source.rows)
            self.targets=bytearray(source.targets[:-6])
    def append(self,a,buckets):
        begin=len(self.rows)//8
        for p in sorted(buckets):
            values=sorted(buckets[p])
            if not values:continue
            b=len(self.targets)//2
            self.targets.extend(struct.pack('<%dH'%len(values),*values))
            self.rows.extend(U64.pack((p<<48)|((b+len(values))<<24)|b))
        end=len(self.rows)//8
        U64.pack_into(self.directory,8*a,(end<<32)|begin if end!=begin else 0)
    def freeze(self):
        self.targets.extend(bytes(6))
        return Matrix(bytes(self.directory),bytes(self.rows),bytes(self.targets))

@dataclass(frozen=True)
class Matrix:
    directory:bytes
    rows:bytes
    targets:bytes
    def __post_init__(self):
        if not all(type(x)==bytes and 8<=len(x)<=1<<20 for x in self.buffers):
            raise ValueError('weight extent, compact or shard')
        if len(self.directory)%8 or len(self.rows)%8 or len(self.targets)%2 or self.directory[:8]!=bytes(8) or self.rows[:8]!=bytes(8):
            raise ValueError('alignment or sentinel')
        if self.targets[:2]!=bytes(2) or self.targets[-6:]!=bytes(6):raise ValueError('target padding')
        vertex(self.n,MAX)
    @property
    def n(self):return len(self.directory)//8-1
    @property
    def buffers(self):return (self.directory,self.rows,self.targets)
    @property
    def payload(self):return sum(map(len,self.buffers))
    @property
    def fingerprint(self):return tuple(sha(b) for b in self.buffers)
    @classmethod
    def compile(cls,n,coords):
        writer=Builder(n)
        bucket=defaultdict(lambda:defaultdict(set))
        for item in coords:
            for a,p,b in directional(item,n):bucket[a][p].add(b)
        for a in sorted(bucket):writer.append(a,bucket[a])
        return writer.freeze()
    def columns(self,a):
        vertex(a,self.n)
        x=U64.unpack_from(self.directory,8*a)[0]
        begin,end=x&0xffffffff,x>>32
        if begin>end or end>len(self.rows)//8 or end-begin>13:raise ValueError('directory row')
        result={}
        prev=0
        for k in range(begin,end):
            t=U64.unpack_from(self.rows,8*k)[0]
            p,i,j=t>>48,t&0xffffff,(t>>24)&0xffffff
            if p not in VALID or p<=prev or i<1 or i>=j or j*2+6>len(self.targets):raise ValueError('relation row')
            values=struct.unpack_from('<%dH'%(j-i),self.targets,i*2)
            if not values[0] or values[-1]>self.n or any(a>=b for a,b in zip(values,values[1:])):
                raise ValueError('noncanonical adjacency')
            result[p]=values
            prev=p
        return result
    def audit(self):
        # Admission check only, never used by the native propagation kernel.
        base=[]
        pending=set()
        reverse=set()
        rows=arcs=0
        for a in range(1,self.n+1):
            for p,values in self.columns(a).items():
                rows+=1
                arcs+=len(values)
                for b in values:
                    if p<10:
                        base.append((a,p,b))
                        if p in REV:pending.add((b,p+10,a))
                    else:reverse.add((a,p,b))
        if reverse!=pending:raise ValueError('unequal forward and reverse coordinates')
        return dict(rows=rows,arcs=arcs,coords=len(base),reverse=len(reverse),
                    coordinates=sha(b''.join(TRIPLE.pack(*edge) for edge in base)),
                    bytes=list(map(len,self.buffers)),weights=self.fingerprint)
    def patch(self,deleted,added):
        # Boolean edits are idempotent. Reject the simultaneous opposite instruction.
        action={}
        for direction,edges in ((-1,deleted),(1,added)):
            for e in edges:
                for coord in directional(e,self.n):
                    if action.setdefault(coord,direction)!=direction:raise ValueError('conflicting patch')
        touched={}
        changed=set()
        for (a,p,b),op in action.items():
            if a not in touched:touched[a]={r:set(v) for r,v in self.columns(a).items()}
            row=touched[a].setdefault(p,set())
            if (b in row)==(op>0):continue
            changed.add((a,p))
            if op>0:row.add(b)
            else:row.remove(b)
        if not changed:return self,frozenset()
        writer=Builder(self.n,self)
        for a in sorted({a for a,p in changed}):writer.append(a,touched[a])
        return writer.freeze(),frozenset(changed)
    def compact(self):
        out=Builder(self.n)
        for a in range(1,self.n+1):
            row=self.columns(a)
            if row:out.append(a,row)
        return out.freeze()

@dataclass(frozen=True)
class Version:
    serial:int
    matrix:Matrix
class Stack:
    def __init__(self,weights):
        weights.audit()
        self.active=Version(0,weights)
        self.stack=[]
        self.guard=threading.RLock()
    def edit(self,expected,remove,add):
        with self.guard:
            if self.active is not expected:raise ValueError('stale snapshot')
            child,changed=expected.matrix.patch(remove,add)
            if changed:
                self.stack.append(expected.matrix)
                self.active=Version(expected.serial+1,child)
            return self.active,changed
    def undo(self,expected):
        with self.guard:
            if self.active is not expected or not self.stack:raise ValueError('not current or empty')
            self.active=Version(expected.serial+1,self.stack.pop())
            return self.active

class Session:
    """Private scratch memory, one sequential invocation at a time. Rebind after a committed edit."""
    out_words=OUT
    def __init__(self,fn,weights):
        self.matrix=weights
        self.admission=weights.audit()
        self.fn=fn
        self.work=(C.c_uint64*self.out_words)()
        self.arguments=tuple(h for b in weights.buffers for h in (C.c_char_p(b),len(b)))+(self.work,C.sizeof(self.work))
        self.guard=threading.Lock()
    def lookup(self,root,plan):
        code=encode(plan)
        if root is None and code==0:root=0
        if root!=0 or code:vertex(root,self.matrix.n)
        if type(root)!=int:raise ValueError('integer root')
        with self.guard:
            status=self.fn(*self.arguments,root,code)
            if status:raise ValueError('HIA status '+str(status))
            count,at=self.work[:2]
            if count==0:return ()
            if at not in (FIRST,SECOND) or count>self.matrix.n:raise ValueError('output extent')
            return tuple(sorted(self.work[at:at+count]))
    def trace(self):
        # Aggregate counts for the most recent call. Never issue this across threads.
        return tuple(self.work[2:5]),tuple(self.work[5:8]),tuple(self.work[8:11])
