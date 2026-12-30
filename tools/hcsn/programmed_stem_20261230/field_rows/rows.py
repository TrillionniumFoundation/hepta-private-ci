"""Verified immutable sparse row segments. Untrusted inputs may propose only row bodies."""
from pathlib import Path
from dataclasses import dataclass
from collections import defaultdict
from bisect import bisect_right
from weakref import WeakKeyDictionary
from threading import RLock,Lock
import ctypes as C
import struct,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'field_matrix'))
from matrix import Matrix,Session,U64,MAX,VALID,OUT,directional,vertex
PAGE=128
EXTENT=1<<20
BACK={1:11,2:12,3:13,7:17}

@dataclass(frozen=True,slots=True)
class _Column:
    # Every live row or endpoint vector fits within one immutable vertical segment.
    unit:int
    starts:tuple
    segments:tuple
    count:int
    @classmethod
    def initial(cls,unit,raw):return cls(unit,(0,),(raw,),len(raw)//unit)
    def append(self,raw):
        if not raw:return self
        if len(raw)%self.unit:raise ValueError('partial segment')
        return _Column(self.unit,self.starts+(self.count,),self.segments+(bytes(raw),),self.count+len(raw)//self.unit)
    def span(self,i,j):
        if i>=j:return b''
        block=bisect_right(self.starts,i)-1
        raw=self.segments[block]
        lo=(i-self.starts[block])*self.unit
        hi=lo+(j-i)*self.unit
        if lo<0 or hi>len(raw):raise ValueError('row straddles immutable segments')
        return raw[lo:hi]

@dataclass(frozen=True,slots=True)
class _Image:
    n:int
    pages:tuple
    rows:_Column
    edges:_Column
    @classmethod
    def admitted(cls,weights):
        if type(weights)!=Matrix or not all(type(b)==bytes for b in weights.buffers):
            raise ValueError('immutable matrix required')
        # Capture actual immutable buffers. Do not retain any caller-supplied Matrix object.
        m=Matrix(*weights.buffers)
        m.audit()
        pages=tuple(m.directory[i:i+8*PAGE] for i in range(0,len(m.directory),8*PAGE))
        return cls(m.n,pages,_Column.initial(8,m.rows),_Column.initial(2,m.targets[:-6]))
    def descriptors(self,a):
        vertex(a,self.n)
        x=U64.unpack_from(self.pages[a//PAGE],8*(a%PAGE))[0]
        raw=self.rows.span(x&0xffffffff,x>>32)
        return {d>>48:d for d, in struct.iter_unpack('<Q',raw)}
    def values(self,a,p):
        d=self.descriptors(a).get(p,0)
        return self.edges.span(d&0xffffff,(d>>24)&0xffffff)
    def flatten(self):
        # ABI v9 requires contiguous buffers. This is an explicit host copy, not a row audit.
        return Matrix(b''.join(self.pages),b''.join(self.rows.segments),b''.join(self.edges.segments+(bytes(6),)))
    def overlay(self,records):
        source=defaultdict(dict)
        for a,p,raw in records:source[a][p]=raw
        pages={}
        rows=bytearray()
        edges=bytearray()
        copied=0
        for a,updates in source.items():
            known=self.descriptors(a)
            copied+=len(set(known).difference(updates))
            start=self.rows.count+len(rows)//8
            for p,raw in updates.items():
                if not raw:
                    del known[p]
                    continue
                k=self.edges.count+len(edges)//2
                edges.extend(raw)
                end=k+len(raw)//2
                if end*2+6>EXTENT:raise ValueError('compact target segments first')
                known[p]=(p<<48)|(end<<24)|k
            for p in sorted(known):rows.extend(U64.pack(known[p]))
            stop=self.rows.count+len(rows)//8
            if stop*8>EXTENT:raise ValueError('compact relation segments first')
            j=a//PAGE
            if j not in pages:pages[j]=bytearray(self.pages[j])
            U64.pack_into(pages[j],8*(a%PAGE),((stop<<32)|start) if known else 0)
        allocated=sum(map(len,pages.values()))+len(rows)+len(edges)
        new=list(self.pages)
        for j,page in pages.items():new[j]=bytes(page)
        child=_Image(self.n,tuple(new),self.rows.append(rows),self.edges.append(edges))
        return child,dict(directory_pages=len(pages),source_descriptors=len(source),unchanged_rows_referenced=copied,
              new_payload=allocated,new_index_bytes=len(rows),new_target_bytes=len(edges))

def _ops(data):
    if type(data)!=tuple or len(data)>4096:raise ValueError('bounded immutable command list required')
    for e in data:
        if type(e)!=tuple or len(e)!=3 or not all(type(x)==int for x in e):raise ValueError('coordinate')
    return data
def _unpack(raw):return struct.unpack('<%dH'%(len(raw)//2),raw)
def _pack(xs):return struct.pack('<%dH'%len(xs),*xs)
def _author(image,remove,add):
    # Candidate construction uses the old directional encoder and set union.
    changes=defaultdict(dict)
    for sign,ops in ((False,remove),(True,add)):
        for triple in _ops(ops):
            for a,r,b in directional(triple,image.n):
                if changes[a,r].setdefault(b,sign)!=sign:raise ValueError('conflicting instructions')
    proposed=[]
    for (a,r),dest in sorted(changes.items()):
        old=image.values(a,r)
        s=set(_unpack(old))
        for b,value in dest.items():
            if value:s.add(b)
            else:s.discard(b)
        data=_pack(sorted(s))
        if data!=old:proposed.append((a,r,data))
    return tuple(proposed)

def _approved(image,remove,add,suggestion):
    # Independently expand all transpose obligations. Parse no external offset or directory.
    if type(suggestion)!=tuple or len(suggestion)>16384:raise ValueError('untrusted container')
    rows={}
    last=(0,0)
    for line in suggestion:
        if type(line)!=tuple or len(line)!=3:raise ValueError('malformed row')
        a,p,body=line
        if (type(a)!=int or type(p)!=int or type(body)!=bytes or p not in VALID or
            not 1<=a<=image.n or len(body)>2*image.n or len(body)%2 or (a,p)<=last):
            raise ValueError('row order, scope or payload')
        rows[a,p]=body
        last=a,p
    spec=defaultdict(lambda:[set(),set()])
    for side,source in enumerate((remove,add)):
        for a,p,b in _ops(source):
            if not (1<=a<=image.n and 1<=b<=image.n and 1<=p<=9):raise ValueError('coordinate domain')
            spec[a,p][side].add(b)
            if p in BACK:spec[b,BACK[p]][side].add(a)
    count=normalized=0
    changed=[]
    for (a,p),(drop,put) in spec.items():
        if drop.intersection(put):raise ValueError('contradictory update')
        old=image.values(a,p)
        # Compare bytes against the authorized row derived from the immutable predecessor.
        keep=[v for v in _unpack(old) if v not in drop and v not in put]
        target=_pack(sorted(keep+list(put)))
        count+=len(old)//2
        normalized+=len(target)//2
        if target==old:continue
        if rows.pop((a,p),None)!=target:raise ValueError('unverified row body or missing reverse')
        changed.append((a,p,target))
    if rows:raise ValueError('unexpected row')
    return tuple(sorted(changed)),dict(inspected_rows=len(spec),old_arcs=count,expected_arcs=normalized,changed_rows=len(changed))

class Ticket:
    __slots__=('__weakref__',)

class _Reader(Session):
    def __init__(self,fn,verified):
        self.matrix=verified.flatten()
        self.fn=fn
        self.work=(C.c_uint64*OUT)()
        self.arguments=tuple(h for b in self.matrix.buffers for h in (C.c_char_p(b),len(b)))+(self.work,C.sizeof(self.work))
        self.guard=Lock()

class Shelf:
    """In-process authority. Only issue new images from a full root admission or a verified sparse edit."""
    def __init__(self,fn,weights):
        self._native=fn
        self._lock=RLock()
        self._live=WeakKeyDictionary()
        self._history=[]
        self._seq=-1
        self._publish(_Image.admitted(weights))
    def _publish(self,image):
        t=Ticket()
        self._seq+=1
        self._live[t]=(self._seq,image)
        self._current=t
        return t
    def _get(self,t):
        if type(t)!=Ticket or t not in self._live:raise ValueError('unknown snapshot')
        return self._live[t][1]
    def current(self):
        with self._lock:return self._current
    def generation(self,token):
        with self._lock:
            self._get(token)
            return self._live[token][0]
    def propose(self,token,remove,add):
        with self._lock:image=self._get(token)
        return _author(image,remove,add)
    def commit(self,token,remove,add,records):
        with self._lock:
            if self._current is not token:raise ValueError('stale proposal')
            before=self._get(token)
            changed,info=_approved(before,remove,add,records)
            if not changed:return token,info
            after,extra=before.overlay(changed)
            self._history.append(before)
            return self._publish(after),dict(info,**extra)
    def undo(self,token):
        with self._lock:
            if token is not self._current or not self._history:raise ValueError('stale or empty undo')
            return self._publish(self._history.pop())
    def bind(self,token):
        with self._lock:image=self._get(token)
        return _Reader(self._native,image)
    def materialize(self,token):
        with self._lock:image=self._get(token)
        return image.flatten()
