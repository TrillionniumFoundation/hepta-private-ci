"""Post hoc branch and exact envelope refinement for tiny, unresolved supports."""
from front import (F,np,Ordered,integer,linprog,OptimizeWarning,warnings,round_prob,M,
                   incidents,Constraints,hypotheses,auditor,record,sys,tag)
from floor import adverse,prices
from sharp import surviving
from clean import Clean
from pareto import anchor
from witness import verify_positive
from revisit import fit
from residual import rows
from refine import mixev
from itertools import product

def prep(x,d,b=F(0)):
    row=x*b.denominator-b.numerator*d
    return row,b.denominator*d

def solve_game(mat):
    m,n=len(mat),len(mat[0][0])
    a=np.array([[float(F(v,d)) for v in x] for x,d in mat])
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',OptimizeWarning)
        sol=linprog(np.r_[np.zeros(n),-1.],
              A_ub=np.column_stack((-a,np.ones(m))),b_ub=np.zeros(m),
              A_eq=np.r_[np.ones(n),0.][None,:],b_eq=np.ones(1),
              bounds=[(0,None)]*n+[(None,None)],method='highs-ds',
              options=dict(threads=1,dual_feasibility_tolerance=1.e-10,
                           primal_feasibility_tolerance=1.e-10))
    if not sol.success:
        return F(0),None
    weights=[max(0,round(-float(u)*2**46)) for u in sol.ineqlin.marginals]
    active=[(w,row) for w,row in zip(weights,mat,strict=True) if w>0]
    denom=sum(weights)
    assert denom>0
    upper=max(sum(F(w*v[j],d*denom) for w,(v,d) in active) for j in range(n))
    return upper,round_prob(sol.x[:-1])

def split(s,H,j,goal,nodes=300,extract=None):
    data=[prep(*prices(s,c),goal) for c in adverse(s,j,goal)]
    oracle=Ordered(s)
    stats=dict(nodes=0,proved=0,hit=0,reasons=[],choices=[])
    def visit(matrix,depth):
        if stats['nodes']>=nodes or depth>=20:
            stats['reasons'].append('budget')
            return F(0)
        stats['nodes']+=1
        high,x=solve_game(matrix)
        if high<0:
            stats['proved']+=1
            return -high
        if x is None:
            stats['reasons'].append('LP')
            return F(0)
        ok,ev=oracle.fixed(s.costs(x),goal,M)
        if ok:
            verify_positive(s,s.costs(x),M,ev,goal)
            idx=[i for i,d in enumerate(x) if d]
            candidate=dict(clean=[float(h.metrics(x)[0]) for h in H],
                     chosen=len(idx),ids=idx,loaded=[fit(s.p,s.trees[i],'edit')[0] for i in idx])
            if extract is not None:
                extract(x,ev)
            stats['hit']+=1
            stats['choices'].append(candidate)
            return F(0)
        a,d=rows(s,ev)
        assert F(max(a@integer(x)),d*M)<goal
        kids=[k for k,line in enumerate(a) if max(line)>=goal*d and
                  not any(min(other-line)>0 for other in a)]
        if not kids:
            return goal-F(max(a.flat),d)
        bounds=[]
        for k in kids:
            child=prep(a[k],d,goal)
            if any(np.array_equal(v,child[0]) and q==child[1] for v,q in matrix):
                stats['reasons'].append('rounding')
                return F(0)
            r=visit(matrix+[child],depth+1)
            if r<=0:
                return F(0)
            bounds.append(r)
        return min(bounds)
    branches=[]
    for k in product(*[surviving(h) for h in H]):
        extra=[(h.values[t]-max(h.values[:,j]),h.den) for t,h in zip(k,H,strict=True)]
        result=visit(data+extra,0)
        branches.append([list(k),float(result)])
        if stats['hit']:
            break
    stats['lower']=min(item[1] for item in branches)
    stats['branches']=branches
    return stats

if __name__=='__main__':
    from panels import challenge,target
    import json
    jobs=[]
    for group,i,p,old,batch,goal,item in incidents():
        if i==450:
            s=Constraints(p,old,batch)
            jobs.append(('iid450',s,anchor(s,item),goal))
            break
    from front import run
    for code,p in challenge():
        if code not in ('67-0','67-1','67-2'):
            continue
        old,batch,goal,elapsed=target(code,p)
        s=Constraints(p,old,batch)
        stages,c,l=run(p,old,batch,goal,'edit')
        j=s.idx[stages[-1][0][0][1]]
        jobs.append((code,s,j,goal))
    out={}
    for code,s,j,goal in jobs:
        H=[Clean(s,a,j) for a in (hypotheses(),auditor())]
        out[code]=split(s,H,j,goal)
        proof=out[code]
        print(code,proof['lower'],proof['nodes'],proof['hit'],proof['reasons'][:2],proof['choices'][:1],flush=True)
    print(record('branch.json',out,sys.argv[1]))
