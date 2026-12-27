"""Actual in-memory execution and failure controls after locking solutions."""
from harness import *


def restore_tables(model,canonical):
    c=deepcopy(model['core'])
    for r in c['tables']:r['matrix']=canonical[r['dt'],r['drive']].tolist()
    return dict(model,core=c)


def deviation(base,after):
    q,a=base
    t,b=after
    return dict(max_score=float(np.max(abs(q-t))),
          score_changes=int(np.sum(np.max(abs(q-t),axis=1)>1.e-10)),
          command_changes=int(np.sum(a!=b)))


def reread(blob):
    obj=codec.decode(blob)
    assert encode(obj)==blob and 'nominal_raw'not in obj
    return actor(obj)


def cache_cases(cfg,g,tables,order,B,clean):
    ref=alg.cache_reference(g)
    original=encode(cfg)
    angle=np.asarray(order)
    cases=[]
    trials=[None,((.25,-1),0,13),((.75,0),31,32),((1.5,1),9,32)]
    for trial in trials:
        bad=dict(tables)
        expected=None
        if trial is not None:
            key,i,j=trial
            a,b=sorted(map(int,angle[[i,j]]))
            p=np.arange(33);p[[a,b]]=p[[b,a]]
            bad[key]=tables[key][np.ix_(p,p)]
            expected=(key,a,b)
        correction,fixed=alg.repair_cache(bad,ref)
        assert correction==expected
        raw=encode(restore_tables(cfg,alg.canonical(bad,angle)))
        after=encode(restore_tables(cfg,alg.canonical(fixed,angle)))
        assert after==original
        prev=deviation(clean,predictions(reread(raw),B))
        cases.append(dict(problem=trial,found=correction==expected,before=prev,restored=after==original))
    invalid=[]
    for kind in ('two_tables','columns_only','two_pairs'):
        bad=dict(tables)
        p=np.arange(33);p[:2]=p[:2][::-1]
        a,b=list(tables)[:2]
        bad[a]=tables[a][np.ix_(p,p)]
        if kind=='two_tables':bad[b]=tables[b][np.ix_(p,p)]
        if kind=='columns_only':bad[a]=tables[a][:,p]
        if kind=='two_pairs':
            p[2:4]=p[2:4][::-1]
            bad[a]=tables[a][np.ix_(p,p)]
        try:alg.repair_cache(bad,ref)
        except alg.Refuse:invalid.append(kind)
    return cases,invalid


def fixtures(truth):
    role=truth['route']
    slots=np.argsort(truth['bus'])
    sign=truth['sign']
    yield 'intact',(0,0),role,sign
    for name,i,j in [('charges',3,8),('delay',15,19),('active',43,73),('alias11',56,57),('reset',74,75),
                     ('bank',77,80),('mixed',7,65)]:
        yield name,tuple(sorted(map(int,slots[[i,j]]))),role,sign
    for name,a,b in [('wait_read',0,1),('read_repair',1,2),('repair_belief',2,3)]:
        v=role.copy();v[[a,b]]=v[[b,a]]
        yield name,(0,0),v,sign
    yield 'polarity',(0,0),role,-sign
    yield 'combined',tuple(sorted(map(int,slots[[0,84]]))),role[::-1],-sign


def same(a,b):
    return a[0]==b[0]and np.array_equal(a[1],b[1])and a[2]==b[2]


def trials(cfg,tensors,truth,slots,T,query,reference_bus,library,tail,exact,B,base):
    rows={}
    restored_cfg=restore_tables(cfg,T)
    signed=observed_cfg(cfg,truth,(0,0),truth['route'],truth['sign'])
    clean=encode(signed)
    for label,pair,role,sign in fixtures(truth):
        live=observed_cfg(cfg,truth,pair,role,sign)
        raw=encode(live)
        current=reread(raw)
        bus,m,bit=record(current,query,truth['bus'])
        assert np.array_equal(bus,reference_bus)
        info=alg.diagnose(library,tail,m,bit)
        brief=np.rint(alg.energy(m)*(1<<24)).astype(np.int64)
        try:short=alg.compact(exact,tail,brief,bit)
        except alg.Refuse:short=None
        target=(pair,role,sign)
        assert same(info,target)
        if short is not None:assert same(short,target)
        # Reconstruct the actual effective actor in standard format, without a healthy model.
        now=alg.rewire(tensors,slots,info[1],info[2],info[0])
        assert encode(dict(restored_cfg,network=now))==raw
        # No declared output contract. Only the bridge may be corrected.
        untied=alg.rewire(tensors,slots,info[1],info[2])
        model=encode(dict(restored_cfg,network=untied))
        # Optional named control. Here the reference name map is explicitly supplied.
        named=alg.rewire(tensors,slots,truth['route'],truth['sign'])
        after=encode(dict(restored_cfg,network=named))
        assert after==clean
        prior=deviation(base,predictions(current,B))
        without=deviation(base,predictions(reread(model),B))
        oracle=deviation(base,predictions(reread(after),B))
        assert not oracle['score_changes'] and not oracle['command_changes']
        # Simulated discard. No local production model, registry or service is switched.
        assert encode(reread(raw).artifact)==raw
        rows[label]=dict(compact=short is not None,exact_effective=True,
                identity_bridge=info[0]==(0,0),before=prior,blind=without,
                declared=oracle,original_retained=True)
    return rows,sha256(clean).hexdigest()


def unexpected(cfg,tensors,truth,query,library,tail,exact):
    bad=deepcopy(cfg)
    w=np.array(bad['network']['w1']);w[:,[5,62]]=w[:,[62,5]]
    bad['network']['w1']=w.tolist()
    pair=tuple(sorted(np.argsort(truth['bus'])[[3,8]]))
    raw=observed_cfg(bad,truth,pair,truth['route'],truth['sign'])
    b,m,bit=record(reread(encode(raw)),query,truth['bus'])
    brief=np.rint(alg.energy(m)*(1<<24)).astype(np.int64)
    out=[]
    for name,call in [('full',lambda:alg.diagnose(library,tail,m,bit)),
                      ('scalar',lambda:alg.compact(exact,tail,brief,bit))]:
        try:call()
        except alg.Refuse:out.append(name)
    return out
