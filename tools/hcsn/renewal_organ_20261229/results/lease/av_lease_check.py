"""Disk-backed numerical permit recovery and same-lock file readback.
No real device, external account or production service enters this workflow.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import statistics
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from av_disk_check import tape, files, check, GROUPS, EXPECTED_SHA, FIRST
EXE=ROOT/'target/release/examples/av_lease'
FAULTS={'grant','mid','computed','published','verified'}


def us(t):
    return (time.monotonic_ns()-t+999)//1000


def identity(row):
    return str(row['anchor_sequence'])+'-'+row['root']


def invoke(path,job,n,mode,base,key='',challenge=False):
    expected_stage=mode.removeprefix('retry_')
    cmd=[EXE,str(n),'1',str(base),mode,key]
    kw=dict(cwd=path,env=dict(os.environ,TMPDIR=str(path.parent)),
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    data=json.dumps(job)
    start=time.monotonic_ns()
    if expected_stage not in FAULTS:
        r=subprocess.run(cmd,input=data,timeout=90,**kw)
        elapsed=us(start)
        assert r.returncode in (0,2) and not r.stderr,(r.returncode,r.stderr[-400:])
        x=json.loads(r.stdout)
        assert x['ok']==(r.returncode==0)
        return x,elapsed
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,**kw) as child:
        try:
            child.stdin.write(data);child.stdin.close()
            with selectors.DefaultSelector() as sel:
                sel.register(child.stdout,selectors.EVENT_READ)
                assert sel.select(timeout=90),'barrier timeout'
            line=child.stdout.readline()
            assert line,child.stderr.read()[-300:]
            x=json.loads(line)
            reached=x.get('barrier')==expected_stage
            if reached:
                assert child.poll() is None
                if challenge:
                    before=files(path)
                    competitor,_=invoke(path,job,0,'audit',base+us(start))
                    assert competitor['error']=='Busy' and before==files(path)
                    x['contender']='Busy'
            else:assert not x['ok'],x.get('error')
        finally:
            if child.poll() is None:child.kill()
            code=child.wait(timeout=30)
        if reached:assert code==-signal.SIGKILL
    return x,us(start)


def preopen(root,job):
    d=Path(root)/'fixture';d.mkdir()
    seed,elapsed=invoke(d,job,0,'audit',FIRST)
    assert seed['ok'] and not seed['pending'] and seed['charged_slots']==0
    return d,elapsed


def same_state(a,b):
    for k in ['root','anchor_sequence','definition','rows','charged_slots','permits','first_grant',
              'last_grant','pending','committed']:
        assert a[k]==b[k],k


def matrix_trial(root,k):
    job=tape(len(GROUPS[str(k)][1]),k)
    n=len(job['events'])
    path,seed=preopen(root,job)
    start=FIRST+n-1
    launched=time.monotonic_ns()
    # The publication, lock-held read, and reopened read see the very same
    # receipt. Their relative validation costs do not require new forwards.
    primary,first_us=invoke(path,job,n,'run',start)
    delivered=us(launched)
    again,second_us=invoke(path,job,0,'audit',start+delivered)
    reopened=us(launched)
    assert primary['locked_check'] and not again['locked_check']
    assert primary['ok'] or primary['error']=='DeadlineExceeded'
    assert again['ok'] and not again['calls'] and not again['new_on_time']
    same_state(primary,again)
    check(job,'group',primary)
    locked_us=primary['check_end']-primary['check_start']
    assert 0<=locked_us<=first_us
    precondition=primary['new_on_time'] and primary['ok'] and primary['committed']==n
    return dict(child=k,n=n,init_us=seed,task_us=first_us,locked_us=locked_us,
        to_consumer_us=delivered,external_us=second_us,to_second_read_us=reopened,
        locked_timely=bool(precondition and delivered+n-1<2_000_000),
        plus_reopen_timely=bool(precondition and reopened+n-1<2_000_000),
        committed=primary['committed'],calls=primary['calls'],slots=primary['charged_slots'],
        pending=primary['pending'],error=primary['error'],root=again['root'])


def verify_copy(home,job,valid):
    log=next(k for k in valid if k.endswith('journal'))
    wit=next(k for k in valid if k.endswith('witness'))
    a,b=valid[log],valid[wit]
    result={}
    for key,x,y in [('missing_ack',a,b[:-112]),('cut',a[:-1],b),
                   ('changed_row',a[:-100]+bytes([a[-100]^1])+a[-99:],b),
                   ('missing_history',a[:40],b)]:
        with tempfile.TemporaryDirectory(dir=home) as d:
            path=Path(d)
            (path/log).write_bytes(x);(path/wit).write_bytes(y)
            prior=files(path)
            test,_=invoke(path,job,0,'locked_audit',FIRST)
            assert not test['ok'] and files(path)==prior
            result[key]=test['error']
    assert result['missing_ack']=='CommitUncertain' and result['missing_history']=='AcknowledgedHistoryMissing'
    return result


def trial_interruption(root,job,stage):
    path,init=preopen(root,job)
    n=len(job['events'])
    base=FIRST+n-1
    t=time.monotonic_ns()
    marker,stop=invoke(path,job,n,stage,base,challenge=stage=='verified')
    result=dict(stage=stage,n=n,child=job['generation'],reached='barrier' in marker,
                initial_us=stop,init_us=init,contender=marker.get('contender'))
    if not result['reached']:
        assert marker['error']=='DeadlineExceeded'
        return dict(result,reason=marker['error'],committed=marker['committed'],pending=marker['pending'])
    first_count=marker['observed']['calls']
    result['old_observed']=first_count
    if stage=='verified':
        seen,_=invoke(path,job,0,'audit',base+us(t))
        key=identity(seen)
    else:key=marker['observed']['key']
    retry,resume=invoke(path,job,n,'retry_run',base+us(t),key)
    consumer_time=us(t)
    old=files(path)
    audit,_=invoke(path,job,0,'locked_audit',base+us(t))
    assert old==files(path) and audit['ok'] and audit['calls']==0
    same_state(audit,retry)
    assert retry['committed'] in (0,n)
    if stage in ('verified','published'):
        assert retry['committed']==n and not retry['ok'] and not retry['calls']
        assert retry['error']=='InferencePending'
    else:
        assert retry['ok'] or retry['error']=='DeadlineExceeded'
        if retry['ok']:
            assert retry['calls']==n and retry['charged_slots']==2*n
            assert retry['committed']==n
    if retry['committed']:
        check(job,'group',retry)
        duplicate,_=invoke(path,job,n,'retry_run',base+us(t),identity(audit))
        assert not duplicate['ok'] and not duplicate['calls'] and old==files(path)
    actual=first_count+retry['calls']
    slots=retry['charged_slots']
    assert retry['committed']<=actual<=slots
    return dict(result,resumed_us=resume,retry_error=retry['error'],retry_calls=retry['calls'],
        observed_forwards=actual,committed=retry['committed'],pending=retry['pending'],permits_left=(
        3-retry['permits'] if retry['pending'] else 0),slots=slots,
        confirmed_macs=63*retry['committed'],observed_macs=63*actual,reserved_macs=63*slots,
        fresh_on_time=bool(retry['ok'] and retry['new_on_time'] and consumer_time+n-1<2_000_000),
        near_us=consumer_time)


def exhaustion(root,k):
    job=tape(1,k);p,_=preopen(root,job)
    base=FIRST;t=time.monotonic_ns()
    current='';keys=[];out=[]
    for position in range(1,5):
        frozen=files(p)
        x,elapsed=invoke(p,job,1,'grant' if position==1 else 'retry_grant',base+us(t),current)
        if 'barrier' in x:
            assert position<=3 and x['observed']['permits']==position
            assert x['observed']['slots']==position and x['observed']['calls']==0
            current=x['observed']['key']
            assert current not in keys
            keys.append(current)
            out.append(dict(index=position,granted=True,elapsed_us=elapsed))
            continue
        assert x['error']==('CapacityExceeded' if position==4 else 'DeadlineExceeded')
        assert not x['calls'] and files(p)==frozen
        out.append(dict(index=position,granted=False,elapsed_us=elapsed,error=x['error']))
        break
    audited,_=invoke(p,job,0,'locked_audit',base+us(t))
    assert audited['charged_slots']==len(keys) and not audited['committed']
    assert audited['permits']==len(keys) and not audited['calls']
    return dict(k=k,attempts=out,charged=len(keys),last_error=out[-1].get('error'),
                unresolved=audited['pending'],actual=0)


def wrong_probes(root,k):
    job=tape(3,k);p,_=preopen(root,job)
    base=FIRST+2;t=time.monotonic_ns()
    x,_=invoke(p,job,3,'grant',base)
    if 'barrier' not in x:
        return dict(reached=False,reason=x['error'])
    key=x['observed']['key']
    out={}
    old=files(p)
    other=tape(3,k)
    other['events'][1]['pitch']=(other['events'][1]['pitch']+1)%7
    for label,current,n,mode,stamp in [
        ('changed_input',other,3,'retry_run',key),('wrong_predecessor',job,3,'retry_run','0-'+'0'*64),
        ('wrong_size',job,2,'retry_run',key),('blind_retry',job,3,'run',''),
        ('expired',job,3,'retry_run',key)]:
        floor=base+us(t)+(2_000_000 if label=='expired' else 0)
        z,_=invoke(p,current,n,mode,floor,stamp)
        assert not z['ok'] and not z.get('calls',0) and files(p)==old,z.get('error')
        out[label]=z['error']
    assert out['wrong_predecessor']==out['wrong_size']=='OperationConflict'
    assert out['expired']=='DeadlineExceeded' and out['blind_retry']=='InferencePending'
    return dict(reached=True,rejections=out)


def perform(smoke=False):
    assert __debug__
    matrix=[];stops=[];bounds=[];corrupt=None;negative=None
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='owned-recovery-') as tmp:
        for k in (range(1,19) if not smoke else [1]):
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                m=matrix_trial(root,k)
                matrix.append(m)
                if corrupt is None and m['committed']:
                    group=tape(m['n'],k)
                    corrupt=verify_copy(tmp,group,files(Path(root)/'fixture'))
        for k,stage in enumerate((['grant','computed'] if smoke else
                ['grant','mid','computed','published','verified','grant','computed','computed']),1):
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                stops.append(trial_interruption(root,tape(3,k),stage))
        for k in ([11] if smoke else [11,12,13]):
            with tempfile.TemporaryDirectory(dir=tmp) as root:bounds.append(exhaustion(root,k))
        with tempfile.TemporaryDirectory(dir=tmp) as root:negative=wrong_probes(root,14)
    verified=[r for r in matrix if r['committed']==r['n']]
    summary=dict(runs=len(matrix),events=sum(r['n'] for r in matrix),published=len(verified),
                 timely_locked=sum(r['locked_timely'] for r in matrix),
                 timely_plus_reopen=sum(r['plus_reopen_timely'] for r in matrix),
                 published_states=sum(r['committed'] for r in matrix),
                 fresh_locked_events=sum(r['n'] for r in matrix if r['locked_timely']),
                 plus_reopen_events=sum(r['n'] for r in matrix if r['plus_reopen_timely']),
                 measured_forward=sum(r['calls'] for r in matrix),charged=sum(r['slots'] for r in matrix))
    if verified:
        summary.update(locked_median_us=statistics.median(r['locked_us'] for r in verified),
            reopen_median_us=statistics.median(r['external_us'] for r in verified),
            lock_faster=sum(r['locked_us']<r['external_us'] for r in verified))
    return dict(summary=summary,paired=matrix,crash=stops,exhaustion=bounds,
                rejections=negative,corrupt=corrupt,service_calls=0,
                input_sha=EXPECTED_SHA,mode='smoke' if smoke else 'full')


if __name__=='__main__':
    if not __debug__:raise SystemExit('requires assertions')
    p=argparse.ArgumentParser();p.add_argument('--smoke',action='store_true')
    print(json.dumps(perform(p.parse_args().smoke),sort_keys=True,indent=2))
