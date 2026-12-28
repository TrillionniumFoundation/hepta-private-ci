"""Score prefixes with a shared local history. Stop reading eight heads after eight bytes."""
from math import fsum,log2
from byte_local import Local,WIDTHS
from massive_panel import require
from utf8_content import SETS
from utf8_guard import PRIOR,kernel_range
from utf8_split_history import bits
from utf8_suffix import CUTOFF,discount,events,lengths,route,sparse


class Track:
    def __init__(self,cell):
        self.cell=cell
        self.weights=PRIOR
        self.guard=[]
        self.suffix=[]

    def emit(self,slot,x,keys,local,near,latin):
        head=self.cell.head
        n,g=head.trained(slot,x)
        h=latin*head.latin(slot,x) if latin else near
        tmp=tuple(w*p for w,p in zip(self.weights,(local,n,g,near,h),strict=True))
        prob=fsum(tmp)
        self.weights=tuple(t/prob for t in tmp)
        self.guard.append(-log2(prob))
        self.suffix.append(-log2(discount(self.cell.params,keys,x,n)))

    def code(self):
        return bits([fsum(self.guard),fsum(self.suffix)])


def shared(mem,s,x):
    local=mem.predict(SETS[s],x)
    if s:
        return local,local,None
    g=mem.category(x)
    mass=(mem.types[g]+.25)/(mem.size+1)
    r=fsum(mem.leads[y]/len(kernel_range(y,g)) for y in kernel_range(x,g))
    q=(1/WIDTHS[g]+.5*(r+mem.leads[x]))/(mem.types[g]+1)
    return local/(23/24),mass*q,mass if g==0 else None


def evaluate(cells,text,prune=True):
    require(len(cells)==10,"peers")
    tracks=list(map(Track,cells))
    selected=active=tuple(range(10))
    mem=Local()
    a=[]
    b=[]
    before=None
    for slot,x,keys in events(text):
        s=slot[0]
        local,near,latin=shared(mem,s,x)
        a.append(-log2(local))
        b.append(-log2(near))
        for j in active:
            tracks[j].emit(slot,x,keys,local,near,latin)
        mem.learn(SETS[s],x)
        if len(a)==CUTOFF:
            prefix=[t.code() for t in tracks]
            selected=route(prefix)
            before=bits([fsum(a),fsum(b)])
            if prune:
                active=selected
    n=len(a)
    if n<CUTOFF:
        prefix=[t.code() for t in tracks]
        selected=route(prefix)
    full=[t.code() if j in active else None for j,t in enumerate(tracks)]
    if before is not None and prune:
        loss=sparse(full,prefix,selected,bits([fsum(a),fsum(b)])-before)
    else:
        loss=bits(full)
    visited=sum(len(t.guard) for t in tracks)
    require(visited==lengths(n)[0 if prune else 1],"visits")
    return loss,selected,visited
