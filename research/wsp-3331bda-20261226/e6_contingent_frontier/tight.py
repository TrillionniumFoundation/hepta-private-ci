"""Post hoc, exact epigraph certificates and restricted feasible contenders."""
from front import (F,np,Ordered,integer,linprog,OptimizeWarning,warnings,M,
                 incidents,Limited,hypotheses,auditor,record,sys,tag,clock,run,serial,singleton)
from floor import adverse,prices
from sharp import surviving
from clean import Clean
from pareto import anchor
from witness import verify_positive
from revisit import fit
from residual import rows
from branch import prep
from cascade import round_prob
from itertools import product

def minimize(guard,cuts,ids,slack=0.):
    mat=cuts+guard
    a=np.array([[float(F(r[j],d)) for j in ids] for r,d in mat])
    n=len(ids)
    m=len(cuts)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',OptimizeWarning)
        result=linprog(np.r_[np.zeros(n),-1.],
                A_ub=np.column_stack((-a,np.r_[np.zeros(m),np.ones(len(guard))])),
                b_ub=np.r_[np.full(m,-slack),np.zeros(len(guard))],
                A_eq=np.r_[np.ones(n),0.][None,:],b_eq=np.ones(1),
                bounds=[(0,None)]*n+[(None,None)],method='highs-ds',
                options=dict(threads=1,dual_feasibility_tolerance=1.e-10,
                              primal_feasibility_tolerance=1.e-10))
    if not result.success:
        return F(0),None
    a=[max(0,round(-float(v)*(1<<48))) for v in result.ineqlin.marginals]
    den=sum(a[m:])
    active=[(v,r,d) for v,(r,d) in zip(a,mat,strict=True) if v]
    assert den>0
    low=-max(sum(F(v*r[j],d*den) for v,r,d in active) for j in ids)
    x=[0]*len(mat[0][0])
    for j,v in zip(ids,round_prob(result.x[:-1]),strict=True):
        x[j]=v
    return max(F(0),low),x

def guards(H,j,kind):
    if kind=='point':
        for k in product(*[surviving(h) for h in H]):
            yield [(h.values[t]-max(h.values[:,j]),h.den) for h,t in zip(H,k,strict=True)]
    else:
        yield [(line-line[j],h.den) for h in H for line in h.values]

def optimize(s,ids,ready,H,j,goal,init,kind,budget=55):
    oracle=Ordered(s)
    stats=dict(nodes=0,pass_count=0,novel=0,refused=0)
    known={a:True for a in ready}
    ids=sorted(ids)
    upper=None
    plan=None
    def admit(x,ev):
        nonlocal upper,plan
        active=[i for i,v in enumerate(x) if v]
        if len(active)>len(s.batch):
            stats['refused']+=1
            return
        val=max(h.prices(x)[int(kind!='point')] for h in H)
        if upper is not None and val>=upper:
            return
        for a in active:
            assert a in ids
            if a not in known:
                known[a]=fit(s.p,s.trees[a],'edit')[0]
            if not known[a]:
                stats['refused']+=1
                return
        proof=verify_positive(s,s.costs(x),M,ev,goal)
        upper=val
        plan=dict(prices=[[float(z) for z in h.prices(x)] for h in H],
                  gain=[float(h.metrics(x)[0]) for h in H],
                  floor=float(proof),writes=len(set(active)-ready),
                  ids=[[a,x[a]] for a in active],receipt=tag(ev))
        stats['pass_count']+=1

    def explore(G,C,depth):
        if stats['nodes']>=budget or depth>=20:
            return F(0)
        stats['nodes']+=1
        low,x=minimize(G,C,ids,0.)
        if x is None or (upper is not None and low>=upper-F(1,10**10)):
            return low
        ok,ev=oracle.fixed(s.costs(x),goal,M)
        if ok:
            admit(x,ev)
            return low
        # Rounding in a tight row may produce a repeat.  Retry with inward slack.
        for slack in (1e-9,1e-10):
            _,y=minimize(G,C,ids,slack)
            if y is None:
                continue
            good,extra=oracle.fixed(s.costs(y),goal,M)
            if good:
                admit(y,extra)
                return low
            ev=extra
            x=y
            break
        a,d=rows(s,ev)
        assert F(max(a@integer(x)),d*M)<goal
        b=a[:,ids]
        line=b.max(axis=0)
        if F(line@integer([x[i] for i in ids]),d*M)<goal:
            children=[a.max(axis=0)]
        else:
            children=[a[k] for k,v in enumerate(b) if max(v)>=goal*d
                      and not any(min(alt-v)>0 for alt in b)]
        if not children:
            return low
        guards=[]
        for row in children:
            new=prep(row,d,goal)
            if any(np.array_equal(c,new[0]) and u==new[1] for c,u in C):
                return low
            stats['novel']+=1
            guards.append(explore(G,C+[new],depth+1))
        return max(low,min(guards))

    # Every clean optimum is represented by a surviving pair.
    lower=min(explore(G,init,0) for G in guards(H,j,kind))
    if upper is not None:
        assert lower<=upper,(lower,upper)
    return dict(stats=stats,lower=float(lower),upper=None if upper is None else float(upper),
                envelope=[str(lower),str(upper)],witness=plan)

def problems():
    for group,i,p,old,batch,goal,item in incidents():
        if i==450:
            yield 'iid450',p,old,batch,goal
            break
    from panels import challenge,target
    for code,p in challenge():
        old,batch,goal,elapsed=target(code,p)
        yield code,p,old,batch,goal

def build(name,p,old,batch,goal):
    s=Limited(p,old,batch)
    stage,c,logs=run(p,old,batch,goal,'edit')
    j=s.idx[stage[-1][0][0][1]]
    passed={e['tree'] for e in logs['entries'] if e['original'] and e['rows'][-1]['ok']}
    ready={s.idx[t] for w,t in batch if t==old or tag(serial(singleton(t))) in passed}
    assert j in ready
    H=[Clean(s,h,j) for h in (hypotheses(),auditor())]
    initial=[prep(*prices(s,c),goal) for c in adverse(s,j,goal)]
    result=dict(size=s.n,complete=s.n==s.flow.size(),cap=len(batch),admitted=len(ready))
    for kind in ('point','shared'):
        for subset in ('cached','relaxed'):
            ids=ready if subset=='cached' else set(range(s.n))
            trial=optimize(s,ids,ready,H,j,goal,initial,kind)
            print(name,kind,subset,trial['lower'],trial['upper'],trial['stats'],flush=True)
            result[kind+'_'+subset]=trial
    return result

if __name__=='__main__':
    t=clock()
    out={}
    for name,p,old,batch,goal in problems():
        out[name]=build(name,p,old,batch,goal)
    print('cpu',(clock()-t)/1.e9)
    print(record('tight.json',out,sys.argv[1]))
