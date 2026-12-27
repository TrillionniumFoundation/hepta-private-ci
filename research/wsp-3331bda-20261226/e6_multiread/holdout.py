"""Fresh actuator validation after resolving the development misses."""
from reduced import (worlds,HERE,plan,np,json,sys,tag,serial,Counter,
                     digest,exposures,enumerate_tapes,F)
from dispatch import compile_schedule
from task import context,codec,present
from schedule_scoring import worldscores,aggregate
from concurrent.futures import ProcessPoolExecutor
from misses import fixed

N=384
SEED=2406738117


def pins():
    return {**fixed['hashes'](),**{k:digest(HERE/k) for k in (
        'HOLDOUT.md','rescue.py','misses.py','dispatch.py','holdout.py')}}


def example(p):
    arms,_=plan(p)
    c=Counter()
    c['changed']=int(arms['one']!=arms['reduced'])
    c['random']=int(len(arms['one'])>1)
    for (w,x),(v,y) in zip(arms['one'],arms['reduced'],strict=True):
        assert w==v and enumerate_tapes(p,x,y)[0]>=0
    trace=[]
    for method in ('direct','gradient'):
        job,logs=compile_schedule(p,arms,method)
        c[method+'_'+job.fallback]+=1
        c[method+'_n']+=len(logs)
        c[method+'_second']+=sum(r['extended'] for r in logs)
        c[method+'_joint']+=sum('expanded' in r for r in logs)
        c[method+'_new']+=int(job.fallback=='reduced' and c['changed'])
        arms[method]=arms[job.fallback]
        if len(job.choices)==1:
            actor=job.activate(p)
            assert exposures(p,present(p,actor))==exposures(p,arms[method][0][1])
        assert job.receipt==tag(serial(arms[method]))
        trace.append(logs)
    return arms,c,tag([p,{k:serial(v) for k,v in arms.items()},trace])


def evaluate(rows,law,tasks):
    tables=[worldscores(p,law,arms) for p,arms in zip(rows,tasks,strict=True)]
    summary={}
    previous,data,_=aggregate([r['one'] for r in tables],None)
    for k in ('reduced','direct','gradient'):
        values,x,_=aggregate([r[k] for r in tables],None)
        summary[k]=dict(J=values['J'],delta={j:v-previous[j] for j,v in values.items()},
                        mean_drop=int(np.sum(x[:,0]<data[:,0]-1.e-11)))
    return summary


def run():
    pre=pins()
    assert pre==json.loads((HERE/'holdout_pins.json').read_bytes())
    base=worlds.sample(SEED,N,'reduced-check')
    def identity(p):
        return tag([p[k] for k in ('duration','drive','reliability','prior_distance')])
    prev={identity(p) for seed,n in fixed['PREVIOUS']+((fixed['SEED'],fixed['N']),)
          for p in worlds.sample(seed,n,'older')}
    assert len(set(map(identity,base))-prev)==N
    cheap=[dict(p,latency_price=.005,read_price=[.01]*6,read_delay=[1]*6,repair_price=.01) for p in base]
    panels={'cheap':cheap,'clean':[dict(p,failure_probability=0.) for p in cheap]}
    items={}
    reports={}
    with ProcessPoolExecutor(max_workers=2) as pool:
        for name,rows in panels.items():
            stats=Counter()
            summary=[]
            seals=[]
            ids=[]
            for i,(arms,c,h) in enumerate(pool.map(example,rows,chunksize=4)):
                stats.update(c)
                summary.append(arms)
                seals.append(h)
                if c['direct_joint'] or c['direct_e6'] or c['gradient_joint'] or c['gradient_e6']:
                    ids.append(i)
            items[name]=summary
            reports[name]=dict(counts=dict(stats),seal=tag(seals),joint_or_raw=ids)
            print(name,dict(stats),file=sys.stderr,flush=True)
    seal=tag([pre,reports])
    print('seal',seal,file=sys.stderr,flush=True)
    from experiment import E6 as archive,OWN
    independent=context.load_independent(codec.decode(archive)['nominal_raw'],31)
    for name,rows in panels.items():
        for key,law in [('learned',OWN),('independent',independent)]:
            reports[name][key]=evaluate(rows,law,items[name])
    return dict(seed=SEED,n=N,common=sum(not p['failure_probability'] for p in cheap),
                pins=pre,panels=reports,seal=seal)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
