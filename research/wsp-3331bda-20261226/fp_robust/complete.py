"""Full 12-target frontier. Reuse only mathematically applicable prior cuts."""
from core import (np,F,g,S,WIDTH,TEST,TEST_SEED,LAWS,targets,build,worlds,meta,
                  json,HERE,digest,sys,generation,flip,edit)
from subsets import load,expose_all,lp,euclidean,accept,deny,RHO
from frontier import Collection,objectives
from benchmark import guarantee
from verify import read,contrary,witness,parse_ids
from construct import direct
from scipy.optimize import minimize

assert digest(HERE/'focus.json')=='117d5330d761b2e91092f7583192cc31638d6ad8bcbe3b2fb4b580e02fbd6630'
assert digest(HERE/'frontier.json')=='a0154c4b8bb3f42217c9476213657c30e66146e54dc4d99afba939dca67b67ee'


def prepare(lib):
    panel=worlds(TEST_SEED,TEST,1.)
    rows,trees=build(lib,panel,generation((WIDTH,99)),{})
    old=read('frontier')
    assert targets(rows)==old['targets']
    backup=read('resolution')
    focus=read('focus')['panels']['seen']
    assert not focus['unknown'] and focus['bits']==WIDTH
    inserts={(w['name'],w['law']):w['minimum'] for w in focus['details']}
    exact=targets(rows,99)
    for j,r in enumerate(rows):
        if r.original<4 or not r.weight:
            continue
        if j not in exact:
            # The two exact laws belong to their cells. At least one rules the flip out.
            opposed=[(-int(r.evidence[law,99][0,0]) if r.sign>0 else int(r.evidence[law,99][0,1]))
                     for law in LAWS]
            assert min(opposed)<0
            continue
        name='seen_'+str(j)
        assert backup['votes'][name]['exact']==list(r.margins(99))
        # Evidence was cached. Never mutate a record shared with another row.
        r.evidence={k:v.copy() for k,v in r.evidence.items()}
        for law in LAWS:
            stored=backup['detailed'][str(WIDTH)][law][name]
            q=stored['lower'] if stored['status']=='proved' else inserts[name,law]
            assert 0<q<=r.margins(99)[LAWS.index(law)]
            if r.sign>0:
                r.evidence[law,WIDTH][0,1]=-q
            else:
                r.evidence[law,WIDTH][0,0]=q
    assert exact==targets(rows) and len(exact)==12
    facts=expose_all(lib,panel,rows)
    pool=Collection(panel,rows,trees,facts)
    return pool,facts,old


def proposal(A,b,start):
    try:
        return euclidean(A,b,start)
    except AssertionError:
        # An active-subset run failed the tight scipy exit condition.
        # Restart strictly inside the ball. Real interval acceptance / exclusion is mandatory.
        C=np.c_[A,-np.ones(len(A))]
        obj=np.r_[np.zeros(49),-1.]
        z=np.r_[np.zeros(49),-b.max()-.01]
        result=minimize(lambda x:(-x[-1],obj),z,jac=True,method='SLSQP',
                        constraints=[dict(type='ineq',fun=lambda x:C@x-b,jac=lambda x:C),
                                     dict(type='ineq',fun=lambda x:RHO**2-x[:-1]@x[:-1],
                                          jac=lambda x:np.r_[-2*x[:-1],0.])],
                        options={'maxiter':512,'ftol':1e-9})
        assert result.success and len(result.multipliers)==len(A)+1
        print('restarted',len(A),result.nit,file=sys.stderr,flush=True)
        return result.x,result.multipliers[:-1],int(result.nit)


def reduced(A,b,start,dual,omit):
    current=set(np.flatnonzero(dual>0))
    pivots=0
    # A solution of a relaxation proves impossibility via its multipliers.
    # A feasible solution still has to pass every non-omitted inequality.
    for _ in range(20):
        which=np.array(sorted(current))
        z,y,k=proposal(A[which],b[which],start)
        pivots+=k
        v=np.zeros(len(A))
        v[which]=y
        if z[-1]<0:
            return z,v,pivots
        slack=A@z[:-1]-b
        slack[omit]=np.inf
        if slack.min()>1e-8:
            return z,v,pivots
        add=set(np.argsort(slack)[:32])
        add.update(np.argsort(np.where(slack<=1e-8,slack,np.inf))[:8])
        add.difference_update(omit)
        if add<=current:
            break
        current.update(add)
    mask=np.ones(len(A),dtype=bool)
    mask[omit]=False
    z,y,k=proposal(A[mask],b[mask],start)
    v=np.zeros(len(A))
    v[mask]=y
    return z,v,k+pivots


