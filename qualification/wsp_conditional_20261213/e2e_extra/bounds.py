"""Exact finite-game bounds for retrospective direction repairs on priced actions."""
from first import np,fit,design,decide,source,collect,choose,scheduled,ALGO,itertools,dump,csvout
from fractions import Fraction as F
from scipy.optimize import linprog
from math import lcm

def word(x):return F(float(x))
def solve(P):
    """Recover exact simplex masses equalizing all active rows of a square game."""
    n=len(P);assert P.shape==(n,n)
    A=[[F(int(x)) for x in a]+[F(-1),F(0)]for a in P]+[[F(1)]*n+[F(0),F(1)]]
    for j in range(n+1):
        i=next(i for i in range(j,n+1)if A[i][j])
        A[i],A[j]=A[j],A[i]
        A[j]=[v/A[j][j]for v in A[j]]
        for i in range(n+1):
            if i==j:continue
            q=A[i][j];A[i]=[v-q*e for v,e in zip(A[i],A[j])]
    weights=np.array([a[-1]for a in A[:n]],object)
    assert min(weights)>=0 and sum(weights)==1
    return weights,A[-1][-1]

def bounds(C,n,days,pool,scale):
    drops=[v for r in range(n+1)for v in itertools.combinations(range(16),r)]
    keep=np.array([[int(i not in v)for v in drops]for i in range(16)],object)
    V=C@keep
    # Proposal only. Both equilibrium equalities and both inequalities are
    # verified on the complete rational game, without solver tolerances.
    M=V.astype(float)/scale
    a=len(drops);b=len(pool)
    res=linprog([0]*a+[1],np.c_[M,-np.ones(b)],np.zeros(b),
                np.array([[1.]*a+[0.]]),np.array([1.]),bounds=[(0,None)]*a+[(None,None)])
    assert res.success
    I=np.flatnonzero(res.ineqlin.marginals< -1.e-10)
    J=np.flatnonzero(res.x[:-1]>1.e-10)
    H=V[I][:,J]
    dual,q=solve(H);primal,v=solve(H.T)
    assert v==q and max(V[:,J]@dual)==v==min(primal@V[I])
    forced=np.flatnonzero(V.max(0)<0)
    worst=np.argmin(V.max(0))
    date=lambda j:[days[i]for i in drops[j]]
    return dict(allow_delete=n,all_scenarios=a,pure_best=float(F(max(V.min(1)),scale)),
        value=str(v/scale),value_float=float(v/scale),active_rules=[dict(**pool[i],weight=str(t))for i,t in zip(I,primal)],
        active_removals=[dict(drop=date(j),mass=str(t))for j,t in zip(J,dual)],
        weighted_upper_by_family={k:float(max((V[:,J]@dual)[[r['family']==k for r in pool]])/scale)for k in sorted({r['family']for r in pool})},
        negative_all_rules=len(forced),single_witness=date(worst),single_witness_best=float(F(int(max(V[:,worst])),scale)),
        subgame=[[str(F(int(w),scale))for w in v] for v in H])

def main():
    s=source();T=collect(s,choose(scheduled(s,'T')))
    B=collect(s,choose(scheduled(s,ALGO)))
    days=np.unique(B.day);dates=[str(np.datetime64(int(d),'D'))for d in days]
    models=[fit(T,name)for name in ('joint','clock','liquidity')]
    priced=np.isfinite(B.y[:,:,1,0])
    scale=lcm(10,max(word(a).denominator for a in B.y[:,:,1][priced].ravel()))
    ratio=lambda v:int(word(v)*scale)
    assert all(word(a)*scale==ratio(a)for a in B.y[:,:,1][priced].ravel())
    scores=[];pool=[];records=[];fees={}
    for timing in ('liquid','first'):
        chosen=decide(B,models[0])[1][timing]
        ix=chosen&priced
        day=B.day[np.nonzero(ix)[0]]
        idx=np.array([(day==d).astype(int)for d in days],object).T
        g,c=np.array([[ratio(x)for x in row]for row in B.y[:,:,1][ix]],object).T
        for m in models:
            X=design(B,m.name,m.mu,m.scale)[ix]
            u=[word(a)-word(b)for a,b in m.w]
            f=[sum(word(x)*y for x,y in zip(row,u))for row in X]
            z=X@m.w;raw=z[:,0]-z[:,1]
            ranks=sorted(set(f));r={v:j for j,v in enumerate(ranks)}
            a=np.array([r[v]for v in f]);fb=np.searchsorted(np.unique(raw),raw)
            assert np.array_equal(a,fb)
            for orientation in (1,-1):
                label=f'{timing}_{m.name}_'+('up'if orientation>0 else'down')
                side=orientation*(2*(a[None,:]>=np.arange(len(ranks)+1)[:,None]).astype(int)-1)
                cost=side*g-c-scale//10
                table=cost@idx
                assert np.array_equal(table.sum(1),cost.sum(1))
                peak=F(int(max(table.sum(1))),scale);unit=peak/len(day)+F(1,10)
                fees[label]=dict(critical_fee=str(unit),best=str(peak))
                records.append(dict(family=label,priced=len(day),missing=chosen.sum()-len(day),policies=len(table),
                       best_known=float(peak),critical_fee=float(unit),
                       best_delete1=float(F(int(max(table.sum(1)-table.max(1))),scale)),
                       best_delete2=float(F(int(max(table.sum(1)-np.sort(table,1)[:,-2:].sum(1))),scale))))
                pool.extend(dict(family=label,index=int(j)) for j in range(len(table)))
                scores.extend(table)
    C=np.stack(scores);out=[bounds(C,r,dates,pool,scale)for r in (0,1,2)]
    dump('bounds.json',dict(population=len(pool),fee='1/10',scale=scale,ranking_checked=True,per_family=fees,games=out))
    csvout('bounds.csv',records)
    for r in out:print(r['allow_delete'],r['value_float'],r['single_witness'],r['single_witness_best'])
if __name__=='__main__':main()
