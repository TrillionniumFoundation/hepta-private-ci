"""Post-hoc threshold-sensitive LP updates on a limited set of already loaded components."""
from pool import F,np,record,sys,HERE,json,tag,clock
from ablate import remaining
from revisit import Limited,Ordered,M,solve
from cascade import linprog,OptimizeWarning,warnings,round_prob,integer
from rounds import refine

def rows(s,ev):
    if ev['kind']=='one':
        parts=[(1,*ev['scenario'])]
    else:
        z=F(ev['weight'])
        parts=[(z.numerator,*ev['left']),(z.denominator-z.numerator,*ev['right'])]
    mul=sum(v for v,w,f in parts)
    old=integer([0]*s.g.T)
    diff=np.zeros((s.g.T,s.n),dtype=object)
    for v,w,f in parts:
        q=integer(s.proc.masses(w,f))*v
        u=s.g.signs[w]
        old+=s.origin[u]@q
        diff+=s.A[u].transpose(0,2,1)@q
    offset=4*old-integer(s.knots)*mul*s.proc.d
    result=4*diff+(offset-max(offset))[:,None]
    return result,4*s.d*mul

def update(s,ids,target,cap,kind):
    test=Ordered(s)
    lo,x,cert=solve(s,ids)
    used=sorted(ids)
    cuts=[]
    scales=[]
    cases=[]
    best=None
    for it in range(40):
        ok,ev=test.fixed(s.costs(x),target,M)
        if ok:
            return dict(result='hit',steps=it,weights=[[i,q] for i,q in enumerate(x) if q])
        if best is None or best<F(ev['upper']):
            best=F(ev['upper'])
        A,den=rows(s,ev)
        assert F(max(A@integer(x)),den*M)<=F(ev['upper'])<target
        if kind=='upper':
            row=A.max(axis=0)
        else:
            row=A[int(np.argmax(A@integer(x)))]
        if any(np.array_equal(row,c) and den==b for c,b in zip(cuts,scales,strict=True)):
            break
        cuts.append(row)
        scales.append(den)
        cases.append(ev)
        m=len(used)
        g=np.array([[float(F(a[j],b)) for j in used] for a,b in zip(cuts,scales,strict=True)])
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',OptimizeWarning)
            res=linprog(np.r_[np.zeros(m),-1.],
                  A_ub=np.column_stack((-g,np.ones(len(g)))),b_ub=np.zeros(len(g)),
                  A_eq=np.r_[np.ones(m),0.][None,:],b_eq=np.ones(1),
                  bounds=[(0,None)]*m+[(None,None)],method='highs-ds',
                  options=dict(threads=1,dual_feasibility_tolerance=1.e-10,primal_feasibility_tolerance=1.e-10))
        if not res.success:
            break
        prob=round_prob(-res.ineqlin.marginals)
        bound=max(sum(F(v*a[j],b*M) for v,a,b in zip(prob,cuts,scales,strict=True) if v) for j in used)
        if bound<target:
            return dict(result='excluded' if kind=='upper' else 'branch only',steps=it+1,
                        upper=str(bound),proof=[[v,ev] for v,ev in zip(prob,cases,strict=True) if v])
        x=[0]*s.n
        for i,v in zip(used,round_prob(res.x[:-1]),strict=True):
            x[i]=v
        if sum(q>0 for q in x)>cap:
            break
    return dict(result='open',steps=len(cases),tested_upper=str(best))

if __name__=='__main__':
    reports=[]
    receipts=json.loads((HERE/'revisit.json').read_text())
    for i,p,old,batch,goal,count,external in remaining():
        if i not in (67,81):
            continue
        s=Limited(p,old,batch)
        r,=[z for z in receipts if z['i']==i]
        valid=sorted({j for j,ok,label in r['edit']['calls'] if ok})
        q=dict(i=i,valid=valid,goal=str(goal))
        for k in ('fixed','upper'):
            q[k]=update(s,valid,goal,len(batch),k)
            print(i,k,q[k]['result'],q[k]['steps'],flush=True)
        reports.append(q)
    print(record('residual.json',reports,sys.argv[1]))
