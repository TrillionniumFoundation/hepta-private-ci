"""Compute the exact common-threshold certificate against E6, including retiming."""
from prior import (np,F,baseline,retime,singleton,addition,check,tag,serial)
from expand import UnionKernel,overspends
from math import lcm
from copy import copy

SMALL=F(1,40)
WIDE=F(1,20)
M=addition.M
Game=addition.Game
Expanded=addition.Expanded


def plan(g,ext,r):
    best=singleton(g.base)
    value=F(0)
    for problem in (g,ext):
        kernel=problem.box if r==SMALL else type(problem.box)(problem,r)
        a,lo,hi,details=problem.solve(kernel)
        if lo>value:
            value=lo
            best=problem.mixture(a,M)
    return best,value


def direct_bound(g,old,batch,r):
    """Every leaf of B couples with the corresponding unretimed E6 leaf."""
    assert len(g.base)==len(old)
    for a,b in zip(g.base,old,strict=True):
        assert a.q==b.q and a.fee<=b.fee and a.n==b.n
        assert tuple(x[1] for x in a.path)==tuple(x[1] for x in b.path)
    if batch==singleton(old):
        return F(0)
    assert sum(w for w,t in batch)==1 and all(w>0 and M%w.denominator==0 for w,t in batch)
    rows=old+sum((tree for _,tree in batch),())
    unit=100*lcm(*(z.fee.denominator for z in rows))
    knots=sorted({int((z.fee+s)*unit) for z in rows for s in (-1,1)})
    tmp=copy(g)
    tmp.T=len(knots)
    tmp.external={}
    values={}
    def z(v):
        key=v.q,v.n,v.fee
        if key not in values:
            arr=[]
            assert v.q in (0,1)
            for u in (0,1):
                reward=(1 if v.q==u else -1)*unit-int(v.fee*unit)
                arr.append([reward-v.n*(unit//100)-5*max(-reward-t,0) for t in knots])
            values[key]=np.asarray(arr,dtype=object)
        return values[key]
    v=-M*np.stack([z(row) for row in old],axis=2)
    later={}
    for w,tree in batch:
        q=int(M*w)
        states,actions,term=check(g.p,tree)
        if all(y.path in g.fees for y in tree):
            stop={y.path:y for y in tree}
            for j,b in enumerate(g.base):
                a,=[stop[b.path[:k]] for k in range(len(b.path)+1) if b.path[:k] in stop]
                assert a.fee<=b.fee and a.n<=b.n
                v[:,:,j]+=q*z(a)
        else:
            assert len(tree)==3 and not overspends(tree,g.base)
            tick=tree[0].ticks[0]
            assert all(len(a.path)==tick and a.ticks==(tick,) for a in tree)
            data=np.stack([z(y) for y in tree],axis=2)
            assert [y.path[-1][1] for y in tree]==[-1,0,1]
            first=g.base[0].ticks[0]
            assert tick>=first
            if tick==first:
                which=[b.path[first-1][1]+1 for b in g.base]
                v+=q*data[:,:,which]
            else:
                assert tick in g.ticks|{6}
                if tick not in later:
                    tmp.external[tick]=2*(len(g.branch)+len(later))
                    later[tick]=np.zeros_like(data)
                later[tick]+=q*data
    proc=UnionKernel(tmp,r)
    score,flags=proc.worst((v,later))
    w,k=map(int,np.unravel_index(score.argmin(),score.shape))
    choices=flags[w,k]
    q=proc.main.masses(w,choices)
    y=int(g.signs[w])
    check_value=sum(a*b for a,b in zip(q,v[y,k],strict=True))*(proc.d//proc.main.d)
    for tick,x in later.items():
        check_value+=proc.response(tick,w,choices)@x[y,k]
    assert check_value==score[w,k]
    return F(check_value,M*unit*proc.d)


def build(p):
    old=baseline(p)[0]
    b=retime(p,old)
    game=Game(p,b)
    ext=Expanded(game,True)
    small,first=plan(game,ext,SMALL)
    wide,second=plan(game,ext,WIDE)
    candidates=dict(e6=singleton(old),retime=singleton(b),wide=wide,small=small)
    values={}
    cache={}
    for name,batch in candidates.items():
        if batch not in cache:
            cache[batch]=direct_bound(game,old,batch,WIDE)
        values[name]=cache[batch]
    assert values['wide']>=second and values['retime']>=0
    which=max(values,key=values.get)
    best=candidates[which]
    candidates['chosen']=best
    values['chosen']=values[which]
    return old,candidates,values,dict(which=which,wide_vs_B=str(second),small_vs_B=str(first))
