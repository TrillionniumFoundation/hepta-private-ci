"""Fresh paired confirmation of new deliveries plus contingent stopping."""
from run import (HERE,sys,manifest,record,tag,serial,context,codec,digest,
                 time,np,json,Flip,local,R,TOL,durations,ProcessPoolExecutor)
from planning import (Game,worlds,orbit,baseline,retime,deterministic,Counter,plan_lp,singleton,
                      DEV,N,SEED,stamp,F,compile_all,check,to_units,UNIT)
from expand import Expanded,overspends,M

NEW=2012168853
ARMS=('e6','retime','single','box','path','free','direct','bp')


def versions():
    ref=json.loads((HERE/'frozen.json').read_text())
    assert ref==manifest()
    return dict(reference=tag(ref),new=NEW,n=N,files={k:digest(HERE/k) for k in
                ('expand.py','addition.py','test_addition.py','EXPAND.md')})


def source(dev):
    idx=lambda seq:{tag({k:p[k] for k in worlds.DOMAIN}) for p in seq}
    base=worlds.sample(DEV if dev else NEW,24 if dev else N,'additional')
    assert len(base)==len(idx(base))
    if not dev:
        for seed,n in [(SEED,N),(DEV,60),(773019152,2048),(64903751821,2048),(2012168273,1024)]:
            assert not idx(base)&idx(worlds.sample(seed,n,'check'))
    return {k:[next(orbit(p,s)) for p in base] for k,s in (('iid',False),('stress',True))}


def choose(job):
    i,p=job
    b,_,act=baseline(p)
    B=retime(p,b)
    game=Game(p,B)
    t=retime(p,act)
    _,mixed=plan_lp(p,t,Counter())
    plans=dict(e6=singleton(b),retime=singleton(B),
               single=deterministic(t) if mixed is None else mixed[0])
    c=Counter()
    lower={}
    previous=F(0)
    prev_upper=F(0)
    best=plans['retime']
    proofs={}
    entries={}
    timing={}
    witness={}
    for k in ('box','path','free'):
        start=stamp()
        g=game if k=='box' else Expanded(game,k=='path')
        a,lo,hi,report=g.solve(g.box)
        batch=g.mixture(a,M)
        timing[k]=stamp()-start
        if k=='free' and mixed is not None:
            d,x=g.as_columns(plans['single'])
            nominal=g.certify(x,d,g.nom)[0]
            assert nominal>=0
            worst,details=g.certify(x,d,g.box)
            c['prior_new']+=1
            c['prior_resource_over']+=int(any(overspends(tree,B) for w,tree in plans['single']))
            c['prior_fails_interval']+=int(worst<0)
            if worst<0:
                witness['prior']=dict(worst=str(worst),nominal=str(nominal),**details)
        if hi is not None:
            assert hi>=max(lo,previous)
            c[k+'_upper']=to_units(hi,True)
        else:
            c[k+'_missing']=1
        if lo>previous:
            best=batch
            c[k+'_accepted_over_previous']=1
            if prev_upper is not None and lo>prev_upper:
                c[k+'_certified_over_previous']=1
                if k!='box':
                    witness[k]=dict(above=str(lo-prev_upper))
            if k!='box':
                ext=sum(a[g.J:])
                c[k+'_pure_alternate']=int(ext==M)
                c[k+'_joint_with_pruning']=int(0<ext<M and any(a[:g.J]))
                c[k+'_uses_new_date']=int(any(q and tree[0].ticks[0] in g.external
                                                for q,tree in zip(a[g.J:],g.table)))
            previous=lo
        plans[k]=best
        lower[k]=to_units(previous)
        prev_upper=hi
        proofs[k]=dict(raw=str(lo),upper=str(hi),kept=str(previous),proposed=a,**report)
        if hi is not None:
            c[k+'_gap']=to_units(hi-previous,True)
        c[k+'_mixed']=int(len(best)>1)
        c[k+'_active']=int(previous>0)
        if k=='free':
            c['free_resource_over']=int(any(overspends(tree,B) for w,tree in best
                                    if tree in g.table))
    for m in ('direct','bp'):
        plans[m],ok,entries[m],timing[m]=compile_all(p,b,plans['path'],m)
        c[m+'_rollback']=int(not ok)
        lower[m]=lower['path'] if ok else 0
    c['different']=int(plans['direct']!=plans['bp'])
    for k in ARMS:
        c[k+'_changed']=int(plans[k]!=plans['e6'])
        for w,tree in plans[k]:
            assert w>0
            check(p,tree)
    return dict(index=i,proofs=proofs,stats=c,plans=plans,lower=lower,
                witness=witness,entries=entries,timing=timing)


