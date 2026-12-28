"""Label-only stream benchmark. Predict all arms before consuming the next outcome."""
from collections import defaultdict,deque
from hashlib import sha256
from math import exp,fsum
from pathlib import Path
import sys

from lineage_source import check,wire,digest
from reg67_pool import Pool,U,load
from reg68_source import N,read

G=N//4
ORDERS=(0,1,2,3,4,8,16,24)
EXPERTS=("never","always","half","last","lag48","lag336",
         *(f"kt{k}" for k in ORDERS),"slot","slot_last")
EXTRAS=("mean","ew","follow","reset","inherit")
ALL=EXPERTS+EXTRAS


def rd(a,b):
    return (2*a+b)//(2*b)


def bern(v):
    ones,n=v
    return rd((2*ones+1)*U,2*(n+1))


class History:
    def __init__(self):
        self.states=defaultdict(lambda:[0,0])
        self.bits=deque(maxlen=336)
        self.masks=0
        self.t=0
        self.pending=None

    def propose(self):
        check(self.pending is None)
        x=self.masks
        t=self.t
        ids=[(k,x%(1<<k)) if k<=t else None for k in ORDERS]
        ids.extend([("hour",t%48),("joint",t%48,x%2) if t else None])
        def lag(n):
            return self.bits[-n]*U if t>=n else U//2
        v=[0,U,U//2,lag(1),lag(48),lag(336)]
        v.extend(bern(self.states.get(k,(0,0))) for k in ids)
        self.pending=ids
        return dict(zip(EXPERTS,v,strict=True))

    def observe(self,y):
        check(self.pending is not None and type(y) is int and y in (0,1))
        for key in self.pending:
            if key is not None:
                state=self.states[key]
                state[0]+=y
                state[1]+=1
        self.pending=None
        self.bits.append(y)
        self.masks=(2*self.masks+y)%(1<<max(ORDERS))
        self.t+=1


def exponential(pred,loss):
    low=min(loss)
    w=[exp((low-x)/(2*U**2)) for x in loss]
    return int(fsum(q*v for q,v in zip(pred,w,strict=True))/fsum(w)+0.5)


def run(bits,fns,trace_only=False):
    check(len(bits)==N and all(type(y) is int and y in (0,1) for y in bits))
    state=History()
    carry=Pool(fns,EXPERTS)
    cumulative=[0]*len(EXPERTS)
    blocks=[]
    traces=[]
    weights=[]
    for g in range(4):
        local=Pool(fns,EXPERTS)
        trace=sha256()
        losses=[0]*len(ALL)
        mismatches=0
        for t in range(g*G,(g+1)*G):
            record=state.propose()
            x=list(record.values())
            predictions=x+[rd(sum(x),len(x)),exponential(x,cumulative),x[cumulative.index(min(cumulative))],
                           local.propose(record),carry.propose(record)]
            check(len(predictions)==len(ALL) and all(0<=z<=U for z in predictions))
            trace.update(b"".join(z.to_bytes(3,"big") for z in predictions))
            mismatches+=int(predictions[-1]!=predictions[-2])
            y=bits[t]
            state.observe(y)
            carry.observe(y)
            local.observe(y)
            for j,q in enumerate(predictions):
                value=(q-U*y)**2
                losses[j]+=value
                if j<len(EXPERTS):
                    cumulative[j]+=value
        check(carry.loss[1:]==cumulative and local.loss[1:]==losses[:len(EXPERTS)])
        check(local.loss[0]==losses[-2])
        check(carry.loss[0]==losses[-1]+sum(b["sums"]["inherit"] for b in blocks))
        blocks.append(dict(sums=dict(zip(ALL,losses,strict=True)),changes=mismatches,
                           n=G,up=sum(bits[g*G:(g+1)*G])))
        traces.append(trace.hexdigest())
        weights.append(carry.weights)
    check(blocks[0]["changes"]==0)
    if trace_only:
        return dict(traces=traces,n=N)
    return dict(grids=U,blocks=blocks,traces=traces,weights=weights,experts=EXPERTS,
                all={k:sum(b["sums"][k] for b in blocks) for k in ALL})


def verify(fns):
    # The synthetic check exercises an unbroken history, covariate omission and four resets.
    bits=tuple(int(i%17<=2 or (i//48)%3==1) for i in range(N))
    result=run(bits,fns)
    a=History()
    states=[]
    for i,y in enumerate(bits[:528]):
        pred=a.propose()
        for k in ORDERS:
            target=bits[i-k:i]
            prior=[bits[t] for t in range(k,i) if bits[t-k:t]==target]
            check(pred[f"kt{k}"]==bern((sum(prior),len(prior))))
        a.observe(y)
        states.append(pred)
    return dict(history=digest(states),sim=digest(result),names=ALL)


if __name__=="__main__":
    fns=load(Path(sys.argv[-1]))
    mode=sys.argv[1]
    if mode=="verify":
        answer=verify(fns)
    else:
        check(mode in ("lock","score"))
        bits,src=read(Path(sys.argv[2]))
        answer=dict(source=src,result=run(bits,fns,mode=="lock"))
    sys.stdout.buffer.write(wire(answer))
