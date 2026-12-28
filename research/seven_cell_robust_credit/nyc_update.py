"""Causal update on the B training prefix. No access to C or to the external engine."""
import numpy as np

from lineage_rule import BASE,GRID,PAIRS,PARENT,S,blocks,cost,distance,fit,inputs,ratio
from lineage_source import check,digest

START=GRID.index(BASE)
P=GRID.index(PARENT)
INDEX={w:j for j,w in enumerate(GRID)}
ROTATE=[INDEX[w[1:]+w[:1]] for w in GRID]
N=len(GRID)
W=np.asarray(GRID,dtype=np.int64)
A=6*W
B=np.column_stack([W[:,i]*W[:,j] for i,j in PAIRS])
NORM=(W*W).sum(1)
PEN=(NORM[:,None]+NORM[None,:]-2*W@W.T)*(S*S)
R=PEN[START].copy()
check(N==462 and PEN.max()==72*S*S and PEN.min()==0)


def score(t,fn):
    a=A@np.asarray(t[:6],dtype=np.int64)
    b=B@np.asarray(t[6:],dtype=np.int64)
    check((b<=a).all() and a.max()<=36*504*S*S)
    if fn is cost:
        return a-b
    result=np.array([fn(u,v,0) for u,v in zip(a.tolist(),b.tolist(),strict=True)],dtype=np.int64)
    check(np.array_equal(result,a-b))
    return result


def ask(groups):
    trace=[]
    for i,group in enumerate(groups):
        for k in range(6):
            trace.append([i,k,sum((p[k]-S*y)**2 for p,y in group)])
    check(len(trace)==60 and len({(i,k) for i,k,_ in trace})==60)
    rows=[]
    for i,group in enumerate(groups):
        l=tuple(r[2] for r in trace[6*i:6*i+6])
        rows.append(l+distance([p for p,_ in group]))
    return rows,trace


def proposal(train):
    return (PEN+train).argmin(1)


def panel(groups,fn=cost):
    check(len(groups)==10)
    if not all(groups):
        return dict(empty=True,trace=[],train=np.zeros(N,dtype=np.int64),
                    inner=np.zeros(N,dtype=np.int64),used=np.full(N,P,dtype=np.int64),
                    pure=P,folds=[])
    rows,trace=ask(groups)
    def fold(a,b):
        t=[sum(x) for x in zip(*rows[a:b],strict=True)]
        return score(t,fn)
    early,mid,late,valid=fold(0,2),fold(2,4),fold(4,6),fold(6,10)
    u=early+mid
    train=u+late
    first=mid[proposal(early)]
    second=late[proposal(u)]
    j=proposal(train)
    used=np.where(valid[j]<valid[P],j,P)
    q=int(train.argmin())
    return dict(empty=False,trace=trace,train=train,inner=first+second,used=used,
                pure=q if valid[q]<valid[P] else P,folds=[digest(r.tolist()) for r in (first,second)])


class Learner:
    def __init__(self,retain=True,raw=False):
        self.retain=retain
        self.raw=raw
        self.active=np.ones(N,dtype=bool)
        self.paid=R.copy()
        self.v=self.prev=START
        self.online=self.stability=0
        self.replays=[]

    def seal(self):
        return digest([self.prev,self.v,self.active.tolist(),self.paid.tolist()])

    def step(self,case):
        g=len(self.replays)+1
        check(g<=4)
        now=self.v
        selected=int(case["used"][now])
        enter=self.seal()
        if self.retain:
            self.active&=case["used"]==selected
        check(self.active[now])
        charges=case["train" if self.raw else "inner"]
        self.paid+=charges
        valid=np.flatnonzero(self.active)
        nxt=int(valid[self.paid[valid].argmin()])
        self.online+=int(charges[now])
        self.stability+=int(charges[now]-charges[nxt])
        slack=self.paid[valid]+self.stability-self.online
        check(slack.min()>=0)
        if case["empty"]:
            check(nxt==now)
        # This ledger verifies retention and is not used to choose the next center.
        self.replays.append((case["used"],selected))
        survived=[int(old[nxt])==held for old,held in self.replays]
        if self.retain:
            check(all(survived))
        result=dict(previous=self.prev,center=now,next=nxt,selected=selected,
                    allowed=len(valid),mask=np.packbits(self.active,bitorder="little").tobytes().hex(),
                    old=survived,online=self.online,stability=self.stability,
                    low=int(slack.min()),enter=enter)
        self.prev,self.v=now,nxt
        result["exit"]=self.seal()
        return result


def learning():
    return dict(new=Learner(),free=Learner(retain=False),train=Learner(raw=True))


def apply(learners,case):
    info={k:t.step(case) for k,t in learners.items()}
    primary=info["new"]
    choices={k:t["selected"] for k,t in info.items()}
    choices.update(previous=int(case["used"][primary["previous"]]),
                   reset=int(case["used"][START]),pure=case["pure"],
                   shuffle=int(case["used"][ROTATE[primary["center"]]]))
    return info,choices


def session(ab,rate=ratio,fn=cost):
    model=fit(ab["A"])
    groups=blocks(inputs(model,ab["B"],rate))
    return model,groups,panel(groups,fn)
