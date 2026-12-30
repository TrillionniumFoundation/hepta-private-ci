"""Offline restart study on the frozen 18-child numeric tape.

No imports from the live tree. The fast head can optionally be cross-checked
against an explicitly supplied callable Head.decide by the offline host.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import copy
import json
import os
import selectors
import signal
import subprocess
import tempfile
import time

ROOT=Path(__file__).resolve().parent
GROUP_SHA='943e103bf66b1e85ab36f7b5d348c68f53c980578b947780e836c611ccc993af'
BIN=ROOT/'target/release/examples'
DTS=(1,564,1571,1572,1500000,1500001,4000000)
STAGES=('reserved','before','after','result','commit')
FIRST=4_000_000
T=1_500_000
Q=1<<24
P=1<<22
S=1<<38
F=1<<37
C=T+1
DEN=6*C**3


def signed(x,y):
    # Independent signed projection. The Rust proposal executes the equivalent
    # positive Q38 rows and returns the integer remainder as well as quotient.
    z=[divmod((T*Q+C*v-T*u)*(S//P),S) for u,v in zip(x,y,strict=True)]
    high=[i+1 for i,(a,b) in enumerate(z) if a>=4*T+2]
    return dict(scores=[a for a,b in z],remainders=[b for a,b in z],
                icon=high[0] if len(high)==1 else None)


def forced(x,y,n):
    a=max(0,DEN-6*n*C*C+3*n*(n-1)*C-n*(n-1)*(n-2))
    return [i+1 for i,(u,v) in enumerate(zip(x,y,strict=True))
            if (v-Q)*DEN+(Q-min(Q,u+1))*a+Q*(DEN//C)>0]


def read24(y):
    assert len(y)==8 and all(type(x) is int and 0<=x<=Q for x in y)
    assert Q-8<=sum(y)<=Q
    return y


def unique(y):
    k=max(y)
    return y.index(k)+1 if y.count(k)==1 else None


def binding(z):
    return [z['generation'],z['definition'],z['timeline']]


def digest(data):
    return sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def blank(b,dt):
    return dict(binding=b,dt=dt,i=0,checkpoint='0'*64,at=None,y=[0]*8,receipt=None)


def receive(c,b,row,oracle=None):
    """Only the prior read, new public Q24 values, lineage and timing decide.

    Requires a trusted journal reader. No head output, truth, Q61 value or
    pitch enters the signed projection. Raw native selection is used only as
    an abstention flag. Replaying a previously unexported commit is admissible.
    """
    if c['binding']!=b or row['authority']!='DENY_ALL':raise ValueError('wrong stream')
    k=row['snapshot']
    if row['id']!=k['sequence'] or row['id']!=k['revision'] or k['checkpoint']!=row['after']:
        raise ValueError('bad snapshot')
    i=row['id']
    y=read24(k['trace_q24'])
    receipt=digest([b,i,row['before'],row['after'],row['output'],row['previous'],
                    y,k['at_micros'],row['eligible'],row['deadline_exceeded']])
    if c['i']==i and c['receipt']==receipt:
        return c,None,'already consumed'
    if i!=c['i']+1 or row['before']!=c['checkpoint'] or row['previous']!=c['y']:
        raise ValueError('gap or stale read')
    if k['at_micros']!=FIRST+(i-1)*c['dt']:raise ValueError('time mismatch')
    if i==1:
        if y.count(Q)!=1 or row['q38'] is not None:raise ValueError('initial anchor')
        candidate=unique(y)
    else:
        x=read24(c['y'])
        ref=signed(x,y)
        if row['q38']!=ref:raise ValueError('Q38 mismatch')
        candidate=ref['icon']
        if oracle is not None:
            out=oracle(x,y,c['dt'],complete=True)
            assert out['decision']==candidate-1 and list(out['hia_scores'])==ref['scores']
    if candidate not in range(1,8):raise ValueError('head abstained')
    saved=dict(c,i=i,checkpoint=row['after'],at=k['at_micros'],y=y,receipt=receipt)
    if row['deadline_exceeded'] or not row['eligible'] or row['native'] is None:
        return saved,None,'resource abstention'
    return saved,candidate,'fresh'


def load_groups():
    raw=(ROOT/'ct_groups.json').read_bytes()
    assert sha256(raw).hexdigest()==GROUP_SHA
    data={int(k):v for k,v in json.loads(raw).items()}
    assert sorted(data)==list(range(1,19)) and sum(len(s) for p,s in data.values())==672
    return data


def tape(k,perm,pitches,dt):
    return dict(generation=k,permutation=perm,
                events=[dict(id=i+1,pitch=p,at_micros=FIRST+i*dt) for i,p in enumerate(pitches)])


def baseline(home,job):
    path=home/'ordinary';path.mkdir()
    p=subprocess.run([BIN/'av_trace'],input=json.dumps(job),text=True,capture_output=True,
                     cwd=path,env=dict(os.environ,TMPDIR=str(home)),timeout=120)
    z=json.loads(p.stdout)
    assert p.returncode==0 and z['ok'] and len(z['rows'])==z['calls']==len(job['events']),z.get('error')
    return z,sum(f.stat().st_size for f in path.iterdir())


def files(p):
    return {f.name:f.read_bytes() for f in p.iterdir()}


class Host:
    def __init__(self,home,job,dt):
        self.home=home;self.path=home/'pure';self.path.mkdir()
        self.job=job;self.dt=dt
        self.clock=FIRST
        self.start=time.monotonic_ns()
        self.sample=self.start

    def run(self,start,stop,stage='run',wrong=None,late=None):
        # A monotone event-clock lower bound including observed run time and
        # the delay *between* launches. Test mode may advance over idle gaps.
        floor=self.clock+(time.monotonic_ns()-self.sample+999)//1000
        if late is not None:floor=max(floor,late)
        args=[BIN/'av_retry_trace',str(start),str(stop),str(self.dt),str(floor),stage]
        input_data=json.dumps(wrong or self.job)
        kw=dict(cwd=self.path,env=dict(os.environ,TMPDIR=str(self.home)),
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        if stage=='run':
            p=subprocess.run(args,input=input_data,timeout=100,**kw)
            assert p.returncode in (0,2) and not p.stderr,p.stderr[-200:]
            z=json.loads(p.stdout)
            if p.returncode==2:
                assert not z['ok']
                return z
        else:
            with subprocess.Popen(args,stdin=subprocess.PIPE,**kw) as p:
                try:
                    p.stdin.write(input_data);p.stdin.close()
                    with selectors.DefaultSelector() as cursor:
                        cursor.register(p.stdout,selectors.EVENT_READ)
                        assert cursor.select(timeout=60),'timeout'
                    line=p.stdout.readline()
                    assert line,p.stderr.read()[-300:]
                    z=json.loads(line)
                    assert z.get('barrier')==stage,z
                    assert p.poll() is None
                finally:
                    if p.poll() is None:p.kill()
                    stopped=p.wait(timeout=30)
                assert stopped==-signal.SIGKILL
        self.sample=time.monotonic_ns()
        assert z['clock']>=floor
        self.clock=z['clock']
        return z

    def reject(self,start,stop,wrong=None):
        snapshot=files(self.path)
        out=self.run(start,stop,wrong=wrong)
        assert not out['ok'] and files(self.path)==snapshot,out.get('error')
        return out['error']


def noise_and_gaps(rows,truth,dt):
    n=Counter()
    for j,current in enumerate(rows):
        y=current['snapshot']['trace_q24']
        # Unsafe blind use of a stale read as a new decision.
        n['unsafe_duplicate_emits']+=signed(y,y)['icon'] is not None
        if j:
            x=rows[j-1]['snapshot']['trace_q24']
            chosen=signed(x,y)['icon']
            assert chosen==truth[j]
            n['interval_only']+=forced(x,y,dt)==[chosen]
            for eps in (1,2):
                a=[min(Q,max(0,v+(eps if i+1==chosen else -eps))) for i,v in enumerate(x)]
                b=[min(Q,max(0,v+(-eps if i+1==chosen else eps))) for i,v in enumerate(y)]
                assert signed(a,b)['icon']==chosen
                n['noise_extremes']+=1
        for i in range(j-1):
            x=rows[i]['snapshot']['trace_q24']
            v=signed(x,y)['icon']
            n['nonadjacent']+=1
            if v is not None:
                n['unsafe_gap_emits']+=1
                n['unsafe_gap_wrong']+=int(v!=truth[j])
                if forced(x,y,(j-i)*dt)==[v]:
                    n['interval_gap_emits']+=1
                    assert v==truth[j]
    return n


def run_group(home,k,pair,dt,stage,oracle=None):
    p,s=pair
    job=tape(k,p,s,dt)
    orig,size0=baseline(home,job)
    host=Host(home,job,dt)
    cut=len(s)//2
    left=host.run(0,cut)
    assert left['ok'] and len(left['rows'])==cut,left.get('error')
    b=binding(left)
    c=blank(b,dt); prefix=[]
    for row in left['rows']:
        c,v,why=receive(c,b,row,oracle)
        assert why=='fresh'
        prefix.append(v)
    # The consumer's storage has no pitch or Q61 vector. This is a clean
    # save/reload across a worker crash. Consumer failure is studied below.
    path=home/'last_read.json'
    path.write_text(json.dumps(c,sort_keys=True))
    del c
    observation=host.run(cut,cut+1,stage=stage)
    c=json.loads(path.read_text())
    # The changed item has the same clock and belongs to the same generation.
    bad=copy.deepcopy(job)
    bad['events'][cut]['pitch']=(bad['events'][cut]['pitch']+1)%7
    errors=[host.reject(cut,cut+1,bad),
            host.reject(cut,cut+1,dict(job,generation=k+100)),
            host.reject(cut-2,cut-1),host.reject(cut+2,cut+3)]
    assert errors[2:]==['nonadjacent','nonadjacent']
    right=host.run(cut,len(s))
    assert right['ok'] and binding(right)==b and not right['pending'],right.get('error')
    first=right['rows'][0]
    assert first['replay']==(stage=='commit')
    if stage=='commit':
        assert right['initial']==first['snapshot']
        assert observation['observed']['after']==first['after']
    else:assert left['final']==right['initial']
    assert first['before']==left['final']['checkpoint'] and first['previous']==c['y']
    assert first['calls']==int(stage in ('reserved','before','after'))
    assert observation['observed']['calls']==int(stage in ('after','result','commit'))
    # Reconstructing only the newest checkpoint cannot authorize an export
    # if the previous accepted identity went missing.
    blocked=0
    for state,stream,rr in [
        (blank(b,dt),b,first),(c,b,right['rows'][1]),(c,b,left['rows'][-2]),
        (c,[k+1,*b[1:]],first),(c,b,dict(first,before='0'*64)),
        (c,b,dict(first,previous=[0]*8)),(c,b,dict(first,q38=None)),
    ]:
        try:receive(state,stream,rr)
        except ValueError:blocked+=1
    assert blocked==7
    exported=prefix[:]
    for row in right['rows']:
        c,v,why=receive(c,b,row,oracle)
        assert why=='fresh'
        exported.append(v)
    pre=files(host.path)
    echo=host.run(len(s)-1,len(s))
    assert echo['ok'] and binding(echo)==b and files(host.path)==pre
    last=echo['rows'][0]
    assert last['replay'] and not last['calls'] and last['snapshot']==right['final']
    c2,v,why=receive(c,b,last)
    assert c2==c and v is None and why=='already consumed'
    # Independent evaluator: truth and Q61 allowed only after proposals.
    truth=[p[j] for j in s]
    assert exported==truth
    rows=left['rows']+right['rows']
    counts=noise_and_gaps(rows,truth,dt)
    counts.update(children=1,events=len(rows),adjacent=len(rows)-1,
                  worker_terminations=1,worker_rejections=len(errors),
                  dropped_consumer_rejections=blocked,duplicate_suppressed=1,
                  checkpoint_echo_used=int(stage=='commit'),
                  ordinary_disk_bytes=size0,pure_disk_bytes=sum(map(len,pre.values())))
    old=None;last_clock=FIRST
    by=[]
    for i,(raw,cur,target) in enumerate(zip(orig['rows'],rows,truth,strict=True),1):
        state=cur['snapshot']
        assert cur['clock']>=last_clock and cur['clock']>=state['at_micros']
        last_clock=cur['clock']
        assert state['sequence']==state['revision']==raw['id']==i and cur['native']==raw['icon']
        assert state['trace_q61']==raw['snapshot']['trace_q61']
        assert state['trace_q24']==raw['snapshot']['trace_q24']
        assert raw['prediction_q24']==cur['previous'] and raw['authority']=='DENY_ALL'
        expected=[int(j==target)*Q*F for j in range(1,9)]
        old=expected if old is None else [(T*u+dt*v)//(T+dt) for u,v in zip(old,expected,strict=True)]
        assert old==list(map(int,state['trace_q61'])) and [u//F for u in old]==state['trace_q24']
        counts['q61_equal']+=8
        counts['q24_equal']+=8
        counts['native_right']+=int(raw['icon']==target)
        counts['raw_unique_right']+=int(unique(state['trace_q24'])==target)
        counts['fast_right']+=int(exported[i-1]==target)
        counts['head_calls']+=cur['calls']
        counts['confirmed_macs']+=cur['confirmed']
        counts['reserved_macs']+=cur['reserved']
        counts['unknown_attempts']+=cur['unknown']
        counts['known_inference_us']+=cur['inference_us']
        counts['known_queue_us']+=cur['queue_us']
        counts['queue_us_ge_dt']+=int(cur['queue_us']>=dt)
        counts['inference_us_ge_dt']+=int(cur['inference_us']>=dt)
        by.append(bytes([k,i,target-1])+b''.join(u.to_bytes(4,'big') for u in state['trace_q24']))
    counts['head_calls']+=observation['observed']['calls']
    counts['lost_observer_only_us']+=observation['observed'].get('observed_us',0)
    assert counts['head_calls']==len(rows)+int(stage=='after')
    assert counts['unknown_attempts']==int(stage in ('before','after'))
    assert counts['reserved_macs']==63*(len(rows)+counts['unknown_attempts'])
    assert counts['confirmed_macs']==63*len(rows)
    return counts,b''.join(by),errors,dict(
        stage=stage,child=k,issued=first['issued'],replayed=first['replay'],
        prefix=c['i']-len(right['rows']),next_id=first['id'],anchor=first['before'],
        generation=b[0],definition=b[1],tape=b[2],terminal=right['final']['checkpoint'],
        final_clock_lag_us=rows[-1]['clock']-right['final']['at_micros'])


def boundary_cases(root,groups):
    p,s=groups[1]
    dt=1
    job=tape(1,p,s,dt)
    outcomes={}
    for stage in ('before','result'):
        with tempfile.TemporaryDirectory(dir=root) as d:
            host=Host(Path(d),job,dt)
            first=host.run(0,1)
            c=blank(binding(first),dt)
            c,v,why=receive(c,binding(first),first['rows'][0])
            host.run(1,2,stage=stage)
            late=host.run(1,2,late=FIRST+2_000_050)
            if stage=='before':
                assert not late['ok'] and late['error']=='DeadlineExceeded'
                assert late['pending'] and late['pending_grants']==1
                assert late['final']==first['final']
                outcomes['late_no_result']=dict(error=late['error'],held=True,grants=1)
            else:
                row=late['rows'][0]
                assert late['ok'] and row['deadline_exceeded'] and not row['calls']
                _,v,why=receive(c,binding(late),row)
                assert v is None and why=='resource abstention'
                outcomes['late_result']=dict(unsafe_icon=row['q38']['icon'],allowed=None,
                                             eligible=row['eligible'],reason=why)
    return outcomes


def disk_probe(groups):
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='sync-observation-') as tmp:
        # The default test matrix is tmpfs. One separately identified
        # workspace run measures this host's own filesystem and sync costs.
        dt=1
        p,s=groups[1]
        host=Host(Path(tmp),tape(1,p,s,dt),dt)
        begin=time.monotonic_ns()
        run=host.run(0,len(s))
        elapsed=(time.monotonic_ns()-begin)//1000
        recovered=host.run(0,0)
        assert recovered['ok'] and recovered['initial']==run['final']==recovered['final']
        assert run['pending']==recovered['pending'] and run['pending_grants']==recovered['pending_grants']
        return dict(dt_us=dt,requested=len(s),committed=run['final']['sequence'],
                    abstentions=sum(not r['eligible'] for r in run['rows']),
                    elapsed_us=elapsed,known_wait_us=sum(r['queue_us'] for r in run['rows']),
                    error=run['error'],pending=run['pending'] is not None,
                    pending_grants=run['pending_grants'],reopened=True)


def run(root,dts=DTS,oracle=None):
    assert __debug__ and os.name=='posix'
    groups=load_groups()
    body=Counter()
    trials=[]
    for dt in dts:
        counts=Counter();errors=Counter();order=sha256();stages=Counter();joins=[]
        for k,group in groups.items():
            stage=STAGES[(k-1+DTS.index(dt))%len(STAGES)]
            with tempfile.TemporaryDirectory(dir=root) as d:
                add,data,fails,receipt=run_group(Path(d),k,group,dt,stage,oracle)
            counts.update(add);errors.update(fails);order.update(data)
            stages[stage]+=1
            joins.append(receipt)
        assert counts['events']==counts['fast_right']==672 and counts['adjacent']==654
        body.update(counts)
        trials.append(dict(interval_us=dt,counts=counts,stages=stages,joins=joins,
                           decision_sha256=order.hexdigest(),failures=errors))
    return dict(metadata=dict(groups=GROUP_SHA,trial_storage='new private temporary directories',
                              oracle_used=oracle is not None,service_calls=0,
                              rust_fast_head='positive Q38 integer reference port, no HIA binary',
                              pure_sha256=sha256((ROOT/'hepta-neuron/examples/av_retry_trace.rs').read_bytes()).hexdigest()),
                totals=body,trials=trials,late=boundary_cases(root,groups),workspace_sync=disk_probe(groups))


if __name__=='__main__':
    if not __debug__:raise SystemExit('requires assertions')
    cli=argparse.ArgumentParser()
    cli.add_argument('--scratch',type=Path,default=Path('/dev/shm'))
    cli.add_argument('--smoke',action='store_true')
    args=cli.parse_args()
    with tempfile.TemporaryDirectory(prefix='isolated-av-recovery-',dir=args.scratch) as root:
        out=run(Path(root),DTS[:1] if args.smoke else DTS)
    print(json.dumps(out,sort_keys=True,indent=2))
