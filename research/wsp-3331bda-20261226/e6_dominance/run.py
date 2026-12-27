"""Freeze program and inputs, then plans, then evaluate. Time is outside the reproducible digests."""
from scene import *
from concurrent.futures import ProcessPoolExecutor
import platform,scipy,tempfile,sys
from task import PINS
import time
SRC=('PROTOCOL.md','CONFIRM.md','bounds.py','scene.py','score.py','run.py','test_bounds.py')
def meta():
    return dict(pins=PINS,archive=E6,n=N,dev=DEV,test=TEST,arms=ARMS,python=platform.python_version(),
            scipy=scipy.__version__,numpy=np.__version__,
            hashes={str(k):sha256((HERE/k).read_bytes()).hexdigest() for k in [*SRC,'../e6_schedule/native.py',
              '../e6_schedule/task.py','../neuron_evidence/pinned.sha256']})
def write(path,raw):
    with path.open('xb') as f:f.write(raw)
def no_time(rec):
    if isinstance(rec,list):return [no_time(t) for t in rec]
    if isinstance(rec,dict):return {k:no_time(v) for k,v in rec.items() if not k.endswith('_ns')}
    return rec
def publish(path,obj,verify):
    raw=pack(obj)
    if verify:assert path.read_bytes()==raw
    else:write(path,raw)
    return sha256(raw).hexdigest()
def timing(x):
    return dict(n=len(x),cpu_total=sum(x)/1.e9,median_ms=float(np.median(x))/1.e6 if x else None)
def extract(data):
    stat=Counter();trials=defaultdict(list)
    for z in data:
        stat.update(z['stats'])
        for k,v in z['checks'].items():trials[k].append(v)
    records={};costs={}
    for key,rows in trials.items():
        ok=[r for r in rows if r['passed']]
        records[key]=dict(proposed=len(rows),passed=len(ok),failed=Counter(v['reason'] for v in rows if not v['passed']),
           written=sum(v['words'] for v in ok),max_l2=max([v['l2'] for v in ok],default=None),
           min_margin=min([v['gap'] for v in ok],default=None),reloaded=sum(v.get('restored',False) for v in rows),
           queries=sum(v.get('solver',{}).get('calls',0) for v in rows))
        costs[key]=dict(whole=timing([v['all_ns'] for v in rows]),solve=timing([v['cpu_ns'] for v in rows if 'cpu_ns' in v]))
    keys=[z['plans'] for z in data]
    pairs={a+'__'+c:sum(z[a]!=z[c] for z in keys) for a,c in
           [('fosd','nominal'),('fosd','direct_fosd'),('tv01','direct_tv01'),('direct_tv01','bp_tv01'),
            ('direct_tv01','bias_tv01'),('nominal','tv01'),('tv01','tv05')]}
    return no_time(dict(prefix=stat,compilation=records,conflicts=pairs,
         applied={k:sum(bool(t[k]) for t in keys) for k in ARMS})),dict(costs=costs,planner_cpu_seconds=stat['planning_cpu_ns']/1.e9)
def freeze():
    assert (HERE/'frozen.json').read_bytes()==pack(meta())
    tasks=read_public(TEST,N)
    def structure(p):return digest({k:p[k] for k in worlds.DOMAIN})
    assert len(set(map(structure,tasks+read_public(DEV,64))))==N+64
    return tasks
def study(folder,verify=False):
    tasks=freeze()
    start=time.monotonic()
    with ProcessPoolExecutor(4) as ex:
        rows=list(ex.map(prepare,tasks,chunksize=8))
    stat,timing=extract(rows)
    raw=pack(no_time(rows))
    path=folder/'plans.json'
    write(path,raw)
    manifest=dict(environment=digest(meta()),plan_digest=sha256(raw).hexdigest(),
               worlds=digest(tasks),active=False,statistics=stat)
    pin=publish(HERE/'plans.json',manifest,verify)
    print('Bound',pin,stat['applied'],flush=True)
    timing['plan_wall_s']=time.monotonic()-start
    start=time.monotonic()
    import score
    raw=path.read_bytes()
    assert sha256(raw).hexdigest()==manifest['plan_digest'] and tasks==freeze()
    out,examples=score.audit(tasks,json.loads(raw))
    timing['score_wall_s']=time.monotonic()-start
    w=publish(HERE/'witnesses.json',examples,verify)
    x=publish(HERE/'results.json',dict(plan=pin,witness=w,active=False,**out),verify)
    if not verify:write(HERE/'timing.json',pack(dict(result=x,**timing)))
    print('Verified',x,flush=True)
if __name__=='__main__':
    assert sys.argv[1:] in [['freeze'],['run'],['verify']]
    if sys.argv[1]=='freeze':print(publish(HERE/'frozen.json',meta(),False))
    else:
        with tempfile.TemporaryDirectory() as f:study(Path(f),sys.argv[1]=='verify')
