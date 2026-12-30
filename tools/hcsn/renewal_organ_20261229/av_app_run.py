"""Full off-screen application test. Never contact any external service or input device.
python3 -I -B av_app_run.py SOURCE WORK OUTPUT   # OUTPUT separate from SOURCE and WORK
"""
from pathlib import Path
from hashlib import sha256
import json,os,resource,subprocess,sys,time,tempfile
from random import Random
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_app_cases as env
from av_app_cases import pin,compact,seed
SOURCE,WORK,OUT=(Path(a).resolve() for a in sys.argv[1:])
KIT=WORK/'kit'
BIN=WORK/'target/debug/examples/av_native'
def check(b,msg):
    if not b:raise ValueError(msg)

def identity(p):return sha256(p.read_bytes()).hexdigest()

check(OUT not in (SOURCE,WORK,KIT,ROOT),'separate run directory')
OUT.mkdir(mode=0o700,exist_ok=True)
os.chdir(OUT)
os.environ.update(QT_QPA_PLATFORM='offscreen',XDG_RUNTIME_DIR=str(OUT),
    XDG_CACHE_HOME=str(OUT/'cache'),TMPDIR=str(OUT),AV_PERIOD_DEPS=str(SOURCE),
    HEPTA_Q38_ELF=str(SOURCE/'hcsn_positive_affine_carry_q38.so'),
    OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
tempfile.tempdir=str(OUT)
manifest=json.loads((ROOT/'av_app_inputs.json').read_bytes())
for f,expected in manifest['programs'].items():check(identity(ROOT/f)==expected,f)
for f,expected in manifest['upstream'].items():
    path={'rust':BIN,'kit':KIT/'0.1B.npz','SHA256SUMS':KIT/'SHA256SUMS',
      'hia':Path(os.environ['HEPTA_Q38_ELF'])}.get(f,SOURCE/f)
    check(identity(path)==expected,f)
check(json.loads((ROOT/'av_app_cases.json').read_bytes())==env.plan(),'test set')
sys.path.insert(0,str(SOURCE))
import av_chain as c
from av_posterior_gate import PosteriorSelector
import chooser_gate as g
a,b,p,world,native=c.a,c.b,c.p,c.world,c.native
check(identity(Path(b.tones.__file__))==manifest['upstream']['tone_stem.py'],'tone import')
app=a.QApplication(['offline'])
check(app.platformName()=='offscreen','private application')
engine=a.h.CarryNative()
control=a.h.CarryNative()
bank=b.tones.Weights()


def clock():
    child=resource.getrusage(resource.RUSAGE_CHILDREN)
    return (time.monotonic_ns(),time.process_time_ns(),int(1e9*(child.ru_utime+child.ru_stime)))
def delta(clock0):
    return [(b-a)//1000 for a,b in zip(clock0,clock())]


class Prior:
    def __init__(self,parent):
        self.parent=tuple(parent)
        self.arm=1
    def hia_rows(self):return ()
    def begin(self):
        self.trial=g.launch(self.parent,self.arm)
        return self.arm
    def next_query(self):return self.trial.next_query()
    def observe(self,bit):self.trial.observe(bit)
    def finish(self):
        r=g.infer(self.parent,self.arm,self.trial,'bandit')
        self.parent=r['child']
        self.arm=int(r['local'])
        return r


def teach(i,method,t,prior,teacher,hidden,flips,db):
    check(c.read_weights(engine,prior)==teacher.parent,'parent readback')
    before=teacher.hia_rows()
    t0=time.process_time_ns()
    arm=teacher.begin()
    decision_ns=time.process_time_ns()-t0
    panel=a.Panel(t%2,197,db)
    rng=Random(seed(i,'query_ui',t))
    gen=world.av.np.random.default_rng(seed(i,'query_sound',t))
    prefix=[]
    while (q:=teacher.next_query()) is not None:
        key,j=q
        check(teacher.hia_rows()==before,'premature write')
        signal=b.tones.analyze(world.av.audio(gen,[key]),bank,engine)
        check(signal['accepted'] and signal['events'][0][0]==key,'tone')
        panel.arrange(a.layout(rng,panel.theme))
        panel.select(rng.randint(1,7),'cue')
        _,xy=a.model.scan(engine,panel.image(),True)
        got=world.av.execute(panel,(j+1,xy[j+1],None),-100*(t+1)-len(prefix),'test_binding')
        check(got==j+1,'offscreen response')
        answer=bool((hidden[key]==got-1)^(len(prefix)+1==flips[arm]))
        teacher.observe(answer)
        prefix.append([key,j,int(answer)])
        if len(prefix)==4:
            attr='_running' if method=='posterior' else 'trial'
            trial=getattr(teacher,attr)
            resumed=type(trial).restore(json.loads(compact(trial.snapshot())))
            check(trial.next_query()==resumed.next_query() and trial.history==resumed.history,'replay')
            setattr(teacher,attr,resumed)
    panel.close()
    t0=time.process_time_ns()
    event=teacher.finish()
    decision_ns+=time.process_time_ns()-t0
    check(event['cost']==len(prefix)>=4 and not event['replayed_queries'] and not event['replayed_runs'],'cost')
    candidate=c.environment.e.v1.rows_for(teacher.parent)
    return candidate,dict(arm=arm,cost=len(prefix),observed_flip=event['observed_flip'],
      queries=sha256(bytes(x for row in prefix for x in row)).hexdigest(),old=b.pin(prior),child=b.pin(candidate),
      row_changes=sum(x!=y for x,y in zip(prior,candidate)),vote_writes=event.get('writes',0),
      gate=b.pin(teacher.hia_rows()),decision_ns=decision_ns)


def batch(t,method,states):
    start=clock()
    before=[engine.calls,control.calls]
    rows_in=[]
    sets=[]
    times={}
    meta=[]
    lanes=[]
    for i,(key,mode) in enumerate(env.names()):
        initial,worlds=env.schedule(key,mode)
        hidden,flips=worlds[t]
        db=a.sqlite3.connect(':memory:')
        a.configure_db(db)
        obj=states[i]
        active=tuple(tuple(y) for y in obj['active'])
        if method=='posterior':
            chooser=PosteriorSelector.restore(obj['checkpoint'],control,obj['token'])
        else:
            chooser=Prior(c.read_weights(engine,active))
            chooser.arm=obj['prior_arm']
        mark=clock()
        candidate,receipt=teach(i,method,t,active,chooser,hidden,flips,db)
        receipt['training_us']=delta(mark)
        mark=clock()
        gg=Random(seed(i,'test_ui',t))
        noise=world.av.np.random.default_rng(seed(i,'test_sound',t))
        frames,scenes=c.render(engine,bank,candidate,t,db,gg,noise)
        receipt['render_us']=delta(mark)
        lanes.append((db,scenes,hidden,candidate,chooser))
        receipt['frames']=pin(frames)
        rows_in.extend(frames)
        meta.append(receipt)
    mark=clock()
    through=world.process(KIT,rows_in)
    times['carrier']=delta(mark)
    check(through['out']==rows_in and through['report']['resumed']==len(rows_in),'fresh 0.1B')
    mark=clock()
    rows=[native.make_row(row) for row in through['out']]
    raw=subprocess.run([str(BIN)],input=compact(rows),stdout=subprocess.PIPE,check=True,timeout=90).stdout
    rust=json.loads(raw)
    check(len(rust['rows'])==7*len(rows) and rust['rejected']==22*len(rows),'ABI count')
    times['rust']=delta(mark)
    mark=clock()
    out=[]
    log=Counter()
    for i,(db,scenes,hidden,candidate,chooser) in enumerate(lanes):
        decoded=None
        for k,scene in enumerate(scenes):
            idx=7*i+k
            row=rows[idx]
            got=b.compile_rows(dict(enumerate(row['permutation'])))
            if decoded is None:decoded=got
            check(got==decoded,'mixed children')
            plan=None
            for mask,ref in enumerate(native.reference(row)):
                z=rust['rows'][idx*7+mask]
                check(z==ref,'Rust equality')
                if mask:
                    check(native.read(z) is None,'missing modalities')
                    log['deferred']+=1
                else:plan=native.read(z)
            check(plan==p.read(engine,through['out'][idx],t,k+1),'HIA action parity')
            panel=a.Panel(*scene[:2],db)
            panel.arrange(scene[2])
            panel.select(1,'cue')
            y=p.dispatch(panel,plan,100*t+k+1)
            panel.close()
            check(y==[hidden[k]+1,hidden[(k+3)%7]+1],'Qt callback')
            log['tasks']+=1
            log['callbacks']+=len(y)
        check(decoded==candidate and c.read_weights(engine,decoded)==hidden,'application handback')
        db.close()
        if method=='posterior':
            check(chooser.parent==hidden and chooser.round==t+1,'parent')
            z=chooser.snapshot()
            out.append(dict(active=decoded,checkpoint=z,token=z['sha256']))
        else:out.append(dict(active=decoded,prior_arm=chooser.arm))
    times['check_dispatch']=delta(mark)
    calls=[engine.calls-before[0],control.calls-before[1]]
    check(calls[1]==(2*len(lanes) if method=='posterior' else 0),'gate HIA')
    check(log==Counter(tasks=56,callbacks=112,deferred=336),'coverage')
    return out,dict(method=method,generation=t,lanes=meta,elapsed_us=delta(start),
              phases_us=times,hias=calls,report=through['report'],checks=log,
              rejected=rust['rejected'],rust=sha256(raw).hexdigest())


def run():
    states={'posterior':[],'prior':[]}
    for k,m in env.names():
        initial,_=env.schedule(k,m)
        active=c.environment.e.v1.rows_for(initial)
        s=PosteriorSelector(initial,m,engine=control).snapshot()
        states['posterior'].append(dict(active=active,checkpoint=s,token=s['sha256']))
        states['prior'].append(dict(active=active,prior_arm=1))
    previous=identity(ROOT/'av_app_inputs.json')
    for t in range(env.N):
        path=OUT/f'round_{t:02d}.json'
        if not path.exists():
            results={}
            for method in (['prior','posterior'] if t%2 else ['posterior','prior']):
                states[method],results[method]=batch(t,method,states[method])
            for j in range(len(env.names())):
                for field in ('frames','old','child'):
                    check(results['prior']['lanes'][j][field]==results['posterior']['lanes'][j][field],'paired task')
            record=dict(previous=previous,states=states,results=results)
            with tempfile.NamedTemporaryFile(dir=OUT,delete=False) as tmp:
                tmp.write(compact(dict(record=record,digest=pin(record))))
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(tmp.name,path)
        disk=json.loads(path.read_bytes())
        check(disk['digest']==pin(disk['record']) and disk['record']['previous']==previous,'receipt chain')
        previous=disk['digest']
        states=disk['record']['states']
        view=disk['record']['results']
        print(t+1,previous[:12],*[view[k]['elapsed_us'][0] for k in ('prior','posterior')],flush=True)
    print('completed',previous,flush=True)


if __name__=='__main__':run()
