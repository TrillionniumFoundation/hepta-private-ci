"""Mask elimination using integer real-network obstructions and constructive presentations."""
from core import (np,F,g,S,WIDTH,TEST,TEST_SEED,LAWS,targets,build,worlds,plan,meta,KEY,
                  json,HERE,digest,sys,generation,flip,score)
from optimize import constraints,MIN_GAP
from subsets import load,expose_all,intervals,lp,euclidean,accept,deny,RHO
from benchmark import guarantee,outward

assert digest(HERE/'holdout.json')=='aabb1f19dad2ff9c84244c0a9fa52c6a6df5e05757bc831f817ebb4e991210a9'
assert digest(HERE/'subsets.json')=='771136191d97a20c32d8ca381c41959c59484876c86c43944ea4af5f02ffdd90'


class Collection:
    def __init__(self,panel,rows,trees,facts):
        self.population=panel
        self.rows=rows
        self.trees=trees
        self.choices=targets(rows)
        self.variables=[]
        n=0
        for j,r in enumerate(rows):
            if not np.isfinite(r.bound):
                continue
            if j in self.choices:
                assert r.original in (4,5)
                self.variables.append(n)
            n+=1 if r.original>3 else 2
        self.start=(*constraints(rows,[]),*intervals(rows,facts,[]))
        self.end=(*constraints(rows,self.choices),*intervals(rows,facts,self.choices))
        assert len(self.variables)==len(self.choices)
        assert self.start[0].shape==(n,49)
        indices=np.ones(n,dtype=bool)
        indices[self.variables]=False
        for a,b in zip(self.start,self.end,strict=True):
            assert np.array_equal(a[indices],b[indices])

    def labels(self,mask):
        return [j for i,j in enumerate(self.choices) if (mask>>i)&1]

    def problem(self,mask):
        indices=[j for i,j in enumerate(self.variables) if (mask>>i)&1]
        arrays=[]
        for a,b in zip(self.start,self.end,strict=True):
            item=a.copy()
            item[indices]=b[indices]
            arrays.append(item)
        return *arrays[:2],tuple(arrays[2:])

    def targets(self,mask):
        return flip(self.trees,self.rows,self.labels(mask))

    def priority(self,mask):
        return sum((self.rows[j].lower(WIDTH) for j in self.labels(mask)),F(0))

    def exclude(self,mask,result):
        used={j for j,_ in result['multipliers']}
        needed=sum(1<<i for i,j in enumerate(self.variables) if j in used)
        return needed,mask&needed


def estimate(pool,mask,kind):
    A,b,env=pool.problem(mask)
    x,y,k=lp(A,b,RHO/7)
    method='simplex'
    if kind=='ball' and x[-1]<=0:
        # Try the box certificate on the larger domain first.
        if float(y@b)>.625*np.linalg.norm(A.T@y)+1e-7:
            proof=deny(env,y,'ball')
            return dict(**proof,method='simplex',iterations=k)
        x,y,k=euclidean(A,b,x)
        method='SLSQP'
    if x[-1]>0:
        proof=accept(env,x[:-1],pool.population,pool.targets(mask),kind)
    else:
        proof=deny(env,y,kind)
    return dict(**proof,method=method,iterations=k)


def search(pool,kind):
    remaining=set(range(1<<len(pool.choices)))
    proof=[]
    front=[]
    while remaining:
        mask=max(remaining,key=lambda m:(m.bit_count(),pool.priority(m),m))
        item=estimate(pool,mask,kind)
        if item['proved']:
            drop={m for m in remaining if m&mask==m}
            front.append(mask)
            item['guarantee']=guarantee(pool.rows,pool.labels(mask),WIDTH,len(pool.population))
        else:
            active,values=pool.exclude(mask,item)
            drop={m for m in remaining if m&active==values}
            item.update(active=active,values=values)
        assert mask in drop
        remaining-=drop
        proof.append(dict(mask=mask,count=len(drop),**item))
        print(kind,mask,item['method'],item['proved'],len(drop),len(remaining),
              file=sys.stderr,flush=True)
    assert all((m&n)!=m for m in front for n in front if m!=n)
    return dict(history=proof,front=front,enumerated=1<<len(pool.choices),unresolved=len(remaining))


def objectives(pool,masks):
    # Exact pooled rewards for the two archived binary64 evaluator laws.
    targets={str(mask):pool.targets(mask) for mask in masks}
    targets['base']=pool.trees
    evaluation=[]
    for i,p in enumerate(pool.population):
        evaluation.append(score(p,{label:trees[i] for label,trees in targets.items()}))
    value={}
    details={}
    for name in targets:
        value[name]={law:g.worlds.pool([r[law,name] for r in evaluation],g.ex.ETA) for law in LAWS}
    exact={}
    for m in masks:
        delta={law:{k:value[str(m)][law][k]-value['base'][law][k]
                    for k in ('J','mean','calls','pooled_CVaR95')} for law in LAWS}
        for record in delta.values():
            assert record['mean']>=0 and record['calls']==0 and record['pooled_CVaR95']<=0
        exact[m]=min(z['J'] for z in delta.values())
        bound=pool.priority(m)/len(pool.population)
        details[str(m)]=dict(worst=float(exact[m]),continuous_lower=outward(bound),
                             delta={law:{k:float(v) for k,v in row.items()}
                                    for law,row in delta.items()})
    return exact,details


def runner():
    panel=worlds(TEST_SEED,TEST,1.)
    with load() as lib:
        rows,trees=build(lib,panel,generation((WIDTH,)),{})
        facts=expose_all(lib,panel,rows)
        pool=Collection(panel,rows,trees,facts)
        assert len(pool.choices)==9
        searches={kind:search(pool,kind) for kind in ('box','ball')}
    g.eval_init()
    keys=sorted(set(m for s in searches.values() for m in s['front']))
    exact,stats=objectives(pool,keys)
    for search_result in searches.values():
        options=search_result['front']
        search_result['best_point_pair']=max(options,key=exact.__getitem__)
        search_result['best_certificate']=max(options,key=pool.priority)
    return dict(**meta('FRONTIER.md','frontier.py','holdout.json','benchmark.py','subsets.py',
                       'subsets.json','expose.cpp','optimize.py'),
                seed=TEST_SEED,worlds=TEST,condition=1.,rows=len(rows),targets=pool.choices,
                constraints=pool.variables,searches=searches,objectives=stats)


if __name__=='__main__':
    print(json.dumps(runner(),sort_keys=True,indent=2,allow_nan=False))
