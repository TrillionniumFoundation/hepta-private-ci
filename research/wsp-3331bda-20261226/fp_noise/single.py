"""One serialized candidate for the intersection of two verified policy regions."""
from phase import (np,g,N,WORLD_SEED,compiled,population,BASE,quotient,plan,direct_observe,
                   meta,HERE,digest,json,TRIALS,PAD,encode as shifted)
from narrow import encode
from study import (DRAFT,actor,solve,rebuild,gzip_bytes,hash_plans,physical_witness,contains,
                   certify,Bound,gradient,sha256,CUT,tables,peak)
from copy import deepcopy

assert digest(HERE/'phase.json')=='f92a266a5c4fb23d69a2e8702c1899b3f81d52b86bfe841744dd2dc9572643bd'


def regions():
    first=json.loads((HERE/'narrow.json').read_bytes())['results']['full']
    second=json.loads((HERE/'phase.json').read_bytes())
    a=encode(first['center_codes'],32)
    b=shifted(second['centers'])
    missing=[i for i in range(N) if not (int(first['mask'],16)>>i)&1]
    assert missing==second['subset_ids']
    assert int(second['subset_report']['mask'],16)==(1<<len(missing))-1
    assert all(r['min_gap_units_2m48']>r['twice_radius_units_2m48'] for r in (first,second))
    joined=np.column_stack([np.maximum(a[:,0],b[:,0]),np.minimum(a[:,1],b[:,1])])
    assert np.all(joined[:,0]<joined[:,1])
    return a,b,joined,missing


def stripped(source):
    template=deepcopy(source)
    for k in ('raw','tables','generators','physical'):
        del template['core'][k]
    assert set(template['core'])=={'kind','optimizer_constraint'}
    return template


def replay(template,theta):
    if not physical_witness(theta):
        raise ValueError('infeasible proposal')
    candidate=rebuild(template,theta)
    encoded=gzip_bytes(candidate)
    restored=g.codec.decode(encoded)
    assert stripped(restored)==template
    x=quotient(restored['core']['raw'])
    if not physical_witness(x):
        raise ValueError('infeasible reconstruction')
    return g.CTX.deploy['NumpyPolicy'](restored),x


def permitted(counts,region):
    if len(counts)!=7 or not all(type(k) is int and 0<=k<=TRIALS for k in counts):
        return None
    mid=np.array(counts,dtype='i8')/TRIALS
    rad=2/(1<<16)+PAD
    ci=np.stack([mid-rad,mid+rad],1)
    if np.any(region[:,0]>ci[:,0]) or np.any(region[:,1]<ci[:,1]):
        return None
    return ci


def reference_trees(template,worlds):
    a,b,_,missing=regions()
    left=replay(template,solve(a.mean(1)))[0]
    right=replay(template,solve(b.mean(1)))[0]
    return [plan(p,right if i in missing else left) for i,p in enumerate(worlds)]


def evaluate(lib,model,x,worlds,expected,joined,ci):
    observed=direct_observe(x)
    if not contains(joined,observed):
        return dict(approved=False,reason='outside_intersection')
    trees=[plan(p,model) for p in worlds]
    if trees!=expected:
        return dict(approved=False,reason='runtime_actions')
    single=Bound(lib,np.column_stack([x,x]),model,g.CTX)
    if not all(certify(single,p,t)==(1,1) for p,t in zip(worlds,trees,strict=True)):
        return dict(approved=False,reason='singleton')
    return dict(approved=True,checked=single.checks,inside_sample_interval=contains(ci,observed),
                plan=hash_plans(worlds,trees),
                candidate_sha256=sha256(g.codec.canonical(model.artifact)).hexdigest())


def run():
    a,b,joined,missing=regions()
    training=json.loads((HERE/'study.json').read_bytes())['cells']['n32']
    counts=training['counts']
    ci=permitted(counts,joined)
    assert ci is not None and contains(ci,direct_observe(quotient(BASE['core']['raw'])))
    assert permitted([0]*7,joined) is None and permitted(counts[:-1],joined) is None
    displaced=counts.copy()
    displaced[0]+=TRIALS//512
    assert permitted(displaced,joined) is None
    worlds=population(N)
    template=stripped(actor(DRAFT).artifact)
    expected=reference_trees(template,worlds)
    mid=ci.mean(1)
    proposals={'direct':solve(mid),'gradient':gradient(mid,CUT,DRAFT)[0],
               'fixed_intersection':solve(joined.mean(1)),'fault':DRAFT}
    results={}
    with compiled(trap=True) as lib:
        for name,t in proposals.items():
            candidate,x=replay(template,t)
            row=evaluate(lib,candidate,x,worlds,expected,joined,ci)
            if name in ('direct','gradient'):
                assert row['approved'] and row['inside_sample_interval']
            assert row['approved']==(name!='fault')
            row['table_error']=peak(tables(candidate.artifact)-tables(BASE))
            results[name]=row
    assert all(tree==plan(p,g.BASE) for p,tree in zip(worlds,expected,strict=True))
    return dict(**meta('SINGLE.md','single.py','narrow.py','narrow.json','phase.py',
                       'phase.json','study.json','tight.py','tight.cpp'),
                worlds=N,seed=WORLD_SEED,n=TRIALS,regions=2,second_worlds=missing,
                checked_plan=hash_plans(worlds,expected),min_width=float((joined[:,1]-joined[:,0]).min()),
                controls_rejected=['bad_shape','zero','shifted_first'],results=results,
                template_core_fields=sorted(template['core']),persisted=False)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
