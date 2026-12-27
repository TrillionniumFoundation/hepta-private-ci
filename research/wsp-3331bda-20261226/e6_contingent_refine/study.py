"""Public new schedules. Plan and verify every arm before evaluation."""
from prior import (HERE,sys,addition,pins,np,F,tag,digest,serial,singleton,json,
                   worlds,orbit,certify,ProcessPoolExecutor)
sys.path.insert(0,str(HERE))
from capsule import verify,parent_unchanged
from joint import build,WIDE,SMALL
from bp import propose
from tariffs import guaranteed,observed
from time import process_time_ns as clock
from collections import Counter

SEED=2012168953
N=512
NAMES=('direct','fixed','carry','first')
GZIP=('direct','carry')
METHODS=NAMES+tuple(n+'_gzip' for n in GZIP)
ARMS=('e6','retime','small','wide','chosen')+METHODS
FILES=('PROTOCOL.md','prior.py','prior.json','bp.py','capsule.py','diagnose.py','failure.json',
       'recover.py','recovery.json','joint.py','tariffs.py','study.py','test_refine.py')
UNIT=10**13


def versions():
    return dict(n=N,seed=SEED,prior=tag(pins()),files={k:digest(HERE/k) for k in FILES})


def record(filename,obj,mode):
    raw=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    assert len(raw)<85000,(filename,len(raw))
    path=HERE/filename
    if mode=='verify':
        assert path.read_bytes()==raw,filename
    elif mode!='dev':
        with path.open('xb') as out:
            out.write(raw)
    return tag(obj)


def panels(dev):
    base=worlds.sample(123151 if dev else SEED,24 if dev else N,'refinement')
    signature=lambda v:{tag({k:p[k] for k in worlds.DOMAIN}) for p in v}
    keys=signature(base)
    assert len(keys)==len(base)
    if not dev:
        for key,n in ((123151,60),(2012168853,512),(2012168753,512),(64903751821,2048),(773019152,2048)):
            assert not keys&signature(worlds.sample(key,n,'check'))
    return {label:[next(orbit(p,stress)) for p in base]
            for label,stress in (('iid',False),('stress',True))}


def compile_group(i,p,original,batch):
    logs=[]
    passes={m:True for m in METHODS}
    seq=NAMES[i%4:]+NAMES[:i%4]
    times=Counter()
    for w,tree in batch:
        if tree==original:
            continue
        item=dict(weight=str(w),tree=tag(serial(singleton(tree))),training={},receipt={})
        for method in seq:
            tick=clock()
            d,info=propose(p,tree,method)
            times['fit_'+method]+=clock()-tick
            item['training'][method]=info
            modes=[method,method+'_gzip'] if method in GZIP else [method]
            for key in modes[::1 if i%2 else -1]:
                tick=clock()
                if d is None:
                    ok,receipt=False,dict(reason=info['reason'])
                else:
                    ok,receipt=(verify if key==method else certify)(p,tree,d)
                passes[key]&=ok
                item['receipt'][key]=dict(ok=ok,**receipt)
                times['check_'+key]+=clock()-tick
            if method in GZIP:
                a,b=[item['receipt'][k] for k in modes]
                assert all(a.get(k)==b.get(k) for k in ('ok','reason','gap','l2','words','nodes'))
        logs.append(item)
    chosen={}
    for method in METHODS:
        tick=clock()
        chosen[method]=batch if passes[method] else singleton(original)
        times['check_'+method]+=clock()-tick
    return chosen,passes,logs,times


