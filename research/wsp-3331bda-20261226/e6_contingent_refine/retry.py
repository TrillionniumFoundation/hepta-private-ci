"""One search, with a fresh, exact certificate for a surviving deterministic tree."""
from study import (HERE,sys,np,F,N,panels,SEED,build,tag,versions,serial,singleton,record,
                   json,clock,addition,digest,worlds,orbit,propose,verify,UNIT,WIDE,
                   ProcessPoolExecutor,parent_unchanged,Counter,guaranteed,observed)
from prior import baseline,retime
from joint import Game,Expanded,direct_bound,M
from expand import UnionKernel

SEED2=2012169053
CORE=('direct','first')
PAID=('full_direct','full_first','quick_direct','quick_first')
ARMS=('e6','full','quick','unrecovered_direct','unrecovered_first','drop')+PAID


def frozen():
    assert versions()==json.loads((HERE/'frozen.json').read_text())
    files=('RETRY.md','actual.py','inspect59.py','incident.json','obstruction.py',
           'obstruction.json','proof5.json','proof6.json','retry.py','test_retry.py')
    return dict(prior=tag(versions()),hashes={f:digest(HERE/f) for f in files},n=N,seed=SEED2)


def search(p,kind):
    if kind=='full':
        old,plans,values,_=build(p)
        return old,plans['chosen'],values['chosen']
    old=baseline(p)[0]
    b=retime(p,old)
    g=Game(p,b)
    ext=Expanded(g,True)
    a,lo,hi,_=ext.solve(UnionKernel(ext,WIDE))
    plan=ext.mixture(a,M)
    lower=direct_bound(g,old,plan,WIDE)
    assert lower>=lo
    return (old,plan,lower) if lower>0 else (old,singleton(old),F(0))


def retry(p,old,batch,accepted):
    if len(accepted)!=len(batch) or all(accepted):
        raise ValueError('use only for a failed group')
    if not any(accepted):
        return singleton(old),F(0),None
    game=Game(p,retime(p,old))
    best=F(0)
    chosen=None
    for i,(ok,(w,tree)) in enumerate(zip(accepted,batch,strict=True)):
        if ok:
            bound=direct_bound(game,old,singleton(tree),WIDE)
            if bound>best:
                chosen=i
                best=bound
    return (singleton(old) if chosen is None else singleton(batch[chosen][1])),best,chosen


def perform(p,old,batch,method):
    log=[]
    ok=[]
    for w,t in batch:
        if t==old:
            ok.append(True)
            continue
        d,meta=propose(p,t,method)
        passed,details=(verify(p,t,d) if d is not None else (False,dict(reason=meta['reason'])))
        ok.append(passed)
        log.append(dict(method=method,tree=tag(serial(singleton(t))),w=str(w),
                        training=meta,ok=passed,receipt=details))
    return ok,log


