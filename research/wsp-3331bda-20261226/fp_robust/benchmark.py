"""Development panels, exact finite-law comparisons and static checkpoint certificates."""
from core import (np,F,g,BASE,LAWS,S,WIDTH,KEY,targets,flip,score,Counter,deepcopy,
                  hash_trees,worlds,FIT,FIT_SEED,LAM,MIN_GAP,LEVELS,BALLOT,measurements,
                  compiled,edit,plan,meta,json,sys,build,generation,quotient,Bound,distinct)
from optimize import compare
from dataclasses import replace

DYNAMIC={'base':None,'learned_only':(10,LAWS[:1]),'robust':(10,LAWS),'both_exact':(99,LAWS)}
METHODS=('direct','gradient')
METRICS=('mean','calls','pooled_CVaR95','J')


def outward(x,lower=True):
    n=10**13
    return float(F((x*n)//1 if lower else -((-x*n)//1),n))


def guarantee(rows,ids,b,world_count):
    values=[]
    gains=[F(0),F(0)]
    radius=F(1)
    weakest=None
    for j in ids:
        r=rows[j]
        assert r.allowed(b)
        score_min=min(r.margins(b))
        for k,m in enumerate(r.margins(b)):
            gains[k]+=2*r.weight*m/S
        amount=r.lower(b)
        assert amount>0
        values.append(amount)
        # Oscillation of (2Y-1)L(X) at most 2 product(max emission).
        likelihood=F(1)
        for pair in measurements(json.loads(r.key),BASE['confusion']):
            likelihood*=F(int(np.max(pair[:,1])),S)
        cert=F(score_min,2*S)/likelihood
        if cert<radius:
            radius=cert
            weakest=j
    return dict(changes=len(ids),worlds=len(set(rows[i].world for i in ids)),
                per_law_lower={law:outward(v/world_count) for law,v in zip(LAWS,gains,strict=True)},
                mixture_lower=outward(sum(values,F(0))/world_count),
                latent_tv_strict=outward(radius) if ids else None,weakest=weakest)


def observability(rows,n):
    result={}
    for b in LEVELS:
        counts=Counter()
        for row in rows:
            if row.original not in (4,5) or not row.weight:
                continue
            signs=[]
            for law in LAWS:
                lo,hi=map(int,row.evidence[law,b][0])
                low,high=(-hi,-lo) if row.sign>0 else (lo,hi)
                signs.append('+' if low>0 else '-' if high<0 else '?')
            counts[''.join(signs)]+=1
        chosen=targets(rows,b)
        assert counts['++']==len(chosen)
        result[str(b)]=dict(signs=dict(counts),**guarantee(rows,chosen,b,n))
    return result


def ordinary(panel,rows,clean):
    result={}
    for name,rule in DYNAMIC.items():
        ids=targets(rows,*rule) if rule else []
        result[name]=flip(clean,rows,ids)
    return result


def fixed_margin(lib,panel,model,trees,receipt=None):
    x=quotient(BASE['core']['raw'])
    check=Bound(lib,np.stack([x,x],1),model,g.CTX)
    min_gap=10*S
    for p,t in zip(panel,trees,strict=True):
        for key,a in t.items():
            s=json.loads(key)
            bounds=check.enclose(p,s)
            if bounds is None:
                return None
            gap=int(bounds[a,0])-max(int(bounds[i,1]) for i,l in enumerate(g.CTX.legal(p,s))
                                     if l and i!=a)
            min_gap=min(min_gap,gap)
    if min_gap<=0:
        return None
    radius=min(F(min_gap,8*S),F(1,4096))
    norm2=F(0) if receipt is None else F(*receipt['l2sq'])
    while norm2>(BALLOT-radius)**2:
        radius/=2
        if radius<F(1,1<<60):
            return None
    assert 7*radius<F(min_gap,S)
    return dict(nodes=check.checks,gap_units=min_gap,ball=outward(radius),unit=1/S)


def fit(lib,panel,rows,clean,sizes):
    ids,model=compare(rows)
    goal=flip(clean,rows,ids)
    proof=guarantee(rows,ids,WIDTH,len(panel))
    model.update(changed_rows=ids,certificate=proof)
    actions={}
    start=0
    subsets=[]
    for size in sizes:
        indices=[j for j in ids if start<=rows[j].world<start+size]
        subsets.append(guarantee(rows,indices,WIDTH,size))
        start+=size
    model['subsets']=subsets
    for key in METHODS:
        arm=model[key]
        a,receipt=edit(np.array(arm['delta']))
        observed=[plan(p,a) for p in panel]
        exact=fixed_margin(lib,panel,a,observed,receipt)
        accepted=bool(ids and arm['margin']>=MIN_GAP and exact and observed==goal)
        arm.update(receipt=receipt,proof=exact,matching=(observed==goal),accepted=accepted)
        actions[key]=observed if accepted else clean
        arm['executed_digest']=hash_trees(panel,actions[key])
    return actions,model


def strict_order(before,after):
    # Distributional first-order dominance, calls and mean. Exact dyadic contract.
    x=before['payoff']
    y=after['payoff']
    step=F(0)
    good=True
    for k in sorted(x.keys()|y.keys()):
        step+=y.get(k,0)-x.get(k,0)
        good&=step<=0
    assert not step
    delta=sum((v*p for v,p in y.items()),F(0))-sum((v*p for v,p in x.items()),F(0))
    return dict(FOSD=bool(good),delta=delta,more=after['calls']>before['calls'])


def metrics(panel,plans):
    n=len(panel)
    names=tuple(plans)
    table=[dict(zip(names,t,strict=True)) for t in zip(*plans.values(),strict=True)]
    before=hash_trees(panel,table)
    values=[score(p,t) for p,t in zip(panel,table,strict=True)]
    assert before==hash_trees(panel,table)
    info={}
    for law in LAWS:
        raw=[row[law,'base'] for row in values]
        base=g.worlds.pool(raw,g.ex.ETA)
        record={}
        for name in names:
            block=[r[law,name] for r in values]
            item=g.worlds.pool(block,g.ex.ETA)
            changed=[strict_order(u,v) for u,v in zip(raw,block,strict=True)]
            assert sum(r['delta'] for r in changed)/n==item['mean']-base['mean']
            record[name]=dict(metrics={k:float(item[k]) for k in METRICS},
                              delta={k:float(item[k]-base[k]) for k in METRICS},
                              lower_mean=sum(row['delta']<0 for row in changed),
                              higher_mean=sum(row['delta']>0 for row in changed),
                              more_calls=sum(row['more'] for row in changed),
                              FOSD_fail=sum(not row['FOSD'] for row in changed))
        info[law]=record
    return dict(worlds=n,plan_digest=before,laws=info)


def benchmark():
    bank=generation()
    cache={}
    blocks=[]
    records={}
    with compiled() as lib:
        for level in LAM:
            panel=worlds(FIT_SEED,FIT,level)
            if level==1.:
                assert len(distinct(panel))==FIT
            rows,trees=build(lib,panel,bank,cache)
            margin=fixed_margin(lib,panel,g.BASE,trees)
            assert margin
            actions=ordinary(panel,rows,trees)
            solutions,optimization=fit(lib,panel,rows,trees,[FIT])
            actions.update(solutions)
            records[str(level)]=dict(rows=len(rows),base_margin=margin,
                            positive_terminals=sum(r.original>3 and bool(r.weight) for r in rows),
                            observability=observability(rows,FIT),fit=optimization)
            print('static',level,optimization['chosen'],optimization['target'],
                  flush=True,file=sys.stderr)
            blocks.append((panel,rows,trees,actions))
        all_worlds=[p for panel,_,_,_ in blocks for p in panel]
        all_rows=[replace(r,world=r.world+j*FIT) for j,(_,rows,_,_) in enumerate(blocks)
                  for r in rows]
        all_clean=[t for _,_,trees,_ in blocks for t in trees]
        actions,joint=fit(lib,all_worlds,all_rows,all_clean,[FIT]*len(LAM))
        for j,(_,_,_,plans) in enumerate(blocks):
            for k,v in actions.items():
                plans['shared_'+k]=v[FIT*j:FIT*(j+1)]
    g.eval_init()
    for level,(panel,rows,trees,plans) in zip(LAM,blocks,strict=True):
        item=records[str(level)]
        result=metrics(panel,plans)
        for law in LAWS:
            for name,values in result['laws'][law].items():
                assert values['delta']['calls']==0
                if name!='learned_only':
                    assert not values['FOSD_fail'] and values['delta']['J']>=0
                if name in METHODS and item['fit'][name]['accepted']:
                    assert values['delta']['J']+1e-11>=item['fit']['certificate']['mixture_lower']
        item['score']=result
        print('scored',level,file=sys.stderr,flush=True)
    return dict(**meta('optimize.py','benchmark.py'),panels=records,joint=joint,
                fit_worlds=FIT,seed=FIT_SEED,signals=len(cache),levels=LEVELS)


if __name__=='__main__':
    print(json.dumps(benchmark(),indent=2,sort_keys=True,allow_nan=False))
