"""Post-hoc stress over the union of reachable program addresses, without any QA score."""
from registry import *
from build_world import emit,run
from checks import verify,inspect,Segment,Oracle
def reachable(p,u):
    arcs=defaultdict(set)
    for t in [p,u]:
        for (a,r),vs in t.items():
            if len(vs)==1:arcs[a].add((r,vs[0]))
    pool=set()
    def walk(xs,rs):
        if len(rs)==4:return
        for r,y in arcs.get(xs[-1],()):
            if y not in xs:
                if rs:pool.add(C.query(xs[0],*rs,r))
                walk((*xs,y),(*rs,r))
    for a in list(arcs):walk((a,),())
    return sorted(pool)
def bucket(a,b,c):
    if c[0]==4:return 'conflict'
    if b[0]==4 and c[1]:return 'resolved'
    if a[1] and c[1] and a[1]!=c[1]:return 'changed'
    if not a[1] and c[1]:return 'other_path'
    if a[1] and not c[1]:return 'unsupported'
    if b[1] and not c[1]:return 'incomplete'
    return 'same'
def stress(src,deps,tmp):
    locked()
    main=read(HERE/'RESULTS.json')
    _,groups,d,p,u=extract(src)
    options=views(d,u,groups)
    exe,meta=emit(tmp,p,u,options)
    need(meta==main['meta'])
    pool=reachable(p,u)
    need(0<len(pool)<=100000)
    piles=defaultdict(list)
    with tempfile.TemporaryDirectory(dir=tmp) as td:
        ob=Oracle(d,groups,Segment(deps,Path(td)))
        for q in pool:
            key=bucket(*(inspect(q,p,u,meta['widths'],i,ob) for i in (1,2,3)))
            piles[key].append(q)
    physical=[]
    for k in ('conflict','resolved','changed','other_path','unsupported','incomplete'):
        physical.extend(piles[k][:4])
    physical+=[q for q in piles['same'] if q not in physical][:24-len(physical)]
    need(len(physical)==24)
    raw,receipt=run(tmp,exe,pool,physical)
    proof=verify(pool,physical,raw,receipt,meta,d,p,u,groups,deps,tmp)
    lookup={q:k for k,group in piles.items() for q in group}
    for i,q in enumerate(pool):
        need(lookup[q]==bucket(*(b[i] for b in raw[:3])))
    counts=dict(Counter(bucket(*(b[i] for b in raw[:3])) for i in range(len(pool))))
    controls=dict(Counter(bucket(*(r['formal'][0]['formal'][j] for r in receipt['stages'][:3])) for j in range(24)))
    out=dict(source=sha(Path(__file__).read_bytes()),primary=sig(main),inputs=sig(pool),n=len(pool),
        family=counts,stress=controls,selected=sig(physical),old_programs=True,
        numeric=[dict(Counter(z[0] for z in arm)) for arm in raw],
        evidence=sig(proof),role_replays=sum(q['role_replays'] for s in receipt['stages'] for q in s['formal']),
        authority='DENY_ALL',external_actions=0)
    target=HERE/'STRESS.json'
    if target.exists():need(target.read_bytes()==pack(out)+b'\n')
    else:put(target,out)
    print(counts,controls)
if __name__=='__main__':
    need(len(sys.argv) in (3,4))
    paths=[Path(s).resolve() for s in sys.argv[1:]]
    with tempfile.TemporaryDirectory(dir=HERE) as td:
        tmp=Path(td)
        prepare(tmp,paths[2] if len(paths)==3 else None)
        stress(paths[0],paths[1],tmp)
