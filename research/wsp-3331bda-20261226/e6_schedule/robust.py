"""Conditional, all-threshold comparison against a complete earlier reference policy."""
from task import (F,itertools,defaultdict,channel,NONE,FAIL,emissions,alternatives,
                  np,singleton)
from scipy.optimize import linprog,OptimizeWarning
import warnings

BETA=F(1,100)
MINIMUM=F(1,1<<32)


def paths(times):
    ticks=sorted(set(times)|{6})
    return tuple(dict(zip(ticks,w,strict=True)) for w in itertools.product((0,1),repeat=len(ticks)))


def conditional(p,tree,word):
    fee=defaultdict(lambda:[F(0),F(0)])
    calls=F(0)
    f=F(p['failure_probability'])
    for row in tree:
        mass=F(1)
        for j,(_,e) in enumerate(row.path,1):
            if e!=NONE:
                if e==FAIL:
                    mass*=f
                else:
                    mass*=(1-f)*channel(p['reliability'][j-1])[word[j]][e]
        wrong=row.q if word[6]==0 else 1-row.q
        fee[row.fee][0]+=mass*(1-wrong)
        fee[row.fee][1]+=mass*wrong
        calls+=mass*row.n
    assert sum(a+b for a,b in fee.values())==1
    return fee,calls


def stoploss(fees,k):
    return sum((a*max(c-1-k,0)+b*max(c+1-k,0) for c,(a,b) in fees.items()),F(0))


def compare(p,first,last):
    trees=[t for _,t in first+last]
    labels=paths(set.union(*(emissions(t) for t in trees)))
    knots={c.fee+sgn for t in trees for c in t for sgn in (-1,1)}
    def mix(batch,word):
        out=defaultdict(lambda:[F(0),F(0)])
        n=F(0)
        assert all(w>0 for w,_ in batch) and sum(w for w,_ in batch)==1
        for w,t in batch:
            d,k=conditional(p,t,word)
            for c,(a,b) in d.items():
                out[c][0]+=w*a
                out[c][1]+=w*b
            n+=w*k
        return out,n
    results=[]
    for word in labels:
        table,m=mix(first,word)
        changed,n=mix(last,word)
        delta=[stoploss(table,k)-stoploss(changed,k) for k in sorted(knots)]
        results.append([delta[0],m-n,min(delta),delta[0]+BETA*(m-n)])
    return tuple(map(min,zip(*results)))


def constraints(p,reference,actions,words):
    """a*x <= b, rows carry the additional coefficient of the worst-case gain."""
    knots={r.fee+s for r in reference for s in (-1,1)}|{t[0].fee+s for t in actions for s in (-1,1)}
    costs=sorted({t[0].fee for t in actions})
    vectors={k:{c:(max(0,c-1-k),max(0,c+1-k)) for c in costs} for k in knots}
    calls=[F(t[0].n) for t in actions]
    cache={}
    for word in words:
        fees,n=conditional(p,reference,word)
        cols=[]
        for j,t in enumerate(actions):
            key=(j,word[6],word[t[0].ticks[0]] if t[0].ticks else -1)
            if key not in cache:
                table,_=conditional(p,t,word)
                assert len(table)==1 and len({(r.n,r.fee) for r in t})==1
                cache[key]=next(iter(table.items()))
            cols.append(cache[key])
        yield calls,0,n
        for k in sorted(knots):
            y=stoploss(fees,k)
            v=vectors[k]
            row=[a*v[c][0]+b*v[c][1] for c,(a,b) in cols]
            yield row,0,y
            if k==min(knots):
                yield [x+BETA*c for x,c in zip(row,calls,strict=True)],1,y+BETA*n


def recover(facets,support,ranks):
    """Exact Gauss-Jordan, floating active rows only propose equations."""
    m=len(support)
    rows={0:[F(1)]*m+[F(0),F(1)]}
    for i in ranks:
        a,b,c=facets[i]
        z=[a[j] for j in support]+[F(b),c]
        for pivot,old in rows.items():
            if z[pivot]:
                z=[v-z[pivot]*q for v,q in zip(z,old,strict=True)]
        try:
            k=next(j for j,v in enumerate(z[:-1]) if v)
        except StopIteration:
            continue
        z=[v/z[k] for v in z]
        for pivot,old in list(rows.items()):
            if old[k]:
                rows[pivot]=[v-old[k]*q for v,q in zip(old,z,strict=True)]
        rows[k]=z
        if len(rows)==m+1:
            return [rows[j][-1] for j in range(m+1)]