def worker(task):
    i,p=task
    tic=clock()
    old,plans,values,origin=build(p)
    elapsed=clock()-tic
    more,accepted,logs,timing=compile_group(i,p,old,plans['chosen'])
    timing['search']=elapsed
    plans.update(more)
    assert set(plans)==set(ARMS)
    for method in METHODS:
        values[method]=values['chosen'] if accepted[method] else F(0)
    bounds={k:int(q*UNIT//1) for k,q in values.items()}
    return dict(index=i,plans=plans,origin=origin,receipts=logs,ok=accepted,
                bounds=bounds,timing=timing,exact={k:str(q) for k,q in values.items()})


def seal(env,source,tasks):
    return dict(environment=env,panels={k:tag(v) for k,v in source.items()},
                actions={k:{a:tag([serial(t['plans'][a]) for t in group]) for a in ARMS}
                          for k,group in tasks.items()},
                proofs={k:tag([[t['origin'],t['exact'],t['receipts'],t['ok']] for t in group])
                        for k,group in tasks.items()})


def summarize(tasks):
    n=len(tasks)
    logs=[z for row in tasks for z in row['receipts']]
    counts=Counter(t['origin']['which'] for t in tasks)
    facts=dict(choices=counts,negative_small=sum(t['bounds']['small']<0 for t in tasks),
        chosen_changed=sum(t['plans']['chosen']!=t['plans']['e6'] for t in tasks),
        wide_changed=sum(t['plans']['wide']!=t['plans']['e6'] for t in tasks),
        wide_stricter=sum(F(t['exact']['wide'])>F(t['origin']['wide_vs_B']) for t in tasks),
        wide_vs_B=float(sum(F(t['origin']['wide_vs_B']) for t in tasks)/n),
        lower={k:sum(t['bounds'][k] for t in tasks)/(UNIT*n) for k in ARMS},
        max_support=max(len(t['plans']['chosen']) for t in tasks),targets=len(logs))
    methods={}
    for m in NAMES:
        fit=[z['training'][m] for z in logs]
        receipts=[z['receipt'][m] for z in logs]
        ok=[z for z in receipts if z['ok']]
        calls=[t.get('calls',0) for t in fit]
        assert all(q<=2048 for q in calls)
        methods[m]=dict(passed=len(ok),failed=Counter(z['reason'] for z in receipts if not z['ok']),
            rolled_back=sum(not t['ok'][m] for t in tasks),
            calls=sum(calls),median_calls=float(np.median(calls)),max_calls=max(calls),
            early=sum(z.get('first') is not None for z in fit),
            max_l2=max(z['l2'] for z in ok),median_l2=float(np.median([z['l2'] for z in ok])),
            min_margin=min(z['gap'] for z in ok),max_surrogate=max(z['cost'] for z in fit if 'cost' in z))
    return dict(facts=facts,training=methods)


def ledger(cold_ns,tasks):
    cols=['search']+['fit_'+m for m in NAMES]+['check_'+m for m in METHODS]
    return dict(columns=cols,shared_anchor_ns=cold_ns,
                samples=[[row['timing'][key] for key in cols] for row in tasks])


def prices(meter,tasks,tables,reference):
    n=len(tasks)
    cold=(meter['shared_anchor_ns']+n-1)//n
    units=[dict(zip(meter['columns'],sample,strict=True)) for sample in meter['samples']]
    assert len(units)==n
    results={}
    for m in METHODS:
        fit='fit_'+m.split('_')[0]
        check='check_'+m
        total=[z['search']+z[fit]+z[check]+cold for z in units]
        gains=[F(t['bounds'][m],UNIT) for t in tasks]
        bound=guaranteed(total,gains)
        paid=observed(total,[a[m] for a in tables],reference)
        assert paid['gain']>=bound['gain_floor']-1.e-10
        assert paid['inside']>=bound['inside']-1.e-8
        results[m]=dict(seconds=sum(total)*1.e-9,
                        search_s=sum(z['search'] for z in units)*1.e-9,
                        fit_s=sum(z[fit] for z in units)*1.e-9,
                        verification_s=sum(z[check] for z in units)*1.e-9,
                        rejected_s=sum(q for q,t in zip(total,tasks) if not t['ok'][m])*1.e-9,
                        bound=bound,observed=paid)
    return results


def score(panel,tasks,model,damage,boot,meter=None):
    from schedule_scoring import worldscores,aggregate
    r=dict(clean=0.,mild=float(SMALL),wide=float(WIDE),reverse=1.)[damage]
    f=0 if damage=='reverse' else r
    law=addition.Flip(model,r)
    items=[worldscores(dict(p,failure_probability=p['failure_probability']+f),law,row['plans'])
           for p,row in zip(panel,tasks,strict=True)]
    data={}
    single={}
    for k in ARMS:
        group=[t[k] for t in items]
        data[k]=aggregate(group,boot)
        single[k]=np.asarray([addition.local(x) for x in group])
    out={}
    base=data['e6'][0]['J']
    for k in ARMS:
        stats,v,resampled=data[k]
        diff=stats['J']-base
        delta=single[k]-single['e6']
        assert np.max(v[:,1:2]-data['e6'][1][:,1:2])<1.e-10
        assert np.max(v[:,3:]-data['e6'][1][:,3:])<1.e-10
        if damage!='reverse':
            bound=np.asarray([r['bounds'][k] for r in tasks])/UNIT
            assert np.all(delta>=bound-1.e-10) and diff>=bound.mean()-1.e-10
            if k!='small' or damage!='wide':
                assert delta.min()>=-1.e-10
        out[k]=dict(**stats,dJ=diff,losses=int((delta< -1.e-10).sum()),min_dJ=float(delta.min()),
                    paired95=np.quantile(resampled-data['e6'][2],[.025,.975]).tolist())
    bill=prices(meter,tasks,items,base) if meter else None
    return out,bill


def main(mode):
    if mode=='freeze':
        print(record('frozen.json',versions(),mode))
        return
    dev=mode=='dev'
    env=record('frozen.json',versions(),'dev' if dev else 'verify')
    src=panels(dev)
    tasks={}
    data={}
    bills={}
    meters={}
    with ProcessPoolExecutor(2) as pool:
        for k,panel in src.items():
            tic=clock()
            parent_unchanged()
            cold=clock()-tic
            tasks[k]=list(pool.map(worker,enumerate(panel),chunksize=4))
            tic=clock()
            parent_unchanged()
            cold+=clock()-tic
            meters[k]=ledger(cold,tasks[k])
            data[k]=summarize(tasks[k])
            print('finished',k,data[k]['facts'],flush=True)
    frozen=seal(env,src,tasks)
    pin=record('plans.json',frozen,mode)
    for k in src:
        dest='meter_'+k+'.json'
        if mode=='verify':
            meters[k]=json.loads((HERE/dest).read_text())
        bills[k]=dict(meter=record(dest,meters[k],mode))
    print('plans',pin,flush=True)
    from edits import OWN
    from experiment import E6 as archive
    models=dict(learned=OWN,independent=addition.context.load_independent(addition.codec.decode(archive)['nominal_raw'],31))
    n=len(src['iid'])
    boot=np.random.default_rng(SEED+1).multinomial(n,np.full(n,1./n),
                             size=32 if dev else 1024).astype(float)/n
    for k,panel in src.items():
        scores={}
        for name,model in models.items():
            for damage in ('clean','mild','wide')+(('reverse',) if name=='independent' else ()):
                price=meters[k] if (name,damage)==('independent','clean') else None
                entry,paid=score(panel,tasks[k],model,damage,boot,price)
                scores[name+'_'+damage]=entry
                if paid is not None:
                    bills[k]['rates']=paid
                print(k,name,damage,entry['chosen']['dJ'],entry['first']['losses'],flush=True)
        data[k]['scores']=scores
    assert frozen==seal(env,src,tasks)
    r=record('results.json',dict(plan=pin,n=n,results=data),mode)
    q=record('pricing.json',dict(results=r,pricing=bills),mode)
    print(mode,r,q,flush=True)


if __name__=='__main__':
    assert sys.argv[1:] in (['dev'],['freeze'],['run'],['verify'])
    main(sys.argv[1])
