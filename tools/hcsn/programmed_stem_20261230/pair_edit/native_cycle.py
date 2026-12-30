"""Independent dense recompile, candidate score table and HIA pass/fail cycle."""
from select_fields import *
from hia_lineage.native import Native

def replay(rows):
    h=Native()
    p=load()
    blks=frozen()
    ordered=sorted(rows,key=lambda r:sha256(b'hcsn-unlabeled-field-v1\0'+r[0].encode()).digest())
    mid=len(rows)//2
    probes=[(s,fold(t)) for _,s,t in ordered]
    targets=[predict(encode(s,p),p) for s,t in probes]
    vectors=[encode(t,p) for s,t in probes]
    scores=[predict(x,p) for x in vectors]
    first=scores.copy()
    original=tuple(vectors)
    calls=0
    pending=sorted(blks)
    steps=[]
    kept=[]
    active=p
    while pending:
        # Actually materialize every proposal through the native join, before scoring.
        ranked={}
        for name in pending:
            candidate=h.field(active,blks,[name])
            require(candidate==field(p,blks,kept+[name]))
            x=[encode(t,candidate) for s,t in probes]
            values=scores.copy()
            for i,m in enumerate(x):
                if not np.array_equal(vectors[i],m):
                    values[i]=predict(m,candidate)
                    calls+=len(m)*378
            a=compare(targets[:mid],scores[:mid],values[:mid])
            ranked[name]=a,candidate,values,x
        key=min(ranked,key=lambda k:(-ranked[k][0]['delta'],ranked[k][0]['losses'],k))
        pending.remove(key)
        train,proposed,values,matrices=ranked[key]
        audit=compare(targets[mid:],scores[mid:],values[mid:])
        joint=compare(targets,scores,values)
        blocked=sum(int(g==a>=0 and g!=b) for g,a,b in zip(targets,scores,values,strict=True))
        ok=h.accept(train['delta'],audit['delta'],blocked)
        old=digest(active)
        if ok:
            kept.append(key)
            active=proposed
            scores=values
            vectors=matrices
        steps.append(dict(candidates={k:v[0] for k,v in ranked.items()},attempt=key,accepted=ok,
               prior=old,proposed=digest(proposed),after=digest(active),confirm=audit,joint=joint,
               protected_regressions=blocked))
    main_calls=h.calls.copy()
    record=json.loads((HERE/'CHILD.json').read_bytes())
    require(kept==record['accepted'] and record['attempts']==steps)
    require(serialize(active)+b'\n'==(HERE/'CHILD_WEIGHTS.json').read_bytes())
    require(record['calls_in_sparse_trials']==calls)
    require(sum(np.array_equal(a,b) for a,b in zip(original,vectors))==record['off_domain'])
    require(compare(targets,first,scores)==record['weak_delta'])
    # Audit generational rollback through recomputation, independent of acceptance.
    path=list(kept)
    for step in reversed(steps):
        require(digest(h.field(p,blks,path))==step['after'])
        if step['accepted']:
            require(path.pop()==step['attempt'])
        require(digest(h.field(p,blks,path))==step['prior'])
    require(not path and digest(p)==record['origin'])
    return dict(primary_calls=main_calls,total_calls=h.calls,n=len(rows),trials=sum(len(s['candidates']) for s in steps),
       assignments_checked=sum(len(s['candidates']) for s in steps)*len(rows),
       hia48_initial=378*sum(len(x) for x in original)+378*sum(len(encode(a,p)) for a,_ in probes),
       hia48_trials=calls,decisions=[s['accepted'] for s in steps],child=digest(active),
       choices=kept,restored=digest(p),receipt=digest(steps),authority='DENY_ALL',executed=False)

if __name__=='__main__':
    print(json.dumps(replay(read(sys.argv[1],'inputs')),sort_keys=True,indent=1))
