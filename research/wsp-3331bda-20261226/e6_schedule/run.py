"""Assemble both unseen panels before loading the independent scoring law."""
from task import (np,tag,digest,serial,codec,context,sys,json,worlds,orbit,Counter,
                  HERE,DEV,E6,PINS)
from planner import worker,ARMS,UNIT,CORES
from schedule_scoring import score
import multiprocessing as mp
import scipy

N=2048
SEED=64903751821
BOOT=1024
BOOT_SEED=64903751822
FILES=('PROTOCOL.md','CONFIRM.md','run.py','task.py','native.py','robust.py','planner.py','schedule_scoring.py')


def index(rows):
    return {tag({k:p[k] for k in worlds.DOMAIN}) for p in rows}


def panels(n,seed):
    source=worlds.sample(seed,n,'schedule-compiler')
    train=worlds.sample(DEV,512,'development')
    assert len(index(source))==n and not index(source)&index(train)
    if seed==SEED:
        assert not index(source)&index(worlds.sample(86540219,24,'smoke'))
    return {label:[next(orbit(p,stress)) for p in source]
            for label,stress in (('iid',False),('stress',True))}


def summarize(tasks):
    pooled=Counter()
    for j,t in enumerate(tasks):
        assert t['index']==j
        pooled.update(t['stats'])
    n=len(tasks)
    pooled['support_max']=max((len(t['plans']['new_rule']) for t in tasks
                               if t['stats']['mixed_found']),default=0)
    bound={k:pooled[k+'_units']/(UNIT*n)
           for k in ('upper','lower','pure_lower','direct_lower','gradient_lower','bp_lower')}
    if pooled['upper_missing']:
        bound['upper']=None
    for method in CORES:
        if pooled[method+'_baseline_fallback']:
            bound[method+'_lower']=None
    bound['max_gap']=max((t['stats']['gap_units'] for t in tasks),default=0)/UNIT
    bound['missing']=pooled['upper_missing']
    examples={}
    for j,t in enumerate(tasks):
        c=t['stats']
        keys=[]
        if c['pure_found']:
            keys.append('pure')
        if c['demonstrated_rng'] and c['modal_violation']:
            keys.append('random')
        if c['direct_rank_4']:
            keys.append('failed')
        for key in keys:
            if key not in examples:
                actions={k:serial(t['plans'][k]) for k in ('e6','act','strong','pure_rule','new_rule','direct')}
                examples[key]=dict(index=j,actions=actions,proof=t['diagnostic'],recipes=t['details'],
                                   deltas=t['delta'])
    solver={}
    for method in CORES:
        records=[row for t in tasks for row in t['details']
                 if row['method']==method and row['mode']=='all' and 'reason' not in row]
        def stats(k):
            x=[r[k] for r in records if k in r]
            if not x:
                return None
            return dict(min=min(x),max=max(x),mean=float(np.mean(x)))
        solver[method]={k:stats(k) for k in ('calls','l2','gap','words','nodes',
                                            'distance_gradient','distance_bp')}
    certificates={j:t['proof'] for j,t in enumerate(tasks) if t['proof'] is not None}
    return dict(counts=dict(pooled),worst_bound=bound,solver=solver,examples=examples,
                certificates=certificates)


def experiment(smoke=False):
    pins={name:digest(HERE/name) for name in FILES if (HERE/name).is_file()}
    if not smoke:
        manifest=json.loads((HERE/'frozen.json').read_text())
        assert set(pins)==set(FILES) and pins==manifest
    source=panels(24,86540219) if smoke else panels(N,SEED)
    n=len(source['iid'])
    tasks={}
    with mp.get_context('fork').Pool(2) as pool:
        for key,panel in source.items():
            tasks[key]=pool.map(worker,enumerate(panel),chunksize=8)
            print('planned',key,len(panel),file=sys.stderr,flush=True)
    seal={k:tag([t['seal'] for t in group]) for k,group in tasks.items()}
    arms={k:{name:tag([serial(t['plans'][name]) for t in group]) for name in ARMS}
          for k,group in tasks.items()}
    locked=tag([pins,seal,arms])
    print('sealed',locked,file=sys.stderr,flush=True)
    from edits import OWN
    from experiment import E6 as archive
    actors={'learned':OWN,'independent':context.load_independent(codec.decode(archive)['nominal_raw'],31)}
    bt=np.random.default_rng(BOOT_SEED).multinomial(n,np.full(n,1./n),
                       size=32 if smoke else BOOT).astype(float)/n
    out={}
    for key,panel in source.items():
        jobs=tasks[key]
        result=summarize(jobs)
        scores={}
        for law,who in actors.items():
            scores[law]=score(panel,jobs,who,bt)
            print('scored',key,law,file=sys.stderr,flush=True)
        assert all(arms[key][name]==tag([serial(t['plans'][name]) for t in jobs]) for name in ARMS)
        out[key]=dict(**result,metrics=scores)
    return dict(pins=pins,prior=PINS,e6=E6,smoke=smoke,n=n,seed=86540219 if smoke else SEED,
                versions=[sys.version.split()[0],np.__version__,scipy.__version__],
                locked=locked,plans=arms,world_hash=seal,results=out)


if __name__=='__main__':
    print(json.dumps(experiment('--smoke' in sys.argv),allow_nan=False,indent=2,sort_keys=True))
