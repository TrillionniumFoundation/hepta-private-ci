"""Tighten the question to the support of the actual E6 observation protocol."""
from minimum import (np, g, N, WORLD_SEED, compiled, population, BASE, quotient, box, plan,
                     Sharper, direct_observe, physical_witness, contains, solve, meta, actor,
                     HERE, digest, json, sys, prove, quantized)
from consequences import (branch, distance, state_margin, reach, brief, score, Bound, certify)
from study import hash_plans, sha256
assert digest(HERE/'consequences.json')=='a024281a2e2337b8ed9ef94138c21e229d493ea7bfc9fd7bbb352bb96da70022'


def support(p,tree):
    chosen={}
    def walk(s):
        key=g.context.canonical(s)
        if key in chosen:
            return
        a=tree[key]
        chosen[key]=a
        if a not in g.TERMINAL:
            children=g.children(p,s,a)
            if len(children)==3 and p['failure_probability']==0:
                children=children[1:]
            for child in children:
                walk(child)
    walk(g.CTX.initial(p))
    return chosen


def lower(lib,worlds,truth,target):
    i=62
    cell=quantized(target,11)
    y=cell.mean(1)+15/32*(cell[:,1]-cell[:,0])*np.array([1,1,-1,1,1,1,-1])
    x=solve(y)
    assert physical_witness(x)
    m=actor(x)
    trees=[dict(clean=plan(p,g.BASE),other=plan(p,m)) for p in worlds]
    frozen=hash_plans(worlds,trees)
    p=worlds[i]
    path=branch(p,g.CTX.initial(p),trees[i]['clean'],m)
    a=Bound(lib,np.column_stack([truth,truth]),g.BASE,g.CTX)
    b=Bound(lib,np.column_stack([x,x]),m,g.CTX)
    assert certify(a,p,trees[i]['clean'])==(1,1) and certify(b,p,trees[i]['other'])==(1,1)
    s,other=path[-1]
    parent=trees[i]['clean'][g.context.canonical(s)]
    assert parent!=other and g.context.canonical(s) in support(p,trees[i]['clean'])
    result=dict(world=i,clean=parent,alternative=other,tick=s['tick'],
                margin=state_margin(a,p,s,parent),alternate_margin=state_margin(b,p,s,other),
                units_2m44=min(distance(cell,x),distance(cell,truth)),plans=frozen,
                changed_support=sum(support(q,t['clean'])!=support(q,t['other'])
                                    for q,t in zip(worlds,trees)))
    assert result['units_2m44']>0
    g.eval_init()
    values=[score(q,t) for q,t in zip(worlds,trees)]
    for law,model in zip(g.ex.LAWS,(g.OWN,g.NOMINAL),strict=True):
        q=reach(p,path,model)
        assert q>0
        local=brief([values[i][law,'other']])
        ref=brief([values[i][law,'clean']])
        overall=brief([v[law,'other'] for v in values])
        baseline=brief([v[law,'clean'] for v in values])
        result[law]=dict(prefix=q,world_delta={k:v-ref[k] for k,v in local.items()},
                         pooled_delta={k:v-baseline[k] for k,v in overall.items()})
    return result


def upper(lib,worlds,readings):
    cell=quantized(readings,12)
    theta=solve(cell.mean(1))
    assert physical_witness(theta) and contains(cell,direct_observe(theta))
    candidate=actor(theta)
    checker=Sharper(lib,box(cell),candidate)
    status=json.loads((HERE/'tight.json').read_bytes())['results']['b12']
    covered=int(status['full_bits'],16)
    results=[]
    counts=0
    for i,p in enumerate(worlds):
        tree=support(p,plan(p,candidate))
        assert tree==support(p,plan(p,g.BASE))
        counts+=len(tree)
        if (covered>>i)&1:
            continue
        ok=True
        for key,chosen in tree.items():
            s=json.loads(key)
            if checker.choose(p,s)!=chosen:
                item=prove(checker,p,s,chosen,cell)
                print(i,s['tick'],item,file=sys.stderr,flush=True)
                results.append(dict(world=i,choice=chosen,tick=s['tick'],
                                    state_digest=sha256(key.encode()).hexdigest(),**item))
                if not item['proved']:
                    ok=False
                    break
        if ok:
            covered|=1<<i
    return dict(parent_nodes=counts,verified=covered.bit_count(),bits=hex(covered),
                refined=results,first_stage=status['full_count'])


def study():
    worlds=population(N)
    truth=quotient(BASE['core']['raw'])
    y=direct_observe(truth)
    with compiled() as lib:
        high=upper(lib,worlds,y)
        low=lower(lib,worlds,truth,y)
    return dict(**meta('SUPPORT.md','support.py','minimum.py','witness.py','tight.py',
                       'tight.cpp','tight.json','consequences.py'),worlds=N,
                seed=WORLD_SEED,lower=low,upper=high)


if __name__=='__main__':
    print(json.dumps(study(),sort_keys=True,indent=2,allow_nan=False))
