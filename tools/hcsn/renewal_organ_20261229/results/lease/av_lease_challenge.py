"""Additional real-clock challenge cases on the local numerical profile."""
from pathlib import Path
import json
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from av_lease_check import FIRST, check, files, identity, invoke, preopen, tape, us


def calibrated_wait(start,target_us):
    while us(start)<target_us:
        time.sleep(max(0,(target_us-us(start))*1e-6))


def late(root,k,extra_us):
    job=tape(3,k)
    d,_=preopen(root,job)
    base=FIRST+2
    started=time.monotonic_ns()
    crash,_=invoke(d,job,3,'computed',base)
    if 'barrier' not in crash:
        return dict(hit=False,reason=crash.get('error'))
    key=crash['observed']['key']
    prior=files(d)
    calibrated_wait(started,extra_us+crash['clock']-base)
    actual=us(started)
    result,_=invoke(d,job,3,'retry_run',base+actual,key)
    assert result['error']=='DeadlineExceeded' and not result['calls']
    assert files(d)==prior and result['charged_slots']==3 and result['pending']==3
    return dict(hit=True,evaluated_before=crash['observed']['calls'],real_age_us=actual,
                error=result['error'],same_files=True,post_calls=result['calls'])


def budget(root,k,terminal):
    job=tape(3,k)
    d,_=preopen(root,job)
    base=FIRST+2
    start=time.monotonic_ns()
    key='';prior_key='';total=0;events=[];stale=None
    for i in range(3):
        mode='computed' if i==0 else ('retry_run' if i==2 and terminal else 'retry_computed')
        row,_=invoke(d,job,3,mode,base+us(start),key)
        if 'barrier' in row:
            observed=row['observed']
            assert observed['permits']==i+1 and observed['slots']==(i+1)*3
            total+=observed['calls']
            prior_key,key=key,observed['key']
            events.append('killed_after_3')
            if i==1:
                before=files(d)
                bad,_=invoke(d,job,3,'retry_run',base+us(start),prior_key)
                assert bad['error']=='OperationConflict' and not bad['calls'] and before==files(d)
                stale=bad['error']
        else:
            total+=row['calls']
            events.append(row['error'] or 'committed')
            if row['ok']:
                assert terminal and i==2 and row['committed']==3
                check(job,'group',row)
            else:assert row['error']=='DeadlineExceeded'
            break
    before=files(d)
    audit,_=invoke(d,job,0,'locked_audit',base+us(start))
    assert audit['calls']==0
    test,_=invoke(d,job,3,'retry_run',base+us(start),identity(audit))
    assert not test['ok'] and test['calls']==0 and before==files(d)
    slots=audit['charged_slots']
    if events[-1]=='committed':assert test['error']=='InferencePending'
    if events==['killed_after_3']*3:assert test['error']=='CapacityExceeded'
    assert audit['committed']<=total<=slots
    return dict(events=events,stale_ancestor=stale,slots=slots,observed=total,
                states=audit['committed'],pending=audit['pending'],
                head_mac_bounds=[63*audit['committed'],63*slots],observed_macs=63*total,
                final_retry=test['error'])


def delayed_consumer(root):
    job=tape(3,16)
    d,_=preopen(root,job)
    base=FIRST+2
    t=time.monotonic_ns()
    row,_=invoke(d,job,3,'run',base)
    elapsed=us(t)
    calibrated_wait(t,2_005_000)
    arrived=us(t)
    preview=bool(row['new_on_time'] and arrived+2<2_000_000)
    assert not preview
    return dict(worker_wall_us=elapsed,worker_verified_on_time=row['new_on_time'],
                real_consumer_us=arrived,allow_preview=preview,device_calls=0)


if __name__=='__main__':
    if not __debug__:raise SystemExit('requires assertions')
    results={}
    for label,fn,args in [('third_accept',budget,(4,True)),('third_lost',budget,(5,False)),
                          ('queue',late,(10,1_200_000)),('deadline',late,(11,2_045_000)),
                          ('consumer',delayed_consumer,())]:
        with tempfile.TemporaryDirectory(dir=HERE,prefix='lease-clock-') as root:
            results[label]=fn(root,*args)
    print(json.dumps(results,sort_keys=True,indent=2))