def compact(tasks):
    c=Counter()
    n=len(tasks)
    witness={}
    cost={}
    for i,t in enumerate(tasks):
        assert t['index']==i
        c.update(t['stats'])
        for label,y in t['witness'].items():
            if label not in witness:
                witness[label]=dict(index=i,detail=y,proof=t['proofs'],
                     plans={k:serial(t['plans'][k]) for k in ('retime','single','box','path','free')})
    lo={k:sum(t['lower'][k] for t in tasks)/(UNIT*n) for k in tasks[0]['lower']}
    hi={}
    record={}
    for k in ('box','path','free'):
        hi[k]=None if c[k+'_missing'] else dict(mean=c[k+'_upper']/(UNIT*n),
                     max_gap=max(t['stats'][k+'_gap'] for t in tasks)/UNIT,
                     max_support=max(len(t['plans'][k]) for t in tasks),
                     max_rounds=max(t['proofs'][k]['rounds'] for t in tasks))
        cost[k]=durations([t['timing'][k] for t in tasks])
    for k in ('direct','bp'):
        logs=[x for t in tasks for x in t['entries'][k]]
        ok=[r for r in logs if r['ok']]
        record[k]=dict(proposed=len(logs),passed=len(ok),
            failed=Counter(x['reason'] for x in logs if not x['ok']),
            queries=sum(r.get('calls',0) for r in logs),
            actual_words=sum(r['words'] for r in ok),
            max_norm=max((r['l2'] for r in ok),default=None),min_gap=min((r['gap'] for r in ok),default=None))
        pairs=[z for t in tasks for z in t['timing'][k]]
        cost[k]=dict(total=durations([v for v,q in pairs]),solve=durations([q for v,q in pairs if q is not None]))
    return dict(counts=c,lower=lo,upper=hi,compiled=record),witness,cost


def scores(panel,rows,who,damage,bt):
    from schedule_scoring import worldscores,aggregate
    q=dict(none=0.,mild=float(R),invert=1.)[damage]
    f=float(R) if damage=='mild' else 0.
    law=Flip(who,q)
    tables=[worldscores(dict(p,failure_probability=p['failure_probability']+f),law,t['plans'])
            for p,t in zip(panel,rows,strict=True)]
    out={}
    raw={}
    values={}
    for k in ARMS:
        items=[r[k] for r in tables]
        raw[k]=aggregate(items,bt)
        values[k]=np.asarray([local(z) for z in items])
    for k,(stats,v,draw) in raw.items():
        diff=stats['J']-raw['e6'][0]['J']
        deltas=values[k]-values['e6']
        more=int((v[:,3]>raw['e6'][1][:,3]+TOL).sum())
        higher=int((v[:,1]>raw['e6'][1][:,1]+TOL).sum())
        if k not in ('single','free'):
            assert not more and not higher
        if damage!='invert' and (k!='single' or damage=='none'):
            lo=np.asarray([r['lower'].get(k,0)/UNIT for r in rows])
            assert np.all(deltas>=lo-TOL),(k,deltas.min(),lo.max())
            assert diff>=lo.mean()-TOL
        out[k]=dict(**stats,dJ=diff,losses=int((deltas< -TOL).sum()),
                    min_dJ=float(deltas.min()),extra_calls=more,higher_fee=higher,
                    paired={ref:np.quantile(draw-raw[ref][2],[.025,.975]).tolist()
                            for ref in ('e6','box','single','path')})
    return out


def confirm(mode):
    if mode=='freeze':
        print(record('expanded_frozen.json',versions(),mode))
        return
    dev=mode=='dev'
    env=record('expanded_frozen.json',versions(),'dev' if dev else 'verify')
    src=source(dev)
    tasks={}
    data={}
    examples={}
    cost={}
    tic=time.monotonic()
    with ProcessPoolExecutor(2) as pool:
        for k,panel in src.items():
            tasks[k]=list(pool.map(choose,enumerate(panel),chunksize=4))
            data[k],examples[k],cost[k]=compact(tasks[k])
            print(k,data[k]['lower'],data[k]['upper'],flush=True)
    cost['plan_wall']=time.monotonic()-tic
    def lock():
        return dict(environment=env,panels={k:tag(rows) for k,rows in src.items()},
                    actions={k:{a:tag([serial(t['plans'][a]) for t in rows]) for a in ARMS}
                             for k,rows in tasks.items()},
                    evidence={k:tag([[t['proofs'],t['entries'],t['lower'],t['stats']] for t in rows])
                              for k,rows in tasks.items()})
    frozen=lock()
    pin=record('expanded_plans.json',frozen,mode)
    wit=record('expanded_examples.json',examples,mode)
    print('plans',pin,flush=True)
    from edits import OWN
    from experiment import E6 as archive
    models=dict(learned=OWN,independent=context.load_independent(codec.decode(archive)['nominal_raw'],31))
    n=len(src['iid'])
    bt=np.random.default_rng(NEW+1).multinomial(n,np.full(n,1./n),size=32 if dev else 1024).astype(float)/n
    tic=time.monotonic()
    for k,panel in src.items():
        result={}
        for name,who in models.items():
            for damage in ('none','mild')+(('invert',) if name=='independent' else ()):
                key=name+'_'+damage
                result[key]=scores(panel,tasks[k],who,damage,bt)
                print(k,key,result[key]['path']['dJ'],result[key]['free']['dJ'],flush=True)
        data[k]['scores']=result
    assert lock()==frozen
    pin2=record('expanded_results.json',dict(plan=pin,witness=wit,n=n,panels=data),mode)
    cost['score_wall']=time.monotonic()-tic
    if mode=='run':
        record('expanded_timing.json',dict(results=pin2,timing=cost),mode)
    print(mode,pin2)


if __name__=='__main__':
    assert sys.argv[1:] in (['dev'],['freeze'],['run'],['verify'])
    confirm(sys.argv[1])
