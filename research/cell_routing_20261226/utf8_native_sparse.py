"""Causal packer for the variable-length HIA switch input. Public replay only."""
from collections import deque
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from struct import pack

from massive_panel import require
from utf8_native_switch import FLOOR,Switch,header,mask

PIN="9b515222cc107273cad27c4ac36cbeddf70247ac879532d94b12d7f6cba90698"


class Sparse(Switch):
    def __init__(self,image):
        path=Path(image).resolve()
        require(sha256(path.read_bytes()).hexdigest()==PIN,"sparse image")
        self.lib=ct.CDLL(str(path))
        self.fn=self.lib.f0
        self.fn.argtypes=[ct.c_void_p,ct.c_uint64]*3
        self.fn.restype=ct.c_uint64


def encode(n,mode,edges,table,events,request):
    """Request only active conditional probabilities at each observed event.

    Column 0 is shared F, columns 1..10 are H, 11..20 are rescue S.
    Current-byte votes cannot affect the request until the next row.
    """
    require(type(n) is int and 1<=n<=65536 and mode in (0,1),"shape")
    out=bytearray(header(n,mode,edges,table))
    stride,until,width,minimum=((4,16,16,2),(8,36,12,1))[mode]
    ballots=deque(maxlen=width)
    depth=seen=core=special=outside=0
    for idx,(reset,x) in enumerate(events):
        require(idx<n and reset in (0,1) and 0<=x<=255 and (reset or depth>0),"event")
        if reset:
            active=list(range(10))
            mass=[.1]*10
            ballots.clear()
            previous=256
            depth=0
        require(depth<1024,"length")
        counts=[ballots.count(j) for j in range(10)]
        gate=counts.index(max(counts)) if max(counts)>=minimum else 10
        route=mask(active)+1024*gate
        f=request(idx,0)
        h=[request(idx,j+1) for j in active]
        s=[] if gate==10 else [request(idx,11+gate)]
        require(all(FLOOR<=a<=1. for a in (f,*h,*s)),"probability")
        out.extend(pack("<QQdQ"+str(len(h)+len(s))+"d",reset,x,f,route,*h,*s))
        seen+=1
        core+=len(active)
        special+=len(s)
        outside+=int(gate!=10 and gate not in active)
        values=[f]*10
        for j,v in zip(active,h,strict=True):
            values[j]=v
        terms=[w*z for w,z in zip(mass,values,strict=True)]
        require(min(terms)>0.,"underflow")
        total=0.
        for val in terms:
            total+=val
        mass=[t/total for t in terms]
        depth+=1
        if 4<=depth<=32 and (depth-4)%stride==0:
            best=max(active,key=terms.__getitem__)
            active=[j for j in active if terms[j]>=terms[best]*(
                2.**-32 if depth<until and edges[best][j] else 2.**-8)]
        ballots.append(table.get(previous*256+x,10))
        previous=int(x)
    require(seen==n,"size")
    return bytes(out),dict(h=core,s=special,extra=outside,visits=core+outside)
