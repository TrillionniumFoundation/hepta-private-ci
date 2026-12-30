"""Cold and preinitialized trials on ordinary workspace files. No tmpfs, no devices."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import selectors
import signal
import statistics
import subprocess
import tempfile
import time

HERE=Path(__file__).resolve().parent
FIRST=4_000_000
T=1_500_000
F=1<<37
Q=1<<24
GROUPS=json.loads((HERE/'ct_groups.json').read_text())
EXPECTED_SHA='943e103bf66b1e85ab36f7b5d348c68f53c980578b947780e836c611ccc993af'
assert sha256((HERE/'ct_groups.json').read_bytes()).hexdigest()==EXPECTED_SHA


def tape(n,k=1):
    p,s=GROUPS[str(k)]
    return dict(generation=k,permutation=p,
                events=[dict(id=i+1,pitch=u,at_micros=FIRST+i) for i,u in enumerate(s[:n])])


def files(d):
    return {f.name:f.read_bytes() for f in d.iterdir()}


def call(exe,d,job,arm,n,mode='run',floor=None):
    # Same exact input bytes, event epoch and release compilation flags.
    base=FIRST+len(job['events'])-1 if floor is None else floor
    if arm=='serial':
        cmd=[exe/'av_retry_trace','0',str(0 if mode=='audit' else n),'1',str(base),'run']
    else:
        cmd=[exe/'av_disk',str(n),'1',str(base),mode]
    data=json.dumps(job)
    kw=dict(cwd=d,env=dict(os.environ,TMPDIR=str(d.parent)),text=True,
            stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    tick=time.monotonic_ns()
    if mode in ('audit','run'):
        p=subprocess.run(cmd,input=data,timeout=120,**kw)
        micros=(time.monotonic_ns()-tick+999)//1000
        assert p.returncode in (0,2) and not p.stderr,(p.returncode,p.stderr[-200:])
        result=json.loads(p.stdout)
        assert result['ok']==(p.returncode==0)
        return result,micros
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,**kw) as p:
        try:
            p.stdin.write(data);p.stdin.close()
            with selectors.DefaultSelector() as s:
                s.register(p.stdout,selectors.EVENT_READ)
                assert s.select(timeout=90),'barrier timeout'
            line=p.stdout.readline()
            assert line,p.stderr.read()[-250:]
            obs=json.loads(line)
            hit=obs.get('barrier')==mode
            if hit:assert p.poll() is None
            else:assert obs.get('error')=='DeadlineExceeded',obs
        finally:
            if p.poll() is None:p.kill()
            stopped=p.wait(timeout=30)
        if hit:assert stopped==-signal.SIGKILL
    return obs,(time.monotonic_ns()-tick+999)//1000


def check(job,arm,out):
    rows=out.get('rows',[])
    prev=None;prior='0'*64;drive=bytearray()
    for i,row in enumerate(rows):
        q=job['events'][i]
        y=job['permutation'][q['pitch']]
        assert row['id']==i+1 and row['before']==prior
        prior=row['after']
        v=row if arm=='group' else row['snapshot']
        target=[(Q*F if j==y else 0) for j in range(1,9)]
        prev=target if prev is None else [(T*u+w)//(T+1) for u,w in zip(prev,target,strict=True)]
        assert prev==list(map(int,v['trace_q61']))
        assert [x//F for x in prev]==v['trace_q24']
        icon=row['proposal'] if arm=='group' else row['q38']['icon'] if i else v['trace_q24'].index(Q)+1
        assert icon==y
        drive.append(icon)
    return sha256(drive).hexdigest()


def trial(root,exe,job,arm,warm):
    n=len(job['events'])
    with tempfile.TemporaryDirectory(dir=root) as temp:
        d=Path(temp)
        init=None
        if warm:
            z,init=call(exe,d,job,arm,0,'audit')
            assert z['ok'] and z['rows']==[]
        outcome,elapsed=call(exe,d,job,arm,n)
        assert outcome['ok'] or outcome['error']=='DeadlineExceeded',outcome.get('error')
        pin=check(job,arm,outcome)
        before=files(d)
        audit,reopen=call(exe,d,job,arm,0,'audit')
        assert audit['ok'] and before==files(d)
        rows=outcome['rows']
        if arm=='group':
            assert audit['rows']==rows and audit['root']==outcome['root'] and audit['calls']==0
            assert audit['pending']==outcome['pending']
            assert outcome['committed']==len(rows) and len(rows) in (0,n)
            held=outcome['pending']
            ledger=outcome['calls']
            eligible=outcome['new_on_time']
            times={key:outcome[k]-FIRST-n+1 if outcome[k] is not None else None
                   for key,k in [('loaded_us','loaded'),('granted_us','granted'),
                                 ('computed_us','computed'),('published_us','published')]}
        else:
            assert audit['final']==outcome['final'] and len(rows)==audit['final']['sequence']
            assert audit['pending']==outcome['pending']
            held=outcome['pending_grants'] or 0
            ledger=sum(row['calls'] for row in rows)
            eligible=all(z['eligible'] and not z['deadline_exceeded'] for z in rows)
            times={}
        # Completion including process start, serialization and shutdown.
        # No partial result counts as a finished task.
        timely=bool(eligible and len(rows)==n and elapsed+n-1<2_000_000)
        return dict(arm=arm,n=n,preinitialized=warm,preinit_us=init,elapsed_us=elapsed,
                    reopened_us=reopen,committed=len(rows),pending_grants=held,
                    reported_evaluations=ledger,reported_unknown=held,
                    correct_prefix_sha=pin,latest=rows[-1]['after'] if rows else None,
                    error=outcome['error'],on_time_task=timely,
                    file_bytes=sum(map(len,before.values())),
                    queue_us=sum(r['queue_us'] for r in rows),**times)


def aggregate(trials):
    result=[]
    for pre in (False,True):
        for n in sorted({t['n'] for t in trials}):
            for arm in ('serial','group'):
                rows=[r for r in trials if r['arm']==arm and r['preinitialized']==pre and r['n']==n]
                if not rows:continue
                span=sum(r['elapsed_us'] for r in rows)
                ok=sum(r['on_time_task'] for r in rows)
                state=sum(r['committed'] for r in rows)
                result.append(dict(n=n,arm=arm,pre=pre,runs=len(rows),
                    median_us=statistics.median(r['elapsed_us'] for r in rows),
                    coldest_us=max(r['elapsed_us'] for r in rows),
                    confirmed_states=state,complete_tasks=sum(r['committed']==n for r in rows),
                    on_time_tasks=ok,states_per_s=round(state*1e6/span,3),
                    on_time_events_per_s=round(ok*n*1e6/span,3)))
    return result


def abrupt(root,exe,stage):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        d=Path(tmp)
        job=tape(6)
        # Prebuild empty files before event arrival. The same event epoch
        # continues across the prefix process and the second launch.
        init,_=call(exe,d,job,'group',0,'audit')
        assert init['ok']
        began=time.monotonic_ns()
        # First make a genuinely committed prefix when this filesystem permits.
        first,elapsed=call(exe,d,job,'group',2)
        if not first['ok'] or elapsed>=1_650_000:
            return dict(reached=False,stage=stage,why='prefix unavailable within test window',
                        elapsed_us=elapsed,error=first['error'])
        check(job,'group',first)
        anchor=first['root']
        marker,stop_time=call(exe,d,job,'group',4,stage,FIRST+5+(time.monotonic_ns()-began+999)//1000)
        if marker.get('barrier')!=stage:
            return dict(reached=False,stage=stage,why='deadline before barrier',
                        elapsed_us=elapsed+stop_time,error=marker['error'])
        snapshot=files(d)
        z,_=call(exe,d,job,'group',0,'audit')
        assert z['ok'] and z['calls']==0 and snapshot==files(d)
        check(job,'group',z)
        assert z['rows'][:2]==first['rows']
        late=FIRST+5+(time.monotonic_ns()-began+999)//1000
        test,_=call(exe,d,job,'group',4,'run',late)
        assert not test['ok'] and test['calls']==0 and files(d)==snapshot
        if stage=='published':
            assert len(z['rows'])==6 and z['pending']==0 and z['anchor_sequence']==4
        else:
            assert len(z['rows'])==2 and z['pending']==4 and z['anchor_sequence']==3
            assert test['error']=='InferencePending'
        altered=tape(6)
        altered['events'][-1]['pitch']=(altered['events'][-1]['pitch']+1)%7
        wrong,_=call(exe,d,altered,'group',0,'audit')
        assert not wrong['ok'] and files(d)==snapshot
        return dict(reached=True,stage=stage,actual_evaluations=marker['observed']['calls'],
                    recovered_prefix=len(z['rows']),pending=z['pending'],calls_on_open=0,
                    first_anchor=anchor,blocked_retry=test['error'],rejected_altered=wrong['error'])


def mutation(root,exe):
    job=tape(6)
    results={}
    with tempfile.TemporaryDirectory(dir=root) as d:
        path=Path(d)
        pre,_=call(exe,path,job,'group',0,'audit')
        prior=files(path)
        z,_=call(exe,path,job,'group',6)
        if not z['ok']:return dict(unavailable=z['error'])
        valid=files(path)
        log=next(k for k in valid if k.endswith('journal'))
        wit=next(k for k in valid if k.endswith('witness'))
        for name,a,b in [('terminal_cut',valid[log][:-1],valid[wit]),
                         ('no_anchor',valid[log],valid[wit][:-112]),
                         ('history_missing',prior[log],valid[wit]),
                         ('row_changed',valid[log][:-100]+bytes([valid[log][-100]^1])+valid[log][-99:],valid[wit])]:
            with tempfile.TemporaryDirectory(dir=root) as new:
                q=Path(new)
                (q/log).write_bytes(a);(q/wit).write_bytes(b)
                before=files(q)
                check_result,_=call(exe,q,job,'group',0,'audit')
                assert not check_result['ok'] and before==files(q)
                results[name]=check_result['error']
    return results


def main(exe,sizes=(1,6,36),repeats=3,smoke=False):
    # All journal files reside in a newly created child of this workspace.
    # For the reported trial HERE is a regular disk-backed temporary directory.
    trials=[];failures=[]
    with tempfile.TemporaryDirectory(prefix='timed-disk-',dir=HERE) as root:
        for repeat in range(repeats):
            for j,n in enumerate(sizes):
                for warm in (False,True):
                    data=tape(n)
                    sample=[]
                    for arm in (['serial','group'] if (j+repeat+warm)%2==0 else ['group','serial']):
                        sample.append(trial(root,exe,data,arm,warm))
                    if sample[0]['committed']==sample[1]['committed']:
                        assert sample[0]['latest']==sample[1]['latest']
                        assert sample[0]['correct_prefix_sha']==sample[1]['correct_prefix_sha']
                    trials.extend(sample)
        if not smoke:
            for mode in ('grant','mid','computed','published'):
                failures.append(abrupt(root,exe,mode))
            corrupt=mutation(root,exe)
        else:corrupt={}
    return dict(description='new regular workspace files, fresh process per operation',
        intervals_us=1,earliest_deadline_us=2_000_000,queue_limit_us=1_000_000,dt_origin=FIRST,
        input_sha256=EXPECTED_SHA,service_actions=0,summary=aggregate(trials),
        trials=trials,crashes=failures,negative=corrupt)


if __name__=='__main__':
    if not __debug__:raise SystemExit('requires assertions')
    ap=argparse.ArgumentParser()
    ap.add_argument('--smoke',action='store_true')
    ap.add_argument('--executables',type=Path,default=HERE/'target/release/examples')
    args=ap.parse_args()
    limits=dict(sizes=(6,),repeats=1,smoke=True) if args.smoke else {}
    print(json.dumps(main(args.executables.resolve(),**limits),sort_keys=True,indent=2))
