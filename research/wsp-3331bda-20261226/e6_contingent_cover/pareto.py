"""Find certificates ruling out preserving the old fallback while reaching the new guarantee."""
from pool import F,np,incidents,retry,record,sys,tag
from ordered import Ordered
from matrix import Constraints,integer
from cascade import linprog,OptimizeWarning,warnings,round_prob,M

def law(s,group,fallback,goal):
    parts=sum(v for v,w,f in group)
    old=integer([0]*s.g.T)
    extra=np.zeros((s.g.T,s.n),dtype=object)
    for v,w,f in group:
        assert type(v) is int and v>0 and 0<=w<len(s.g.words) and 0<=f<1<<(2*len(s.g.branch))
        q=integer(s.proc.masses(w,f))*v
        y=s.g.signs[w]
        old+=s.origin[y]@q
        extra+=s.A[y].transpose(0,2,1)@q
    total=parts*s.proc.d
    offset=4*old-integer(s.knots)*total
    vals=(4*extra+offset[:,None]).max(axis=0)-max(offset)
    scale=4*s.d*parts
    benchmark=max(F(vals[fallback],scale),goal)
    den=scale*benchmark.denominator
    return vals*benchmark.denominator-scale*benchmark.numerator,den

def verify(s,cert,fallback,goal):
    assert sum(v for v,sc in cert)==M
    scores=[F(0)]*s.n
    for v,sc in cert:
        assert type(v) is int and v>0
        nums,den=law(s,sc,fallback,goal)
        scores=[u+F(v*x,den*M) for x,u in zip(nums,scores,strict=True)]
    return max(scores)

def search(s,fallback,goal):
    test=Ordered(s)
    scenarios=set()
    def singleton(k):
        w,j,f=k
        scenarios.add(((1,w,f),))
    for w in range(len(s.g.words)):
        singleton((w,0,0))
        singleton((w,0,2**(2*len(s.g.branch))-1))
    for j in range(s.n):
        ok,ev=test.fixed(s.A[:,:,:,j],goal)
        if not ok:
            if ev['kind']=='one':
                scenarios.add(((1,*ev['scenario']),))
            else:
                v=F(ev['weight'])
                scenarios.add(((v.numerator,*ev['left']),(v.denominator-v.numerator,*ev['right'])))
        singleton(s.separate(s.A[:,:,:,j]-s.A[:,:,:,fallback])[1])
    singleton(s.separate(-s.A[:,:,:,fallback])[1])
    options=sorted(scenarios)
    rows=[]
    for group in options:
        x,d=law(s,group,fallback,goal)
        rows.append([float(F(v,d)) for v in x])
    m=len(rows)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',OptimizeWarning)
        res=linprog(np.r_[np.zeros(m),1.],A_ub=np.column_stack((np.stack(rows).T,-np.ones(s.n))),
                   b_ub=np.zeros(s.n),A_eq=np.r_[np.ones(m),0.][None,:],b_eq=np.ones(1),
                   bounds=[(0,None)]*m+[(None,None)],method='highs-ds',
                   options=dict(threads=1,dual_feasibility_tolerance=1.e-10,primal_feasibility_tolerance=1.e-10))
    assert res.success
    cert=[[v,g] for v,g in zip(round_prob(res.x[:-1]),options,strict=True) if v]
    bound=verify(s,cert,fallback,goal)
    return bound,cert

def anchor(s,item):
    mask=[i not in item['bad'] for i in range(len(s.batch))]
    plan,b,j=retry(s.p,s.old,s.batch,mask)
    assert j is not None and b==F(item['before'])
    return s.idx[plan[0][1]]

if __name__=='__main__':
    from pool import HERE,json
    mode=sys.argv[1]
    saved=json.loads((HERE/'pareto.json').read_text()) if mode=='verify' else None
    out=[]
    for k,(group,i,p,old,batch,goal,item) in enumerate(incidents()):
        s=Constraints(p,old,batch)
        fallback=anchor(s,item)
        if saved is None:
            bound,cert=search(s,fallback,goal)
        else:
            cert=saved[k]['rows']
            bound=verify(s,cert,fallback,goal)
        print(group,i,'excluded',bound<0,'upper',float(bound),len(cert),flush=True)
        out.append(dict(i=i,group=group,upper=str(bound),fallback=fallback,rows=cert))
    print(record('pareto.json',out,mode))
