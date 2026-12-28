"""Mixture of causal content distributions. No language tag or future tokens."""
from math import fsum,log2

from byte_local import Local,WIDTHS
from massive_panel import require
from utf8_content import LETTERS,SETS,STOP,Prefix

ARMS=("local","native","global","range","hybrid")
PRIOR=(.25,.25,.125,.25,.125)
INTERVALS=tuple(range(a,a+n) for a,n in zip((0,194,224,240),WIDTHS,strict=True))


def kernel_range(y,g):
    interval=INTERVALS[g]
    return range(max(interval.start,y-1),min(interval.stop,y+2))


class Head:
    def __init__(self,model):
        self.model=model
        self.ascii={}

    def trained(self,slot,y):
        s,_=slot
        row=self.model.rows[s,-1]
        n,d=self.model.factors(slot,y)
        mass=row[-1]+len(LETTERS[s])
        if s==0:
            d-=self.model.factors(slot,STOP)[0]
            mass-=row[STOP]+1
        return n/d,(row[y]+1)/mass

    def latin(self,slot,y):
        if slot not in self.ascii:
            self.ascii[slot]=sum(self.model.factors(slot,x)[0] for x in INTERVALS[0])
        return self.model.factors(slot,y)[0]/self.ascii[slot]


class Reader:
    def __init__(self,head):
        self.head=head
        self.mem=Local()
        self.prefix=Prefix()
        self.weights=PRIOR

    def values(self,y):
        slot=self.prefix.slot()
        s,_=slot
        require(y!=STOP and y in SETS[s],"legal content")
        native,global_=self.head.trained(slot,y)
        local=self.mem.predict(SETS[s],y)
        if s:
            return local,native,global_,local,local
        local/=23./24
        g=self.mem.category(y)
        width=(self.mem.types[g]+.25)/(self.mem.size+1)
        smooth=fsum(self.mem.leads[j]/len(kernel_range(j,g)) for j in kernel_range(y,g))
        nearby=(1./WIDTHS[g]+.5*(smooth+self.mem.leads[y]))/(self.mem.types[g]+1)
        hybrid=self.head.latin(slot,y) if g==0 else nearby
        return local,native,global_,width*nearby,width*hybrid

    def step(self,y):
        values=self.values(y)
        numerators=tuple(w*p for w,p in zip(self.weights,values,strict=True))
        total=fsum(numerators)
        require(0.<total<=1.,"mass")
        self.weights=tuple(t/total for t in numerators)
        self.mem.learn(SETS[self.prefix.slot()[0]],y)
        self.prefix.append(y)
        return (*values,total)


def score(head,word):
    reader=Reader(head)
    logs=[[] for _ in range(len(ARMS)+1)]
    for y in word.encode("utf8"):
        for row,p in zip(logs,reader.step(y),strict=True):
            row.append(-log2(p))
    require(reader.prefix.slot()[0]==0,"complete string")
    loss=list(map(fsum,logs))
    costs=[x-log2(q) for x,q in zip(loss[:-1],PRIOR,strict=True)]
    low=min(costs)
    reference=low-log2(fsum(2**(low-x) for x in costs))
    require(abs(loss[-1]-reference)<1e-9,"telescoping")
    # Remove all three trained paths. Local and range had equal initial mass.
    r=min(loss[0],loss[3])
    fallback=1+r-log2(2**(r-loss[0])+2**(r-loss[3]))
    require(loss[-1]<=fallback+1+1.e-9 and loss[-1]<=loss[1]+2+1.e-9,"regret")
    result=dict(zip((*ARMS,"mix"),loss,strict=True))
    result["untrained"]=fallback
    return dict(n=len(word.encode()),loss=result,error=abs(loss[-1]-reference))


def summary(rows):
    n=sum(row["n"] for row in rows)
    result={}
    for kind in (*ARMS,"mix","untrained"):
        bits=fsum(row["loss"][kind] for row in rows)
        delta=[r["loss"][kind]-r["loss"]["mix"] for r in rows]
        result[kind]=dict(rate=bits/n,wins=sum(x>0 for x in delta),losses=sum(x<0 for x in delta))
    return result
