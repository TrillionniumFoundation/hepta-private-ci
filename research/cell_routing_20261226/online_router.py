"""Causal prediction with context-binned exponential weights and two smoothed counts."""
from collections import Counter,defaultdict
from math import exp,fsum,log

from block_calibration import half
from block_sources import examples,letters
from massive_panel import digest,require

V=28
LABELS=range(V)
EXPERTS=("fixed","live","split","joint")
ROUTES={"counts":("fixed","live"),"plus_split":("fixed","live","split"),
        "plus_joint":("fixed","live","joint")}
ALL=(*EXPERTS,*ROUTES)


class Smooth:
    def __init__(self,train):
        self.table=defaultdict(Counter)
        for a,b,y in train:
            self.add((a,b),y)

    def add(self,p,y):
        for key in ((),p[1:],p):
            self.table[key][y]+=1

    def support(self,p):
        z=self.table.get(p)
        return z.total() if z else 0

    def predict(self,p):
        q=[1./V]*V
        for key in ((),p[1:],p):
            z=self.table.get(key)
            if z:
                n=z.total()+8
                q=[(z[j]+8*q[j])/n for j in LABELS]
        return q


def bucket(n):
    return 0 if n==0 else (1 if n<8 else 2)


def choose(q):
    return max(LABELS,key=q.__getitem__)


def weights(totals,arms):
    zero=min(totals[k] for k in arms)
    v=[exp(-.5*(totals[k]-zero)) for k in arms]
    norm=fsum(v)
    return [p/norm for p in v]


def blend(v,probs):
    return [fsum(w*q[j] for w,q in zip(v,probs,strict=True)) for j in LABELS]


class Stream:
    def __init__(self,train,experts):
        self.fixed=Smooth(train)
        self.live=Smooth(train)
        self.grids=experts
        self.totals=[{k:0. for k in ALL} for i in range(3)]
        self.hits=Counter()
        self.symbols=Counter()
        self.exact=Counter()
        self.events=0
        self.starts=0
        self.trace=[]

    def predict(self,p):
        group=bucket(self.fixed.support(p))
        q=dict(fixed=self.fixed.predict(p),live=self.live.predict(p),
               split=self.grids["split"][p],joint=self.grids["joint"][p])
        for key,arms in ROUTES.items():
            v=weights(self.totals[group],arms)
            q[key]=blend(v,[q[k] for k in arms])
        return group,q

    def generate(self,p):
        out={}
        for key in ALL:
            a,b=p
            seq=[]
            for t in range(5):
                _,q=self.predict((a,b))
                a,b=b,choose(q[key])
                seq.append(b)
            out[key]=tuple(seq)
        return out

    def reveal(self,p,y):
        group,q=self.predict(p)
        require(all(len(v)==V and min(v)>=0 and abs(fsum(v)-1)<1.e-10
                    for v in q.values()),"distribution")
        totals=self.totals[group]
        loss={k:half(z,y) for k,z in q.items()}
        pred={k:choose(z) for k,z in q.items()}
        for name,arms in ROUTES.items():
            v=weights(totals,arms)
            rhs=fsum(a*exp(-.5*loss[k]) for a,k in zip(v,arms,strict=True))
            require(exp(-.5*loss[name])+1.e-12>=rhs,"mix inequality")
        for k in ALL:
            totals[k]+=loss[k]
            self.hits[k]+=int(pred[k]==y)
        self.events+=1
        self.live.add(p,y)
        return [group,[pred[k] for k in ALL]]

    def request(self,text):
        rows=[]
        rollout=None
        for t,(a,b,y) in enumerate(examples(text)):
            if t==2 and len(text)>=7:
                rollout=self.generate((a,b))
                actual=letters(text[2:7])
                for key,seq in rollout.items():
                    self.symbols[key]+=sum(i==j for i,j in zip(seq,actual,strict=True))
                    self.exact[key]+=int(seq==actual)
                self.starts+=1
            rows.append(self.reveal((a,b),y))
        self.trace.append(digest([rows,rollout]))

    def score(self):
        result={k:dict(loss=fsum(t[k] for t in self.totals),hits=self.hits[k],
                       symbols=self.symbols[k],exact=self.exact[k]) for k in ALL}
        limits={}
        for name,arms in ROUTES.items():
            oracle=fsum(min(t[k] for k in arms) for t in self.totals)
            regret=result[name]["loss"]-oracle
            cap=6*log(len(arms))
            require(regret<=cap+1.e-7,"regret")
            limits[name]=dict(oracle=oracle,regret=regret,bound=cap,
                              weights=[weights(t,arms) for t in self.totals])
        a=result["plus_split"]
        ok=all(a["loss"]<result[b]["loss"] and a["hits"]>result[b]["hits"] and
               a["symbols"]>=result[b]["symbols"] and a["exact"]>=result[b]["exact"]
               for b in ("plus_joint","counts"))
        return dict(events=self.events,starts=self.starts,digest=digest(self.trace),totals=self.totals,
                    result=result,limits=limits,passed=ok and self.events>0 and self.starts>0)
