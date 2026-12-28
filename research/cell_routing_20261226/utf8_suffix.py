"""Legal suffix contexts with absolute discounting and causal two-cell routing."""
from collections import Counter,defaultdict
from math import fsum,log2

from massive_panel import digest,require
from utf8_content import Prefix,STOP
from utf8_guard import Head,Reader
from utf8_split_history import bits

CUTOFF=8
DEPTH=5
JOINED=tuple(range(4))+tuple(range(10,16))


def context(state,history):
    return [(state,*history[-j:]) for j in range(1,min(len(history),DEPTH)+1)]


def events(w):
    prefix=Prefix()
    h=[STOP]
    for x in w.encode():
        slot=prefix.slot()
        yield slot,x,context(slot[0],h)
        h.append(x)
        prefix.append(x)
    require(prefix.slot()[0]==0,"complete text")


def table(phrases):
    result=defaultdict(Counter)
    for word in phrases:
        for _,x,keys in events(word):
            for key in keys:
                result[key][x]+=1
    return {k:(v.total(),len(v),v) for k,v in result.items()}


def fingerprint(model):
    return dict(contexts=len(model),edges=sum(d for n,d,v in model.values()),
        counts=sum(n for n,d,v in model.values()),
        hash=digest([(k,n,d,sorted(v.items())) for k,(n,d,v) in sorted(model.items())]))


def discount(model,keys,y,p):
    for key in keys:
        row=model.get(key)
        if row is None:
            break
        n,d,count=row
        v=count[y]
        p=((v-.75 if v else 0.)+.75*d*p)/n
    return p


class Cell:
    def __init__(self,native,params):
        self.head=Head(native)
        self.params=params

    def read(self,data):
        r=Reader(self.head)
        local=[]
        near=[]
        guard=[]
        suffix=[]
        first=None
        for _,x,keys in data:
            p=r.step(x)
            local.append(-log2(p[0]))
            near.append(-log2(p[3]))
            guard.append(-log2(p[-1]))
            suffix.append(-log2(discount(self.params,keys,x,p[1])))
            if len(guard)==CUTOFF:
                first=(bits([fsum(local),fsum(near)]),bits([fsum(guard),fsum(suffix)]))
        if first is None:
            first=(bits([fsum(local),fsum(near)]),bits([fsum(guard),fsum(suffix)]))
        return bits([fsum(local),fsum(near)]),fsum(guard),bits([fsum(guard),fsum(suffix)]),*first


def route(first):
    require(len(first)==10,"fan in")
    return tuple(sorted(range(10),key=lambda j:(first[j],j))[:2])


def sparse(costs,first,kept,backoff):
    require(len(set(kept))==2 and all(0<=j<10 for j in kept) and len(costs)==len(first)==10,
            "two selected")
    return bits([v if j in kept else first[j]+backoff for j,v in enumerate(costs)])


def lengths(n):
    return 10*min(n,CUTOFF)+2*max(0,n-CUTOFF),10*n


def calculate(cells,text,lang):
    data=list(events(text))
    n=len(data)
    require(n>0 and len(cells)==28,"arms")
    fallback,g,h,f0,h0=zip(*(net.read(data) for net in cells),strict=True)
    require(len(set(fallback))==len(set(f0))==1,"local only")
    cut=fallback[0]-f0[0]
    costs=dict(f=fallback[0])
    pref=[h0[j] for j in JOINED]
    chosen=route(pref)
    for name,values in (("g",g),("h",h)):
        costs[name+"4"]=bits(values[:4])
        costs[name+"same"]=bits(values[:10])
        costs[name+"new"]=bits([values[i] for i in JOINED])
        costs[name+"fullsame"]=bits([*values[:4],*values[16:22]])
        costs[name+"fullnew"]=bits([*values[:4],*values[22:28]])
    costs["omit"]=bits([h[i] for j,i in enumerate(JOINED) if j!=lang or j<4])
    costs["sparse"]=sparse([h[j] for j in JOINED],pref,chosen,cut)
    require(max(costs.values())<=fallback[0]+2+1e-8,"fallback")
    require(n>CUTOFF or costs["sparse"]==costs["hnew"],"short")
    return (n,costs,chosen)


