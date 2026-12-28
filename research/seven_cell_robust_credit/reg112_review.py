"""Check the frozen C outputs before scoring. Recompute every proposal from stored prequential rows."""
from pathlib import Path
from itertools import product
from functools import lru_cache
import json,sys
from reg112_base import inputs,read,check,digest,wire,ALL,ADAPT,OTHER,Q,GRID,U,S


def plan(previous,old,now):
    def direct(w,samples):
        return sum((a*w[0]+b*w[1]+c*w[2]+d*w[3]-n*(1<<22))**2 for (a,b,c,d),n in samples)
    def gap(w,t):
        return sum((a-b)**2 for a,b in zip(w,t,strict=True))
    m=max(len(old),1)
    n=len(now)
    a=b=None
    for w in GRID:
        raw=direct(w,now)
        first=(raw,gap(w,U),w)
        adjust=direct(w,old)
        # Divide by n*m*Q^2*65536 to recover mean losses plus the weight penalty.
        second=(65536*(m*raw+n*adjust)+n*m*gap(w,previous)*Q**2,gap(w,previous),w)
        a=first if a is None or first<a else a
        b=second if b is None or second<b else b
    return [list(previous),list(a[-1]),list(b[-1])]


def allocation(x):
    result=[]
    for i in range(0,len(x),4):
        rows=x[i:i+4]
        @lru_cache(None)
        def dp(k,available):
            if not available:
                return 0,()
            options=[]
            for j in available:
                v,rest=dp(k+1,tuple(a for a in available if a!=j))
                options.append((v-rows[k][j],(j,)+rest))
            return min(options)
        _,selection=dp(0,tuple(range(len(rows))))
        result.extend(selection)
    return result


def score(x,y):
    l=0
    for ps,ns in zip(x,y,strict=True):
        for p,n in zip(ps,ns,strict=True):
            l+=sum((p-Q*int(i<n))**2 for i in range(4))
    return [l,sum(ns[k] for ns,k in zip(y,allocation(x),strict=True))]


def valid(x,n):
    check(len(x)==n)
    check(all(len(row)==4 and all(type(q) is int and 0<=q<=Q for q in row) for row in x))


def review():
    _,labels=inputs()
    log=read("clock")
    repeated=read("repeat")
    tape=read("mix_inputs")
    check(len(tape)==6 and set(log)==set(repeated)==set(ALL))
    check(len(GRID)==969 and all(sum(w)==16 and min(w)>=0 for w in GRID))
    calls=0
    findings={}
    for what in ALL:
        doc=read(what)
        tr=doc["trace"]
        check(doc["method"]==what and len(tr)==6)
        for logset in (log,repeated):
            meta=logset[what]
            check(meta["sha"]==digest(doc) and meta["size"]==len(wire(doc)))
            check(meta["exit"]==0 and meta["stderr"]==0 and meta["within"] and meta["read"]==2016)
            check(meta["cpu_us"]<=30_000_000 and meta["rss_kib"]<=1572864)
            check(meta["native"]==doc["native_calls"])
        m=3 if what in ADAPT+OTHER else 1
        old=[]
        prev=list(U)
        decisions=[]
        for g,r in enumerate(tr):
            b=labels[90+6*g:96+6*g]
            a=labels[15*g+10:15*g+15]
            options=r["b"]
            check(len(options)==m)
            for x in options:
                valid(x,6)
            losses=[score(x,b) for x in options]
            check(losses==r["score"])
            ok=[k for k in range(m) if what not in ADAPT or what=="noVeto" or losses[k][1]>=losses[0][1]]
            j=min(ok,key=lambda k:losses[k][0])
            check(j==r["index"])
            decisions.append(j)
            sizes=[4,66,4 if g==5 else 0]
            for (p,allocation_given),n in zip(r["panels"],sizes,strict=True):
                valid(p,n)
                check(allocation(p)==allocation_given)
            if what not in ADAPT+("uniform",):
                continue
            tune,data=tape[g]
            check(len(tune)==5 and len(data)==6+sum(sizes))
            check(all(len(x)==4 and all(len(v)==4 and all(0<=q<=S for q in v) for v in x)
                      for x in tune+data))
            def expansion(x,answers):
                return [(v,n) for row,y in zip(x,answers,strict=True) for v,n in zip(row,y,strict=True)]
            if what in ("resetU","resetBoth"):
                prev=list(U)
            if what in ("resetM","resetBoth"):
                old=[]
            w=[list(U)] if what=="uniform" else plan(prev,old,expansion(tune,a))
            check(w==r["weights"])
            def prediction(xs,beta):
                return [[sum(i*p for i,p in zip(v,beta,strict=True)) for v in a] for a in xs]
            check(options==[prediction(data[:6],q) for q in w])
            check(sum([x for x,_ in r["panels"]],[])==prediction(data[6:],w[j]))
            calls+=4*(6*m+sum(sizes))
            old.extend(expansion(data[:6],b))
            prev=w[j]
        findings[what]=dict(decisions=decisions,outputs=digest(doc),proposals=m*6)
    check(calls==sum(log[k]["native"] for k in ALL)==12480)
    return dict(verified=calls,tasks=216,algorithms=findings,grid_searches=60,
                inputs=digest(tape),raw_probabilities_per_method=1696,primary_sealed=True)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(review()))
