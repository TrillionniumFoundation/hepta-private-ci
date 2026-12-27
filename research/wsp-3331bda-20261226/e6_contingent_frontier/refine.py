"""Post hoc tighten two old open lower bounds by adding exact adversarial scenarios."""
from front import (F,np,Ordered,integer,linprog,OptimizeWarning,warnings,round_prob,M,
                   incidents,Constraints,hypotheses,auditor,record,sys)
from floor import adverse,prices
from sharp import surviving
from clean import Clean
from pareto import anchor
from witness import verify_positive
from revisit import fit

def mixev(ev):
    if ev['kind']=='one':
        return ((1,*ev['scenario']),)
    rho=F(ev['weight'])
    return ((rho.numerator,*ev['left']),(rho.denominator-rho.numerator,*ev['right']))

def certify(s,H,k,weights,cases,target):
    vals=[(h.values[o]-max(h.values[:,h.prior]),h.den) for h,o in zip(H,k,strict=True)]
    dual=[(m,prices(s,cases[i])) for i,m in weights['u']]
    v=weights['v']
    assert all(type(x) is int and x>=0 for x in v) and sum(v)>0
    assert all(type(x) is int and x>0 for x,z in dual)
    dc=list(zip(v,vals,strict=True))
    high=max(sum(F(a*u[j],d) for a,(u,d) in dual+dc)
             -sum(a for a,pair in dual)*target for j in range(s.n))
    return -high/sum(v)

def refine(s,H,j,goal):
    scenarios=adverse(s,j,goal)
    G=[]
    def add(group):
        a,d=prices(s,group)
        G.append([float(F(x,d)-goal) for x in a])
    for ev in scenarios:
        add(ev)
    test=Ordered(s)
    labels=[]
    for a in surviving(H[0]):
        for b in surviving(H[1]):
            k=(a,b)
            trial={}
            for it in range(60):
                clean=[[float(F(v,h.den)) for v in h.values[o]-max(h.values[:,j])]
                       for o,h in zip(k,H,strict=True)]
                m=len(G)
                n=s.n
                A=np.column_stack((-np.array(G+clean),np.r_[np.zeros(m),1.,1.]))
                with warnings.catch_warnings():
                    warnings.simplefilter('ignore',OptimizeWarning)
                    result=linprog(np.r_[np.zeros(n),-1.],A_ub=A,b_ub=np.zeros(m+2),
                             A_eq=np.r_[np.ones(n),0.][None,:],b_eq=np.ones(1),
                             bounds=[(0,None)]*n+[(None,None)],method='highs-ds',
                             options=dict(threads=1,dual_feasibility_tolerance=1.e-10,
                                       primal_feasibility_tolerance=1.e-10))
                assert result.success
                raw=[max(0,round(-float(v)*(1<<44))) for v in result.ineqlin.marginals]
                mult={'u':[(i,v) for i,v in enumerate(raw[:-2]) if v],'v':raw[-2:]}
                lower=certify(s,H,k,mult,scenarios,goal)
                trial=dict(k=k,steps=it+1,lower=float(lower),strict=bool(lower>0))
                if lower>0:
                    break
                x=round_prob(result.x[:-1])
                ok,ev=test.fixed(s.costs(x),goal,M)
                if ok:
                    levels=[float(h.metrics(x)[0]) for h in H]
                    verify_positive(s,s.costs(x),M,ev,goal)
                    selected=[o for o,v in enumerate(x) if v]
                    trial.update(accepted=levels,indices=selected,
                        feasible=[fit(s.p,s.trees[i],'edit')[0] for i in selected])
                    break
                group=mixev(ev)
                if group in scenarios:
                    break
                add(group)
                assert max(G[-1])>=0.
                scenarios.append(group)
                if np.dot(G[-1],result.x[:-1])>=-1.e-10:
                    break
            labels.append(trial)
    minimum=max(0.,min(z['lower'] for z in labels))
    return dict(minimum=minimum,rows=len(scenarios),data=labels)

if __name__=='__main__':
    out=[]
    for name,i,p,old,batch,goal,item in incidents():
        if i not in (450,59):
            continue
        s=Constraints(p,old,batch)
        j=anchor(s,item)
        h=[Clean(s,a,j) for a in (hypotheses(),auditor())]
        r=refine(s,h,j,goal)
        print(i,'minimum',r['minimum'],'cuts',r['rows'],[z for z in r['data'] if not z['strict']][:4],flush=True)
        out.append(dict(name=name,i=i,proof=r))
    print(record('refinement.json',out,sys.argv[1]))
