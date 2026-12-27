"""Show two strict interior counterexamples and the policy cost of deferral."""
from study import (np,g, HERE,N,WORLD_SEED,BASE,DRAFT,json,meta,score,sha256,population,
                   plan,certify,hash_plans,Bound,actor,quotient,direct_observe,solve,physical_witness)
from ranges import S,UNIT,C,quantized,digest
from tight import compiled
from witness import alternatives,branch

assert digest(HERE/'minimum.json')=='6b19afb309cbad38a65db83cfebc5fbd141ec51ec7cb97c92f25bc587c7bc06e'


def distance(cell,x):
    values=direct_observe(x)
    margins=[min(v.lo-C(float(l)).hi,C(float(h)).lo-v.hi)
             for (l,h),v in zip(cell,values,strict=True)]
    assert min(margins)>0
    return min(margins)*(1<<44)//UNIT


def state_margin(cert,p,s,expected):
    values=cert.enclose(p,s)
    actions=g.CTX.legal(p,s)
    gap=int(values[expected,0])-max(int(values[k,1]) for k in np.flatnonzero(actions) if k!=expected)
    assert gap>0
    return gap/S


def reach(p,path,law):
    oracle=g.CTX.Oracle(p,law,BASE['confusion'])
    prob=g.F(1)
    for (s,move),(t,_) in zip(path,path[1:]):
        nxt=g.children(p,s,move)
        j=nxt.index(t)
        if len(nxt)==3:
            k=s['tick']
            v=oracle.belief(s)@oracle.transitions[k]@oracle.emissions[k]
            f=p['failure_probability']
            raw=[g.F(f)]+[g.F(float((1-f)*z)) for z in v]
            prob*=raw[j]/sum(raw)
    return float(prob)


def brief(row):
    m=g.worlds.pool(row,g.ex.ETA)
    return {k:float(m[k]) for k in ('J','mean','pooled_CVaR95','calls')}


def run():
    worlds=population(N)
    truth=quotient(BASE['core']['raw'])
    target=direct_observe(truth)
    operators={'clean':g.BASE,'fault':actor(DRAFT)}
    experiments={}
    for depth,idx,direction in ((10,61,1),(12,88,3)):
        cell=quantized(target,depth)
        x=solve(dict(alternatives(cell))[direction])
        assert physical_witness(x) and physical_witness(truth)
        name='b'+str(depth)
        operators[name]=actor(x)
        experiments[name]=(x,idx,direction,cell)
    trees=[{k:plan(p,a) for k,a in operators.items()} for p in worlds]
    frozen=hash_plans(worlds,trees)
    results={}
    history={}
    with compiled(trap=True) as lib:
        reference=Bound(lib,np.column_stack([truth,truth]),g.BASE,g.CTX)
        assert all(certify(reference,p,t['clean'])==(1,1) for p,t in zip(worlds,trees))
        for name,(x,i,direction,cell) in experiments.items():
            p=worlds[i]
            verifier=Bound(lib,np.column_stack([x,x]),operators[name],g.CTX)
            assert all(certify(verifier,w,t[name])==(1,1) for w,t in zip(worlds,trees))
            path=branch(p,g.CTX.initial(p),trees[i]['clean'],operators[name])
            state,other=path[-1]
            original=trees[i]['clean'][g.context.canonical(state)]
            assert original!=other
            history[name]=path
            results[name]=dict(world=i,direction=direction,tick=state['tick'],clean=original,alternative=other,
                checked=verifier.checks,changed=sum(t[name]!=t['clean'] for t in trees),
                lower_margin=state_margin(reference,p,state,original),
                alternate_lower_margin=state_margin(verifier,p,state,other),
                strict_interior_units_2m44=min(distance(cell,truth),distance(cell,x)))
            assert results[name]['strict_interior_units_2m44']>0
    g.eval_init()
    values=[score(p,t) for p,t in zip(worlds,trees)]
    assert frozen==hash_plans(worlds,trees)
    for name,(_,i,_,_) in experiments.items():
        for law,model in zip(g.ex.LAWS,(g.OWN,g.NOMINAL),strict=True):
            q=reach(worlds[i],history[name],model)
            local=brief([values[i][law,name]])
            ref=brief([values[i][law,'clean']])
            overall=brief([v[law,name] for v in values])
            baseline=brief([v[law,'clean'] for v in values])
            results[name][law]=dict(prefix=q,world_delta={k:v-ref[k] for k,v in local.items()},
                                    pooled_delta={k:v-baseline[k] for k,v in overall.items()})
    tight=json.loads((HERE/'tight.json').read_bytes())['results']
    minimum=json.loads((HERE/'minimum.json').read_bytes())['results']
    deferred={}
    for name,row in tight.items():
        bits=int(row['full_bits'],16)
        if name in ('b13','n32'):
            bits=int(minimum[name]['bits'],16)
        selected=['clean' if (bits>>i)&1 else 'fault' for i in range(N)]
        out=dict(accepted=bits.bit_count(),changed=sum(t[k]!=t['clean'] for k,t in zip(selected,trees)))
        for law in g.ex.LAWS:
            out[law]=brief([v[law,k] for v,k in zip(values,selected)])
        deferred[name]=out
    return dict(**meta('witness.py','tight.py','tight.cpp','tight.json','minimum.json','CONSEQUENCES.md',
                       'consequences.py'),worlds=N,seed=WORLD_SEED,plans=frozen,
                checked_clean=reference.checks,counterexamples=results,deferred=deferred)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
