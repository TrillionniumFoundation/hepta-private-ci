"""Bitwise reference for the HIA switch over conditional event probabilities."""
from collections import deque
import ctypes as ct
from hashlib import sha256
from math import isfinite
from pathlib import Path
from struct import pack,iter_unpack
from time import perf_counter_ns

from massive_panel import require

PIN="8afe5c4124de34d0d24a7c20b5a5af97871a0f69520b7ccb452631491c7d949e"
STRIDE=64
PREFIX=65888
HEADER=384
RECORD="<QQ21d"
RESULT="<4d4Q"
FLOOR=2.**-48


class Switch:
    def __init__(self,image):
        path=Path(image).resolve()
        require(sha256(path.read_bytes()).hexdigest()==PIN,"native image")
        self.lib=ct.CDLL(str(path))
        self.fn=self.lib.f0
        self.fn.argtypes=[ct.c_void_p,ct.c_uint64]*3
        self.fn.restype=ct.c_uint64

    def invoke(self,data,n,short=0,work_short=0):
        require(0<=n<=65536 and short in (0,1) and work_short in (0,1)
                and len(data)<=PREFIX+65536*184+1,"invocation")
        dest=n*STRIDE-short
        space=n*STRIDE+HEADER-work_short
        require(dest>=0,"capacity")
        a=ct.create_string_buffer(data+b"\x5a"*16)
        b=ct.create_string_buffer(b"\x6d"*(dest+16))
        c=ct.create_string_buffer(space+16)
        ct.memset(c,0xad,space+16)
        t=perf_counter_ns()
        rc=self.fn(a,len(data),b,dest,c,space)
        elapsed=perf_counter_ns()-t
        size=dest if not rc else 0
        require(rc in (0,1,2,3) and a.raw==data+b"\x5a"*16+b"\x00" and
                b.raw[size:]==b"\x6d"*(dest+16-size)+b"\x00" and
                ct.string_at(ct.addressof(c)+space,16)==b"\xad"*16,"canaries")
        return rc,b.raw[:size],elapsed


def header(n,mode,edges,table):
    require(len(edges)==10 and all(len(row)==10 for row in edges),"graph")
    masks=[sum(1<<i for i,flag in enumerate(row) if flag) for row in edges]
    lookup=bytearray([10])*(257*256)
    for key,vote in table.items():
        require(0<=key<len(lookup) and 0<=vote<10,"lookup")
        lookup[key]=vote
    return pack("<12Q",n,mode,*masks)+lookup


def mask(indices):
    return sum(1<<i for i in indices)


def reference(rows,mode,edges,table):
    every,until,width,minimum=[(4,16,16,2),(8,36,12,1)][mode]
    out=bytearray()
    depth=0
    for reset,x,f,*other in rows:
        if reset:
            trail=deque(maxlen=width)
            prev=256
            active=list(range(10))
            mass=[.1]*10
            depth=0
            a,b,c,p=.5,.125,.375,0.
        require(reset in (0,1) and 0<=x<256 and (reset or depth>0) and depth<1024,"header")
        require(len(other)==20 and all(FLOOR<=v<=1. for v in [f,*other]),"probability")
        hist=[trail.count(i) for i in range(10)]
        chosen=hist.index(max(hist)) if max(hist)>=minimum else 10
        total=0.
        terms=[]
        for j,w in enumerate(mass):
            term=w*(other[j] if j in active else f)
            require(term>0.,"underflow")
            total+=term
            terms.append(term)
        mass=[v/total for v in terms]
        special=total if chosen==10 else other[10+chosen]
        prior=p*.875+.0625
        part=prior*special
        rescue=(1.-prior)*total+part
        p=part/rescue
        q1,q2,q3=a*total,b*f,c*rescue
        q=(q1+q2)+q3
        require(min(q1,q2,q3)>0. and isfinite(q),"underflow")
        a,b,c=q1/q,q2/q,q3/q
        visits=len(active)+int(chosen<10 and chosen not in active)
        old=mask(active)
        trail.append(table.get(prev*256+x))
        prev=x
        depth+=1
        if 4<=depth<=32 and (depth-4)%every==0:
            best=max(active,key=terms.__getitem__)
            def retained(i):
                d=32 if depth<until and edges[best][i] else 8
                return terms[i]>=terms[best]*2.**-d
            active=[j for j in active if retained(j)]
        out.extend(pack(RESULT,q,total,rescue,p,old,chosen,mask(active),visits))
    return bytes(out)


def compare(kernel,data,n,mode,edges,table):
    rc,got,elapsed=kernel.invoke(data,n)
    require(rc==0,"switch rc "+str(rc))
    ref=reference(iter_unpack(RECORD,data[PREFIX:]),mode,edges,table)
    if got!=ref:
        i=next(j for j,(x,y) in enumerate(zip(got,ref,strict=True)) if x!=y)
        raise ValueError(f"binary64 mismatch event {i//64} field {i%64//8}")
    return got,elapsed
