"""Independent integer replay. Bellman-Ford certificates and uncompressed candidate lists."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import run as build

r,c,m,check=build.r,build.c,build.m,build.check
CAP=8*(1<<24)
OFF=np.arange(7)
DIVISORS=tuple(range(1,17))+tuple(1<<k for k in range(5,13))
MISSING=1<<53


def rounded(a,n):
    # Abs-value rounding followed by tie repair, checked once per distinct input.
    values,ids=np.unique(a,return_inverse=True)
    table=np.array([round(Fraction(int(v),n)) for v in values],dtype=np.int64)
    return table[ids.reshape(a.shape)]


def blocks(keys):
    arrays=[np.array([x for (_,x),_ in keys if len(x)==s],dtype=np.int64) for s in (1,3,7)]
    check(sum(len(a) for a in arrays)==len(keys))
    check(all(0<=a.min()<=a.max()<=4 and a.shape[-1]==85 for a in arrays))
    return arrays


def rate(inputs,weights,alpha=None):
    check(340*int(abs(weights).max())<1<<54)
    if alpha is not None:
        check(int(abs(alpha).max())<1<<48)
    scored=[]
    for x in inputs:
        y=np.einsum("sa,ija->sij",weights,x)
        if alpha is not None:
            y-=alpha[:,None,None]*np.arange(y.shape[-1])
        scored.append(y)
    return scored


def count(scores,repeat):
    return int(np.dot(scores,repeat))


def changes(a,b,repeat):
    table=np.zeros((6,len(repeat)),np.int64)
    for u,v in zip(a,b,strict=True):
        table[5]+=(u.argmax(axis=2)!=v.argmax(axis=2)).sum(axis=1)
        for i in range(u.shape[2]):
            for j in range(i):
                f=u[:,:,j]-u[:,:,i]
                g=v[:,:,j]-v[:,:,i]
                table[0]+=(f!=0).sum(axis=1)
                table[1]+=(((f<0)&(g>0))|((f>0)&(g<0))).sum(axis=1)
                table[2]+=((f!=0)&(g==0)).sum(axis=1)
                table[3]+=(f==0).sum(axis=1)
                table[4]+=((f==0)&(g!=0)).sum(axis=1)
    strict=(table[1]+table[2])==0
    winners=table[5]==0
    return [count(v,repeat) for v in (*table,strict,winners)],strict


def matches(outputs,expected):
    return np.logical_and.reduce([(v.argmax(axis=2)==y.argmax(axis=2)).all(axis=1)
                                   for v,y in zip(outputs,expected,strict=True)])


def directed(inputs,guide):
    source=[]
    dest=[]
    intercept=[]
    diff=[]
    for u,y in zip(inputs,guide,strict=True):
        for k,i in enumerate(y[0].argmax(axis=1)):
            for j in range(y.shape[2]):
                if j==i:
                    continue
                source.append(i)
                dest.append(j)
                intercept.append(u[:,k,i]-u[:,k,j]-int(j<i))
                diff.append(y[0,k,i]-y[0,k,j])
    a,b,h,g=map(np.asarray,(source,dest,intercept,diff))
    check((g>=0).all() and (7*g+b-a>0).all())
    return a,b,h,g


def maximum(base,d):
    caps=[]
    for w in base.tolist():
        caps.append(min((CAP-int(p) if a>0 else CAP+int(p))//abs(int(a))
                        for p,a in zip(w,d,strict=True) if a))
    return np.array(caps,np.int64)


def levels(system,w,d):
    a,b,h,g=system
    def minstep(slope):
        good=slope>0
        ok=(h[~good]>=0).all(axis=0)
        t=np.maximum(0,-np.min(h[good]//slope[good,None],axis=0,initial=0))
        gap=h+t*slope[:,None]
        check((gap[:,ok]>=0).all())
        check(((gap[:,ok]-slope[:,None]<0).any(axis=0)|(t[ok]==0)).all())
        return t,ok
    t,ok=minstep(7*g+b-a)
    check(ok.all())
    s,clear=minstep(g)
    return t,t<=maximum(w,7*d),np.where(clear&(s<=maximum(w,d)),s,-1)


def edge_table(system,step,width):
    a,b,h,g=system
    edges=np.full((len(step),7,7),MISSING,np.int64)
    edges[:,OFF[:-1],OFF[1:]]=0
    edges[:,6,0]=width
    for u,v,base,slope in zip(a,b,h,g,strict=True):
        edges[:,u,v]=np.minimum(edges[:,u,v],base+step*slope)
    return edges


def bellman(edges):
    # All nodes start at zero. Any improvement in the seventh relaxation implies a
    # negative cycle. Extract an explicit witness by following Bellman predecessors.
    n=len(edges)
    indices=np.arange(n)
    check(((edges==MISSING)|(abs(edges)<1<<47)).all())
    distance=np.zeros((n,7),np.int64)
    links=[]
    for _ in range(7):
        paths=distance[:,:,None]+edges
        best=paths.min(axis=1)
        improve=best<distance
        links.append(np.where(improve,paths.argmin(axis=1),OFF))
        distance=np.minimum(distance,best)
    failed=improve.any(axis=1)
    node=improve.argmax(axis=1)
    paths=[node]
    for parent in reversed(links):
        node=parent[indices,node]
        paths.append(node)
    paths=np.array(paths[::-1]).T
    witnesses={}
    for i in np.flatnonzero(failed):
        path=paths[i].tolist()
        for end,v in enumerate(path):
            if v not in path[:end]:
                continue
            nodes=path[path.index(v):end+1]
            cost=sum(int(edges[i,x,y]) for x,y in zip(nodes,nodes[1:]))
            check(cost<0)
            witnesses[int(i)]=(nodes,cost)
            break
        check(int(i) in witnesses)
    return failed,witnesses



def review(blocks_,weights,d,record,expected,repeat):
    guide=rate(blocks_,d[None,:])
    before=rate(blocks_,weights)
    terms=directed(before,guide)
    step=record[:,0]
    bias=record[:,1:8]
    pure=record[:,8]
    ready=step>=0
    limit=maximum(weights,d)
    check((step>=-1).all() and (step<=limit).all() and (bias[~ready]==0).all())
    check((bias[:,0]==0).all() and (np.diff(bias,axis=1)<=0).all() and (bias>=-CAP).all())
    stop=np.where(ready,step,limit)
    on=edge_table(terms,stop,CAP)
    check(np.array_equal(bellman(on)[0],~ready))
    check(((bias[:,None,:]-bias[:,:,None]<=on)[ready]).all())
    previous=edge_table(terms,np.maximum(stop-1,0),CAP)
    fails,one=bellman(previous)
    check(np.array_equal(fails,(stop>0)|~ready))
    width=-bias[:,-1]
    short=edge_table(terms,stop,np.maximum(width-1,0))
    fails,two=bellman(short)
    check(np.array_equal(fails,(width>0)|~ready))
    check(np.array_equal(levels(terms,weights,d)[2],pure))
    updated=weights+np.maximum(0,step)[:,None]*d
    scored=rate(blocks_,updated)
    for v in scored:
        v+=bias[:,None,:v.shape[2]]
    check(matches(scored,guide)[ready].all() and abs(updated).max()<=CAP)
    a,b,_,gain=terms
    summary=dict(graph_ok=count(ready,repeat),pure_ok=count(pure>=0,repeat),
        arcs=len(set(zip(a,b))),classes=len(set(zip(a,b,gain))),largest_bias=int(width.max()),
        different=count((updated!=weights).sum(axis=1),repeat),
        steps=[int(step[ready].min()),int(step[ready].max())] if ready.any() else [])
    check(summary=={k:v for k,v in expected.items() if k!="scales"})
    return dict(previous=one,shorter=two),before,guide


def replay(inputs,weights,d,adapter,guide,source,repeat,reported):
    old=adapter["effective"]
    alpha=adapter["record"][:,-1]
    original=rate(inputs,old,alpha)
    check(matches(original,guide).all())
    check(set(reported)==set(map(str,DIVISORS)))
    for n in DIVISORS:
        base=rounded(weights,n)
        new=rounded(old,n)
        p=rounded(alpha,n)
        score=rate(inputs,base)
        after=rate(inputs,new,p)
        off=rate(inputs,new)
        old_cmp,old_strict=changes(source,score,repeat)
        new_cmp,new_strict=changes(original,after,repeat)
        t,ok,permanent=levels(directed(score,guide),base,d)
        valid=permanent>=0
        bare=rate(inputs,base+np.maximum(permanent,0)[:,None]*d)
        exact=rate(inputs,base+7*t[:,None]*d,t)
        bound=(np.max(abs(new),axis=1)<=CAP)&(abs(p)<=CAP)
        statuses=(ok,valid,ok&matches(exact,guide),valid&matches(bare,guide),bound,
                  bound&matches(after,guide),bound&matches(off,guide),ok&old_strict,bound&new_strict)
        item=dict(original=old_cmp,adapter=new_cmp,counts=[count(v,repeat) for v in statuses],
                  threshold=[int(t.min()),int(t.max())],max_weight=int(abs(new).max()))
        check(reported[str(n)]==item)


def run(repo,reference,archive,receipt):
    start=c.tick()
    result=json.loads((build.HERE/"results.json").read_text())
    check(result["files"]==build.files())
    stream=receipt.read_bytes()
    check(sha256(stream).hexdigest()==result["digest"])
    allrows=np.frombuffer(stream,dtype="<i8").reshape(2,433,9)
    cases,q,edits=build.gather(repo,reference,archive)
    weights,idx,rev,repeat=np.unique(q,axis=0,return_index=True,return_inverse=True,return_counts=True)
    rev=rev.ravel()
    check(np.array_equal(q,weights[rev]))
    costs=dict(setup=c.time_since(start))
    proofs={}
    for mode,actions,models in zip(m.MODES,allrows,edits,strict=True):
        tick=c.tick()
        inputs=blocks(r.keys_for(cases,mode))
        d=r.direction(mode)
        check(np.array_equal(actions,actions[idx][rev]))
        check(np.array_equal(models,models[idx][rev]))
        expected=result["results"][mode]
        witnesses,before,guide=review(inputs,weights,d,actions[idx],expected,repeat)
        proofs[mode]=witnesses
        costs[mode+"_graph"]=c.time_since(tick)
        tick=c.tick()
        replay(inputs,weights,d,models[idx],guide,before,repeat,expected["scales"])
        costs[mode+"_rounding"]=c.time_since(tick)
    report=dict(receipt=sha256(stream).hexdigest(),unique=len(idx),chronological=idx.tolist(),
        counts=repeat.tolist(),cycles=proofs,divisors=DIVISORS)
    costs["total"]=c.time_since(start)
    return report,costs


if __name__=="__main__":
    check(len(sys.argv)==6)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
