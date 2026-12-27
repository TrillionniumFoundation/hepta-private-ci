"""Chronological essential tests. All references are finite public tasks."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'e6_schedule'
sys.path.insert(0,str(PREV))
from task import (F,Trace,NONE,FAIL,CTX,BASE,MODEL,baseline,retime,singleton,
                  deterministic,next_state,check,serial,tag,Counter,worlds,
                  np,digest,json,itertools)
from tape import exposures,enumerate_tapes,candidate
from dataclasses import dataclass

EPS=F(1,2**32)


@dataclass(frozen=True)
class Fork:
    date: int
    children: tuple


def alphabet(p):
    return (FAIL,0,1) if p['failure_probability'] else (0,1)


def functions(p,t):
    return tuple((e,int(r.q)) for r,e,n in exposures(p,t))


def support(rows):
    answer=set()
    for (x,a),(y,b) in itertools.combinations(rows,2):
        if a==b:
            continue
        disagreement=[k for k in x.keys()&y if x[k]!=y[k]]
        assert disagreement
        if len(disagreement)==1:
            answer.add(disagreement[0])
    return answer


def essential(rows,symbols):
    if all(q==rows[0][1] for e,q in rows):
        return rows[0][1]
    k=min(support(rows))
    assert all(k in e for e,q in rows)
    return Fork(k,tuple(essential([(d,q) for d,q in rows if d[k]==z],symbols)
                        for z in symbols))


def depth(node):
    if isinstance(node,int):
        return 0
    return 1+max(map(depth,node.children))


def route(p,s,k):
    """Return the cheapest leg to a prescribed delivery. No other requests."""
    t=s['tick']
    assert t<k<=6 and s['pending'] is None and s['budget']>0
    options=[]
    for source in range(t,k):
        if source+p['read_delay'][source]!=k:
            continue
        for repair in (range(t,source) if s['broken'] else (-1,)):
            actions=tuple(2 if j==source else 3 if j==repair else 1 for j in range(t,k))
            bill=s['charges']
            for i,a in enumerate(actions,t):
                if a==2:
                    bill+=p['read_price'][i]
                if a==3:
                    bill+=p['repair_price']
                bill+=p['duration'][i]*p['latency_price']
            options.append((bill,actions))
    assert options
    return min(options)


def implement(p,root):
    keys=alphabet(p)
    def visit(s,path,node):
        if isinstance(node,int):
            return [Trace(path,F(node),F(s['charges']))]
        fee,acts=route(p,s,node.date)
        for a in acts[:-1]:
            path+=((a,NONE),)
            s=next_state(p,s,a,NONE)
        a=acts[-1]
        answers=dict(zip(keys,node.children,strict=True))
        out=[]
        for z in (FAIL,0,1):
            child=next_state(p,s,a,z)
            assert child['charges']==fee
            out.extend(visit(child,path+((a,z),),answers.get(z,0)))
        return out
    tree=tuple(visit(CTX.initial(p),(),root))
    check(p,tree)
    return tree


def pairs(p,before,after):
    new=exposures(p,after)
    # A reduced ordered tree only consults dates queried by any compatible
    # controller implementing the same total function. Each old leaf has one mate.
    for a,e,n in exposures(p,before):
        b,f,m,=next(item for item in new if item[1].items()<=e.items())
        assert a.q==b.q and a.fee>=b.fee and a.n>=b.n and n>=m
        yield a,b,n-m


def optimize(p,t):
    rows=functions(p,t)
    size=len(support(rows))
    root=essential(rows,alphabet(p))
    tree=implement(p,root)
    stats=list(pairs(p,t,tree))
    values=[x.fee-y.fee+F(x.n-y.n,100) for x,y,n in stats]
    return size,depth(root),tree,stats,min(values),max(values)


def plan(p):
    if p['failure_probability']==1:
        raise ValueError('deterministic fault outside panel')
    raw,_,act=baseline(p)
    strong=retime(p,act)
    arms=dict(e6=singleton(raw),old=deterministic(strong))
    records=[]
    one=[]
    selected=[]
    for w,t in arms['old']:
        size,d,tree,stats,lo,hi=optimize(p,t)
        # The single-delivery comparator is impossible for size >= 2.
        single=candidate(p,t)[0] if size<=1 else t
        target=tree if size>=2 and hi>=EPS else single
        one.append((w,single))
        selected.append((w,target))
        records.append((size,d,tree,stats,lo,hi))
    arms.update(one=tuple(one),reduced=tuple(selected))
    return arms,records


def compile_public(p):
    from writer import emit
    arms,records=plan(p)
    for (w,t),(u,target) in zip(arms['one'],arms['reduced'],strict=True):
        assert w==u and enumerate_tapes(p,t,target)[0]>=0
    return emit(p,arms)[0]
