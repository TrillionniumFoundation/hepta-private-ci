"""Acquire new real clocks. Does not rewrite the published timing evidence."""
from pathlib import Path
from time import thread_time_ns as cpu, perf_counter_ns as wall
cold=(wall(),cpu())
import sys,os,json,resource,subprocess,contextlib
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import meter_score as logic
from meter_score import need,e,q
def now():return wall(),cpu()
def diff(x):return [b-a for a,b in zip(x,now())]
import_cost=diff(cold)
def initialize():
    global tone,weights,raw,fast
    t=now()
    q.install()
    install=diff(t)
    t=now()
    folder=q.p.DEPS/'results'/'tone'
    for src,h in [('tone_stem.py','1ea4784297e7ac2e997dbc65f3c92c208a01b9b3ed54d391c0ff3d35c51db255'),
                  ('tone_weights.npz','bdd4a39e1a2d52cd36b1dc3009eaa58ea62a98474923db977816bf7d29214597')]:
        need(sha256((folder/src).read_bytes()).hexdigest()==h,src)
    sys.path.insert(0,str(folder))
    import tone_stem as tone
    weights=tone.Weights()
    fast=q.g.IntegerCheck()
    fast.backend='exact-integer'
    source=q.g.h.CarryAssembly()
    raw=[]
    for i in range(7):
        signal=tone.render(tone.put(source,weights,0,tone.token(i,1)))
        raw.append(signal)
        for engine in (fast,source):
            need(tone.analyze(signal,weights,engine)['events']==[(i,1)],'independent tone')
    return dict(imports=import_cost,install=install,tone=diff(t),wav=e.digest([sha256(z).hexdigest() for z in raw]),
                source_calls=source.calls,numpy=tone.np.__version__)
def route(d,chan,target,error):
    count=0
    def reply(item):
        nonlocal count
        count+=1
        if chan=='wire':
            bit=target>=item if d=='level' else target[item[0]]==item[1]
        else:
            # Never cache sensor outputs. The requested key only selects the PCM bytes.
            k,j=item
            result=tone.analyze(raw[k],weights,fast)
            if not result['accepted']:raise ValueError('tone rejected')
            decoded=result['events'][0][0]
            if decoded!=k:raise ValueError('tone mismatch')
            bit=target[decoded]==j
        return bit^(count==error)
    return reply

def one(method,chan,d,start,steps):
    first=now()
    model=q.Meter(d,start,method,5_000_000 if chan=='wire' else 50_000_000)
    measured=[]
    for target,errors in steps:
        a=model.begin()
        tic=now()
        child,n=q.drive(d,model.parent,a,route(d,chan,target,errors[a]))
        w,c=diff(tic)
        model.finish(child,n,w)
        if child!=target:raise ValueError('coverage')
        measured.append((a,n,w,c))
    elapsed=diff(first)
    return dict(total=elapsed,paid=measured,rows=e.digest(model.rows),
            decisions=[model.blocked,model.veto,model.writes],actual=[model.spend,model.tail])

# A bounded, private helper inherits the same CPU. No observations are passed back to the controller.
BUSY="""import select,time,sys
p=select.poll()
p.register(0,select.POLLIN|select.POLLHUP)
stop=time.monotonic()+600
print('ready',flush=True)
while not p.poll(0):
    for i in range(12):v=sum(range(1500))
    if time.monotonic()>=stop:raise RuntimeError('work interval too long')
"""
@contextlib.contextmanager
def competition(occupied,report):
    if not occupied:yield;return
    task=subprocess.Popen([sys.executable,'-I','-B','-c',BUSY],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    start=now()
    try:
        need(task.stdout.readline()==b'ready\n','background worker')
        yield
    finally:
        task.stdin.close()
        need(task.wait(timeout=10)==0,'worker finish')
        report['occupied']=diff(start)

def run():
    need(e.pins()==json.loads((ROOT/'meter_env.json').read_bytes()),'fixtures')
    boot=initialize()
    samples=[]
    # Warm both services on unrelated short runs, not counted as scored tasks.
    t=now()
    for chan in ('wire','tone'):
        for name in ('clock','bank','prior'):
            p,x=e.cases('warm','icons','relay',2)
            one(name,chan,'icons',p,x[:6])
    boot['warm']=diff(t)
    child0=resource.getrusage(resource.RUSAGE_CHILDREN)
    for occupied in (0,1):
        with competition(occupied,boot):
            keys=[(chan,d,f,i) for chan,d,f in e.timing_groups() for i in range(e.N)]
            e.rng('groups',occupied).shuffle(keys)
            for index,(chan,d,f,i) in enumerate(keys):
                start,steps=e.cases(chan,d,f,i)
                order=['bank','prior','clock']
                e.rng('order',occupied,chan,d,f,i).shuffle(order)
                trace={name:one(name,chan,d,start,steps) for name in order}
                samples.append(dict(index=[occupied,chan,d,f,i],order=order,methods=trace))
                if index%16==15:print(occupied,index+1,flush=True,file=sys.stderr)
    child1=resource.getrusage(resource.RUSAGE_CHILDREN)
    boot['helper_cpu_ns']=int(1e9*((child1.ru_utime+child1.ru_stime)-(child0.ru_utime+child0.ru_stime)))
    return dict(boot=boot,thread_pinned=True,python=list(sys.version_info[:3]),samples=samples)
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('required: fresh_output.json')
    if Path(sys.argv[1]).exists():raise FileExistsError('use a new result path')
    avail=os.sched_getaffinity(0)
    try:
        os.sched_setaffinity(0,{min(avail)})
        result=run()
    finally:os.sched_setaffinity(0,avail)
    with open(sys.argv[1],'xb') as f:f.write(e.code(result)+b'\n')