def evaluate(pool,kind,mask,relax=False):
    A,b,proof=pool.problem(mask)
    omit=[k for i,k in enumerate(pool.variables) if relax and not ((mask>>i)&1)]
    valid=np.ones(len(A),dtype=bool)
    valid[omit]=False
    x,dual,pivots=lp(A[valid],b[valid],RHO/7)
    y=np.zeros(len(A))
    y[valid]=dual
    stages=0
    if kind=='ball' and x[-1]<=0 and float(y@b)<=.625*np.linalg.norm(A.T@y)+1e-7:
        x,y,stages=reduced(A,b,x,y,omit)
    if x[-1]>0:
        if relax:
            return None
        item=accept(proof,x[:-1],pool.population,pool.targets(mask),kind)
    else:
        item=deny(proof,y,kind)
    return dict(**item,pivots=pivots,slsqp=stages)


def explore(pool,old,kind):
    remaining=set(range(1<<12))
    search=old['searches'][kind]
    previous=old['targets']
    original_ids=[pool.choices.index(j) for j in previous]
    new=[j for j in range(12) if j not in original_ids]
    records=[]
    def apply(mask,item,origin):
        if item['proved']:
            drop={j for j in remaining if (j&mask)==j}
        else:
            needed,val=pool.exclude(mask,item)
            drop={j for j in remaining if j&needed==val}
        if drop:
            remaining.difference_update(drop)
            records.append(dict(mask=mask,origin=origin,count=len(drop),proof=item))
            print(kind,origin,mask,item['proved'],len(remaining),file=sys.stderr,flush=True)
    for h in search['history']:
        mask=sum(1<<new_i for i,new_i in enumerate(original_ids) if h['mask']>>i&1)
        apply(mask,h,'first')
    for j in new:
        if not any(mask>>j&1 for mask in remaining):
            continue
        item=evaluate(pool,kind,1<<j,True)
        if item is not None:
            apply(1<<j,item,'relax')
    priorities=[pool.priority(1<<j) for j in range(12)]
    priority={m:sum(priorities[i] for i in range(12) if m>>i&1) for m in remaining}
    while remaining:
        m=max(remaining,key=lambda mask:(mask.bit_count(),priority[mask],mask))
        item=evaluate(pool,kind,m)
        apply(m,item,'final')
        assert m not in remaining
    good=[r['mask'] for r in records if r['proof']['proved']]
    frontier=[m for m in good if not any((m&n)==m and n!=m for n in good)]
    assert frontier
    # Refer to previously saved proofs by mask to avoid duplicating certificates.
    for record in records:
        if record['origin']=='first':
            record['prior_mask']=record.pop('proof')['mask']
    return dict(history=records,front=frontier)


def replay(pool,facts,old,summary,kind):
    remaining=set(range(1<<12))
    base={r['mask']:r for r in old['searches'][kind]['history']}
    good=[]
    for entry in summary['history']:
        m=entry['mask']
        proof=base[entry['prior_mask']] if entry['origin']=='first' else entry['proof']
        ids=pool.labels(m)
        if proof['proved']:
            witness(kind,proof,pool.population,pool.rows,facts,pool.trees,ids)
            removed={i for i in remaining if i&m==i}
            good.append(m)
        else:
            fixed=contrary(kind,proof,pool.rows,facts,pool.choices,ids)
            removed={i for i in remaining if (i&fixed)==(m&fixed)}
        assert len(removed)==entry['count']
        remaining-=removed
    assert not remaining
    assert sorted(summary['front'])==sorted(
        m for m in good if not any(m!=n and m&n==m for n in good))


def construct(pool,mask):
    A,b,env=pool.problem(mask)
    desired=pool.targets(mask)
    x,history=direct(A,b)
    z,_,iterations=euclidean(A,b,np.r_[np.zeros(49),-b.max()])
    answer=dict(mask=mask,ids=pool.labels(mask),lp=history,slsqp=iterations)
    for key,delta in [('direct',x),('gradient',z[:-1])]:
        if delta is None:
            answer[key]=dict(proved=False)
        else:
            answer[key]=accept(env,delta,pool.population,desired,'ball')
    return answer


def run():
    with load() as lib:
        pool,facts,old=prepare(lib)
        reports={}
        for k in ('box','ball'):
            report=explore(pool,old,k)
            replay(pool,facts,old,report,k)
            reports[k]=report
    sets=sorted({m for row in reports.values() for m in row['front']}|{4095})
    g.eval_init()
    exact,stats=objectives(pool,sets)
    for r in reports.values():
        r['best_pair']=max(r['front'],key=exact.__getitem__)
        r['best_bound']=max(r['front'],key=pool.priority)
    winners=sorted({reports['ball'][k] for k in ('best_pair','best_bound')})
    proposals=[construct(pool,m) for m in winners]
    return dict(**meta('COMPLETE.md','complete.py','frontier.json','frontier.py','construct.py',
                       'verify.py','focus.json','resolution.json','benchmark.py','subsets.py',
                       'expose.cpp','optimize.py'),
                seed=TEST_SEED,n=TEST,targets=pool.choices,search=reports,
                objectives=stats,winners=proposals)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