def job(a):
    i,p=a
    plans={}
    proofs={}
    lo={}
    costs={}
    counts=Counter()
    for kind in (('full','quick') if i%2 else ('quick','full')):
        tic=clock()
        old,batch,bound=search(p,kind)
        costs[kind]=clock()-tic
        plans['e6']=singleton(old)
        lo['e6']=F(0)
        plans[kind]=batch
        lo[kind]=bound
        counts[kind+'_changed']=int(batch!=plans['e6'])
        counts[kind+'_mixed']=int(len(batch)>1)
        for m in CORE[::1 if i%4<2 else -1]:
            label=kind+'_'+m
            tic=clock()
            accepted,logs=perform(p,old,batch,m)
            kept=all(accepted)
            plans[label]=batch if kept else singleton(old)
            lo[label]=bound if kept else F(0)
            costs[label]=clock()-tic
            counts[label+'_failures']=len(accepted)-sum(accepted)
            counts[label+'_rollbacks']=int(not kept)
            counts[label+'_attempts']=len(logs)
            counts[label+'_calls']=sum(v['training'].get('calls',0) for v in logs)
            proofs[label]=logs
            if kind=='quick':
                arm='unrecovered_'+m
                plans[arm]=plans[label]
                lo[arm]=lo[label]
                if not kept:
                    tic=clock()
                    plans[label],lo[label],j=retry(p,old,batch,accepted)
                    costs[label]+=clock()-tic
                    counts[label+'_recovered']=int(j is not None)
                if m=='direct':
                    if len(batch)>1:
                        pos=max(range(len(batch)),key=lambda l:batch[l][0])
                        mask=accepted[:]
                        mask[pos]=False
                        plans['drop'],lo['drop'],j=retry(p,old,batch,mask)
                        counts['drop_usable']=int(j is not None)
                        counts['drop_already_failed']=int(not accepted[pos])
                        counts['drop_held']=int(lo['drop']>=bound)
                    else:
                        plans['drop']=plans[label]
                        lo['drop']=lo[label]
    counts['different_proposal']=int(plans['full']!=plans['quick'])
    counts['different_quick_methods']=int(plans['quick_direct']!=plans['quick_first'])
    assert set(lo)==set(plans)==set(ARMS) and min(lo.values())>=0
    return dict(i=i,plans=plans,lo={k:int(x*UNIT//1) for k,x in lo.items()},proofs=proofs,
                counts=counts,costs=costs)


def incident():
    data=json.loads((HERE/'incident.json').read_text())
    i=data['i']
    p=panels(False)['iid'][i]
    old,batch,bound=search(p,'full')
    assert str(bound)==data['required']
    rows={}
    for name in ('fixed','carry','direct','first'):
        mask=[z['prior'][name]=='passed' for z in data['components']]
        target,lo,j=retry(p,old,batch,mask)
        assert j is None or F(data['components'][j]['alone'])==lo
        rows[name]=dict(chosen=j,lower=str(lo),ratio=float(lo/bound))
    z=job((i,p))
    return dict(index=i,retained=rows,quick_counters=z['counts'],guarantees=z['lo'])


def source(dev):
    rows=worlds.sample(123151 if dev else SEED2,24 if dev else N,'single-search')
    keys=lambda src:{tag({k:p[k] for k in worlds.DOMAIN}) for p in src}
    index=keys(rows)
    assert len(index)==len(rows)
    if not dev:
        for seed,n in [(SEED,N),(123151,60),(2012168853,512),(2012168753,512),(64903751821,2048)]:
            assert not keys(worlds.sample(seed,n,'exclude'))&index
    return {kind:[next(orbit(p,s)) for p in rows] for kind,s in (('iid',False),('stress',True))}


def bill(clockbook,rows,items,ref):
    out={}
    n=len(rows)
    cold=(clockbook['shared']+n-1)//n
    times=[dict(zip(clockbook['columns'],v,strict=True)) for v in clockbook['timings']]
    assert len(times)==n
    for m in PAID:
        stage=m.split('_')[0]
        duration=[q[m]+q[stage]+cold for q in times]
        b=guaranteed(duration,[F(t['lo'][m],UNIT) for t in rows])
        o=observed(duration,[x[m] for x in items],ref)
        assert o['inside']>=b['inside']-1.e-9
        out[m]=dict(budget=b,observed=o,total_s=sum(duration)/1e9,
            search_s=sum(q[stage] for q in times)/1e9,write_and_check_s=sum(q[m] for q in times)/1e9,
            rollback_s=sum(t for t,r in zip(duration,rows) if r['counts'][m+'_rollbacks'])/1e9)
    return out


def evaluate(panel,rows,law,damage,boot,book):
    from schedule_scoring import aggregate,worldscores
    r={'clean':0.,'wide':float(WIDE),'reverse':1.}[damage]
    env=addition.Flip(law,r)
    f=r if damage=='wide' else 0.
    items=[worldscores(dict(p,failure_probability=p['failure_probability']+f),env,t['plans'])
           for p,t in zip(panel,rows,strict=True)]
    est={}
    local={}
    for k in ARMS:
        group=[x[k] for x in items]
        est[k]=aggregate(group,boot)
        local[k]=np.asarray([addition.local(a) for a in group])
    base=est['e6'][0]['J']
    scores={}
    for k in ARMS:
        m,y,d=est[k]
        diff=local[k]-local['e6']
        assert (y[:,(1,3,4)]<=est['e6'][1][:,(1,3,4)]+1.e-10).all()
        if damage!='reverse':
            lo=np.asarray([t['lo'][k] for t in rows])/UNIT
            assert (diff>=lo-1.e-10).all() and m['J']-base>=lo.mean()-1.e-10
        scores[k]=dict(**m,dJ=m['J']-base,losses=int((diff< -1.e-10).sum()),worst=float(diff.min()),
            paired={ref:np.quantile(d-est[ref][2],[.025,.975]).tolist() for ref in ('e6','full_direct')})
    return scores,bill(book,rows,items,base) if book is not None else None


def main(mode):
    if mode=='incident':
        data=incident()
        print(data)
        print(record('retry_incident.json',data,
                  'verify' if (HERE/'retry_incident.json').exists() else 'run'))
        return
    if mode=='freeze':
        print(record('retry_frozen.json',frozen(),mode))
        return
    dev=mode=='dev'
    env=record('retry_frozen.json',frozen(),'dev' if dev else 'verify')
    src=source(dev)
    tasks={}
    out={}
    prices={}
    meters={}
    with ProcessPoolExecutor(2) as pool:
        for kind,panel in src.items():
            tic=clock()
            parent_unchanged()
            cold=clock()-tic
            ts=list(pool.map(job,enumerate(panel),chunksize=4))
            tic=clock()
            parent_unchanged()
            cold+=clock()-tic
            tasks[kind]=ts
            stats=Counter()
            for i,t in enumerate(ts):
                assert i==t['i']
                stats.update(t['counts'])
            out[kind]=dict(summary=stats,lower={k:sum(t['lo'][k] for t in ts)/(UNIT*len(ts)) for k in ARMS})
            columns=('full','quick')+PAID
            name='retry_meter_'+kind+'.json'
            meters[kind]=(json.loads((HERE/name).read_text()) if mode=='verify' else
                          dict(shared=cold,columns=columns,timings=[[t['costs'][k] for k in columns] for t in ts]))
            prices[kind]=dict(meter=record(name,meters[kind],mode))
            print(kind,stats,flush=True)
    def locked():
        return dict(environment=env,source={k:tag(v) for k,v in src.items()},
                    actions={k:{m:tag([serial(t['plans'][m]) for t in rows]) for m in ARMS}
                             for k,rows in tasks.items()},
                    proof={k:tag([[t['proofs'],t['lo'],t['counts']] for t in rows]) for k,rows in tasks.items()})
    lock=locked()
    pin=record('retry_plans.json',lock,mode)
    print(pin,flush=True)
    from edits import OWN
    from experiment import E6 as archive
    models=dict(learned=OWN,independent=addition.context.load_independent(addition.codec.decode(archive)['nominal_raw'],31))
    n=len(src['iid'])
    boot=np.random.default_rng(SEED2+1).multinomial(n,np.full(n,1./n),
                                              size=32 if dev else 1024).astype(float)/n
    for kind,panel in src.items():
        scores={}
        for name,model in models.items():
            for damage in ('clean','wide')+(('reverse',) if name=='independent' else ()):
                b=meters[kind] if name=='independent' and damage=='clean' else None
                scores[name+'_'+damage],paid=evaluate(panel,tasks[kind],model,damage,boot,b)
                if b is not None:
                    prices[kind]['rates']=paid
        out[kind]['scores']=scores
        print(kind,scores['independent_clean']['quick_direct']['dJ'],flush=True)
    assert locked()==lock
    result=record('retry_results.json',dict(plan=pin,results=out),mode)
    print(result,record('retry_pricing.json',dict(results=result,pricing=prices),mode))


if __name__=='__main__':
    assert sys.argv[1:] in (['incident'],['dev'],['freeze'],['run'],['verify'])
    main(sys.argv[1])
