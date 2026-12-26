"""Two-date decisions. No access to a price table, tool or verifier in this module."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256

CUTS=tuple(range(100,651,50))
MODES=("stop","always","sample","bucket","cut","cold","serve","hide","audit")
ACTIVE=frozenset(("cold","serve","hide","audit"))
EXPOSE=frozenset(("sample","serve"))
CABINS=("basic_economy","economy","business")


def check(test,reason):
    if not test:
        raise ValueError(reason)


def rank(q,seed=None):
    prefix="paid-order-v1/" if seed is None else "paid-draw-v1/"+str(seed)+"/"
    return sha256((prefix+"/".join(map(str,q))).encode()).digest()


def address(cabin,price):
    check(cabin in CABINS and type(price) is int and price>0,"visible quote")
    return 13*int(cabin=="business")+bisect_right(CUTS,price)


def better(first,second):
    check(first is not None,"elective")
    return second is not None and second<first


def fit(examples):
    scores=[0]*26
    by_cabin={c:Counter() for c in CABINS}
    for cabin,price,improved in examples:
        r=5*int(improved)-1
        scores[address(cabin,price)]+=r
        by_cabin[cabin][price]+=r
    thresholds={}
    for c,t in by_cabin.items():
        # Descending, strict updates. A tie retains fewer calls, including none.
        total=best=0
        limit=None
        for price in sorted(t,reverse=True):
            total+=t[price]
            if total>best:
                best,limit=total,price
        thresholds[c]=limit
    return dict(scores=scores,thresholds=thresholds)


class Policy:
    def __init__(self,name,parameters,seed):
        check(name in MODES and type(seed) is int and 0<=seed<8,"method")
        self.name=name
        self.seed=seed
        self.parameters=parameters if name in ("cut","bucket") else None
        self.pending=None
        self.n=[0]*26
        self.h=[0]*26
        self.clock=0
        self.closed=False

    def decide(self,q,first):
        check(not self.closed and self.pending is None,"decision phase")
        c=q[3]
        i=address(c,first)
        if self.name=="cut":
            threshold=self.parameters["thresholds"][c]
            chosen=threshold is not None and first>=threshold
        elif self.name=="bucket":
            chosen=self.parameters["scores"][i]>0
        elif self.name in ACTIVE:
            chosen=5*self.h[i]>self.n[i]
        else:
            chosen=self.name=="always"
        explore=not chosen and (self.name=="audit" or (
            self.name in ("sample","serve","hide") and rank(q,self.seed)[0]<32))
        self.pending=(i,chosen or explore)
        return chosen,explore,chosen or (explore and self.name in EXPOSE)

    def settle(self,improved):
        check(self.pending is not None,"feedback phase")
        i,observed=self.pending
        check(type(improved) is bool if observed else improved is None,"feedback visibility")
        self.pending=None
        self.clock+=1
        if observed and self.name in ACTIVE:
            self.n[i]+=1
            self.h[i]+=int(improved)
        return i

    def close(self):
        check(not self.closed and self.pending is None,"unsettled")
        self.n[:]=[0]*26
        self.h[:]=[0]*26
        self.closed=True
