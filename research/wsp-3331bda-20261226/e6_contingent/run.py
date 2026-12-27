"""Pin, plan, bind and only then evaluate the E6 contingent policies."""
from planning import (HERE,ROOT,sys,np,tag,serial,panels,worker,SEED,N,UNIT,ARMS,
                      Counter,R,stamp)
from task import PINS,E6,digest,json,context,codec,MODEL,channel
from concurrent.futures import ProcessPoolExecutor
import scipy,time

FILES=('PROTOCOL.md','contingent.py','planning.py','run.py','test_contingent.py',
       '../e6_schedule/task.py','../e6_schedule/schedule_scoring.py','../e6_schedule/robust.py',
       '../e6_schedule/native.py','../e6_schedule/planner.py','../e6_dominance/scene.py',
       '../e6_dominance/bounds.py','../neuron_evidence/pinned.sha256')
TOL=1.e-10


def manifest():
    return dict(source={k:digest(HERE/k) for k in FILES},prior=PINS,model=E6,n=N,seed=SEED,
                versions=[sys.version.split()[0],np.__version__,scipy.__version__])


def record(name,obj,mode):
    data=(json.dumps(obj,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
    assert len(data)<100000
    f=HERE/name
    if mode=='verify':
        assert f.read_bytes()==data,name
    elif mode!='dev':
        with f.open('xb') as stream:
            stream.write(data)
    return tag(obj)


def seal(tasks,source,pin):
    return dict(environment=pin,panels={k:tag(rows) for k,rows in source.items()},
                actions={k:{name:tag([serial(t['plans'][name]) for t in rows]) for name in ARMS}
                         for k,rows in tasks.items()},
                evidence={k:tag([[t['proofs'],t['entries'],t['lower'],t['stats']] for t in rows])
                          for k,rows in tasks.items()})


def durations(v):
    return dict(n=len(v),seconds=sum(v)*1.e-9,median_ms=float(np.median(v))*1.e-6 if v else None)


def audit(tasks):
    c=Counter()
    examples={}
    for i,t in enumerate(tasks):
        assert t['index']==i
        c.update(t['stats'])
        for key,w in t['witness'].items():
            if key not in examples:
                examples[key]=dict(index=i,proof=t['proofs'],detail=w,
                    plans={name:serial(t['plans'][name]) for name in ('retime','fixed','box')})
    n=len(tasks)
    bounds={k:sum(t['lower'][k] for t in tasks)/(UNIT*n) for k in tasks[0]['lower']}
    optimal={}
    for k in ('fixed','box'):
        optimal[k]=dict(mean_upper=c[k+'_upper']/(UNIT*n) if not c[k+'_missing'] else None,
            max_gap=max(t['stats'][k+'_gap'] for t in tasks)/UNIT if not c[k+'_missing'] else None,
            max_components=max(len(t['plans'][k]) for t in tasks),
            max_rounds=max(t['proofs'][k]['rounds'] for t in tasks),
            max_cuts=max(t['proofs'][k]['cuts'] for t in tasks))
    times={k:durations([t['timing'][k] for t in tasks]) for k in ('prior_ns','fixed_ns','box_ns')}
    compile={}
    for m in ('direct','bp'):
        logs=[r for t in tasks for r in t['entries'][m]]
        ok=[r for r in logs if r['ok']]
        compile[m]=dict(attempts=len(logs),passed=len(ok),
            restored=sum(int(r.get('restored',False)) for r in logs),
            failure=dict(Counter(r['reason'] for r in logs if not r['ok'])),
            words=sum(r['words'] for r in ok),queries=sum(r.get('calls',0) for r in logs),
            max_norm=max((r['l2'] for r in ok),default=None),
            min_gap=min((r['gap'] for r in ok),default=None))
        costs=[w for t in tasks for w in t['timing'][m]]
        times[m]=dict(whole=durations([w for w,_ in costs]),
                      solver=durations([s for _,s in costs if s is not None]))
    return dict(counts=dict(c),lower=bounds,optimal=optimal,compilation=compile),examples,times


class Flip:
    def __init__(self,law,chance):
        self.law=law
        self.chance=chance
        self.positive=law.positive
        self.transition=law.transition
        self.initial_mass=law.initial_mass

    def emission(self,r,confusion):
        m=self.law.emission(r,confusion)
        base=np.asarray(channel(r),dtype=float)
        assert np.max(np.abs(m-base[self.positive.astype(int)]))<1.e-13
        return (1-self.chance)*m+self.chance*m[:,::-1]


def local(row):
    mean,_,_,calls,_=row[0]
    shortfall=0.
    left=.05
    for loss,p in sorted(row[1].items(),reverse=True):
        m=min(left,p)
        shortfall+=m*loss
        left-=m
        if left<=0:
            break
    assert left==0
    return mean-.01*calls-5*shortfall


def score(panel,tasks,who,damage,bt):
    from schedule_scoring import worldscores,aggregate
    q=dict(none=0.,mild=float(R),invert=1.)[damage]
    f=float(R) if damage=='mild' else 0.
    law=Flip(who,q)
    tables=[worldscores(dict(p,failure_probability=p['failure_probability']+f),law,t['plans'])
            for p,t in zip(panel,tasks,strict=True)]
    out={}
    rows={}
    individual={}
    for name in ARMS:
        items=[t[name] for t in tables]
        rows[name]=aggregate(items,bt)
        individual[name]=np.asarray([local(r) for r in items])
    for name,(z,raw,resampled) in rows.items():
        diff=z['J']-rows['e6'][0]['J']
        delta=individual[name]-individual['e6']
        report=dict(**z,dJ=diff,losses=int((delta < -TOL).sum()),
                    wins=int((delta > TOL).sum()),min_dJ=float(delta.min()),
                    mean_losses=int((raw[:,0]<rows['e6'][1][:,0]-TOL).sum()),
                    inc_calls=int((raw[:,3]>rows['e6'][1][:,3]+TOL).sum()),
                    paired95=np.quantile(resampled-rows['e6'][2],[.025,.975]).tolist())
        if damage!='invert' and name in (('box','direct','bp','retime')+
                                  (('fixed','act','strong','single','shared05','split05') if damage=='none' else ())):
            lower=np.array([t['lower'].get(name,0)/UNIT for t in tasks])
            assert np.all(delta>=lower-TOL),(name,delta.min(),np.argmin(delta-lower))
            assert diff>=lower.mean()-TOL
            assert report['inc_calls']==0
        if name in ('direct','box','fixed'):
            report['vs_single']=np.quantile(resampled-rows['single'][2],[.025,.975]).tolist()
        out[name]=report
    return out


def main(mode):
    if mode=='freeze':
        print(record('frozen.json',manifest(),mode))
        return
    dev=mode=='dev'
    env=record('frozen.json',manifest(),'dev' if dev else 'verify')
    source=panels(dev)
    tasks={}
    aggregate={}
    examples={}
    timing={}
    start=time.monotonic()
    with ProcessPoolExecutor(2) as pool:
        for k,rows in source.items():
            tasks[k]=list(pool.map(worker,enumerate(rows),chunksize=4))
            aggregate[k],examples[k],timing[k]=audit(tasks[k])
            print(k,'proposed',aggregate[k]['lower'],flush=True)
    timing['prepare_wall']=time.monotonic()-start
    lock=seal(tasks,source,env)
    pin=record('plans.json',lock,mode)
    print('plans',pin,flush=True)
    witness=record('examples.json',examples,mode)
    from edits import OWN
    from experiment import E6 as archive
    models=dict(learned=OWN,independent=context.load_independent(codec.decode(archive)['nominal_raw'],31))
    n=len(source['iid'])
    bt=np.random.default_rng(SEED+1).multinomial(n,np.full(n,1./n),size=32 if dev else 1024).astype(float)/n
    start=time.monotonic()
    for k,panel in source.items():
        out={}
        for name,who in models.items():
            for damage in ('none','mild')+(('invert',) if name=='independent' else ()):
                key=name+'_'+damage
                out[key]=score(panel,tasks[k],who,damage,bt)
                print(k,key,out[key]['box']['dJ'],out[key]['direct']['losses'],flush=True)
        aggregate[k]['scores']=out
    assert lock==seal(tasks,source,env)
    report=record('results.json',dict(plan=pin,witness=witness,n=n,panels=aggregate),mode)
    timing['score_wall']=time.monotonic()-start
    if mode=='run':
        record('timing.json',dict(results=report,timing=timing),mode)
    print(mode,report,flush=True)


if __name__=='__main__':
    assert sys.argv[1:] in (['dev'],['freeze'],['run'],['verify'])
    main(sys.argv[1])