def eligible(p,reference):
    ticks=emissions(reference)
    f=p['failure_probability']
    table=[]
    seen=set()
    for tree in alternatives(p):
        if tree[0].ticks:
            if tree[0].ticks[0] not in (ticks|{6}):
                continue
            signature=tuple(r.q for r in tree[(1 if not f else 0):])
            if len(set(signature))==1:
                continue
            key=(tree[0].ticks[0],signature)
            if key in seen:
                continue
            seen.add(key)
        table.append(tree)
    return table


def upper(facets,m,marginals):
    # Any nonnegative multipliers normalized on gain rows give an upper bound.
    y=np.rint(np.maximum(-marginals,0.)*(1<<44))
    support=[(int(i),int(y[i])) for i in np.flatnonzero(y)]
    divisor=sum(w*facets[i][1] for i,w in support)
    if not divisor:
        return None
    dual=max([F(0)]+[sum(w*(facets[i][2]-facets[i][0][j])
                          for i,w in support)/divisor for j in range(m)])
    return dual,support


def plan_lp(p,reference,stats,report=None):
    """Maximize min mean + 0.01 * fewer calls. Returned candidates must verify exactly."""
    ticks=emissions(reference)
    if not ticks:
        assert all(r.n==1 and not r.fee for r in reference)
        stats['no_read']+=1
        if report is not None:
            report.update(upper=F(0),multipliers=[])
        return None,None
    table=eligible(p,reference)
    words=paths(ticks)
    facets=list(constraints(p,reference,table,words))
    stats['cases']+=1
    stats['constraints']+=len(facets)
    stats['templates']+=len(table)
    H=np.array([[*a,b] for a,b,c in facets],dtype=float)
    rhs=np.array([c for a,b,c in facets],dtype=float)
    m=len(table)
    best=F(0)
    pure=None
    for j,t in enumerate(table):
        if any(a[j]>c for a,_,c in facets):
            continue
        value=min(c-a[j] for a,b,c in facets if b)
        if value<=best:
            continue
        best=value
        if value>=MINIMUM:
            batch=singleton(t)
            quality=compare(p,singleton(reference),batch)
            assert min(quality)>=0 and quality[-1]==value
            pure=(batch,quality)
    if report is not None:
        report['deterministic']=best
    # Include no change as a feasible column. With strict objective gain any
    # reference mass can be removed and the remaining actions renormalized.
    M=np.column_stack([H[:,:-1]-rhs[:,None],H[:,-1]])
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',OptimizeWarning)
        sol=linprog(np.r_[np.zeros(m),-1.],A_ub=np.vstack([M,np.r_[np.ones(m),0.]]),
                    b_ub=np.r_[np.zeros(len(M)),1.],
                    bounds=(0,None),method='highs-ds',
                    options=dict(threads=1,dual_feasibility_tolerance=1e-10,
                                 primal_feasibility_tolerance=1e-10))
    stats['pivot']+=int(sol.nit)
    if sol.success and report is not None:
        cert=upper(facets,m,sol.ineqlin.marginals[:-1])
        if cert is not None:
            report.update(upper=cert[0],multipliers=cert[1])
    if not sol.success or sol.x[-1]<float(MINIMUM)*.5:
        stats['lp_failed' if not sol.success else 'lp_flat']+=1
        return pure,pure
    support=np.flatnonzero(sol.x[:-1]>1e-10)
    if len(support)==1:
        return pure,pure
    stats['support_max']=max(stats['support_max'],int(len(support)))
    ranks=np.lexsort((-np.abs(sol.ineqlin.marginals[:-1]),np.round(np.abs(sol.ineqlin.residual[:-1]),9)))
    solution=recover(facets,support,ranks)
    if solution is None or min(solution)<=0 or sum(solution[:-1])!=1:
        stats['invalid_vertex']+=1
        return pure,pure
    batch=tuple((w,table[j]) for w,j in zip(solution[:-1],support,strict=True))
    result=compare(p,singleton(reference),batch)
    if min(result)<0 or result[-1]<MINIMUM:
        stats['invalid_exact']+=1
        return pure,pure
    if pure and pure[1][-1]>=result[-1]:
        return pure,pure
    return pure,(batch,result)
