"""Crash/competition experiments for the numerical Cell profile. No effects.

Use Python 3.10+ with assertions enabled on a local Unix test host. Each
journal belongs to a newly created temporary directory of this process.
"""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
EXE=HERE/'target'/'debug'/'examples'/'av_pure'
PERM=[1,2,7,6,5,3,4]
Q=1<<24
LOG='av-pure-v1.journal'
WIT='av-pure-v1.witness'


def job(event=1,pitch=2,generation=1,permutation=None):
    return dict(generation=generation,permutation=permutation or PERM,
                events=[dict(id=event,pitch=pitch)])


def onehot(pitch,permutation=PERM):
    return [Q*int(j==permutation[pitch]) for j in range(1,9)]


def pair(path):
    return {k:(path/k).read_bytes() for k in (LOG,WIT)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def info(files):
    return {name:dict(size=len(data),sha256=sha(data)) for name,data in files.items()}


def run(path,mode,q=None,ok=True):
    proc=subprocess.run([EXE,mode],cwd=path,input=json.dumps(q or job()),
                        capture_output=True,text=True,timeout=25)
    assert proc.returncode in (0,2) and not proc.stderr,(mode,proc.returncode,proc.stderr[-500:])
    result=json.loads(proc.stdout)
    assert result['ok']==(proc.returncode==0) and (ok is None or ok==result['ok']),(mode,result)
    return result


def reject(path,mode,q=None):
    before=pair(path)
    result=run(path,mode,q,False)
    assert pair(path)==before and result.get('calls',0)==0,(mode,result)
    return result['error']


def crash(path,stage,q=None,contend=False):
    # Terminate only our child, after an explicit observer barrier. No PID
    # lookup, service, worker API or window is involved.
    with subprocess.Popen([EXE,'pause_'+stage],cwd=path,stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) as p:
        try:
            p.stdin.write(json.dumps(q or job()))
            p.stdin.close()
            with selectors.DefaultSelector() as sel:
                sel.register(p.stdout,selectors.EVENT_READ)
                assert sel.select(timeout=20),'observer timeout'
            line=p.stdout.readline()
            assert line,('child exited',p.stderr.read()[-500:])
            observed=json.loads(line)
            assert observed.get('barrier')==stage,observed
            if contend:
                observed['concurrent_retry_error']=reject(path,'retry',q)
            assert p.poll() is None
        finally:
            if p.poll() is None:p.kill()
            code=p.wait(timeout=20)
        assert code==-signal.SIGKILL
        return observed


def final(state,n,number=1):
    assert state['ok'] and not state['pending'] and state['state']['sequence']==number
    assert state['state']['revision']==number
    cost=state['ledger']
    assert cost['issued']==n and cost['completed']==[1,n] and cost['committed']
    assert cost['reserve_macs']==63*n and cost['confirmed_macs']==63
    assert cost['unknown']==n-1 and cost['max_duplicate']==n-1
    assert cost['last_wait_us']>=100000*n and cost['last_infer_us'] is not None
    assert state['decision']['deny_all']
    return cost


def ambiguous(root,stage):
    p=root/stage;p.mkdir()
    run(p,'reserve')
    marker=crash(p,stage)['observed']
    assert marker['calls']==int(stage=='after')
    if stage=='after':assert marker['drive']==onehot(2) and marker['observer_wait_us']>=100000 and marker['observer_inference_us']>=0
    files=pair(p)
    state=run(p,'status')
    assert pair(p)==files and state['state']['sequence']==0 and state['pending']
    c=state['ledger']
    assert c['completed']==[0,1] and c['last_wait_us'] is None and c['last_infer_us'] is None
    errors={k:reject(p,k) for k in ['stop','legacy','readback','commit','late','wrong_map','regress','stale_hold']}
    errors.update(generation=reject(p,'retry',job(generation=2)),
                  head=reject(p,'retry',job(permutation=[2,1,7,6,5,3,4])),
                  source=reject(p,'retry',job(pitch=4)),
                  operation=reject(p,'retry',job(event=2)))
    retry=run(p,'retry')
    c2=final(retry,2)
    assert retry['calls']==1 and retry['decision']['drive']==onehot(2)
    committed=pair(p)
    repeated=run(p,'retry')
    assert final(repeated,2)==c2 and repeated['decision']['replay'] and repeated['calls']==0
    assert pair(p)==committed and repeated['decision']==dict(retry['decision'],replay=True)
    errors['different_committed_request']=reject(p,'retry',job(pitch=3))
    return files,dict(observer=marker,pre_cost=c,post_cost=c2,post_state=retry['state'],
                      observed_forwards=marker['calls']+retry['calls'],rejected=errors,
                      exact_echo_no_journal_change=True)


def durable(root,stage):
    p=root/stage;p.mkdir()
    run(p,'reserve')
    b=crash(p,stage)['observed']
    assert b['calls']==1
    pre=pair(p)
    z=run(p,'status')
    assert z['ledger']['completed']==[1,1] and z['ledger']['committed']==(stage=='commit')
    assert z['state']['sequence']==int(stage=='commit')
    err={s:reject(p,s) for s in ('force','stop','wrong_map','readback')}
    if stage=='result':
        err['before_finish']=reject(p,'early')
        err['changed_source']=reject(p,'retry',job(pitch=0))
    r=run(p,'retry')
    assert r['calls']==0 and r['decision']['drive']==onehot(2)
    assert r['decision']['replay']==(stage=='commit')
    if stage=='commit':
        assert pair(p)==pre and r['decision']==dict(b['decision'],replay=True)
    return dict(recovery_head_calls=0,cost=final(r,1),state=r['state'],rejected=err,
                exact_echo=r['decision']['replay'])


def limited(root,stage):
    p=root/('limit_'+stage);p.mkdir()
    run(p,'reserve')
    n=sum(crash(p,stage)['observed']['calls'] for _ in range(3))
    assert n==3*int(stage=='after')
    err=reject(p,'retry')
    assert err=='CapacityExceeded',err
    z=run(p,'status')
    assert z['pending'] and z['state']['sequence']==0
    c=z['ledger']
    assert c['completed']==[0,3] and c['unknown']==3 and c['reserve_macs']==189
    assert c['max_duplicate']==2 and c['confirmed_macs']==0
    return pair(p),dict(observed_forwards=n,cost=c,refused_fourth=err)


def competition(root):
    p=root/'competition';p.mkdir()
    run(p,'reserve')
    locked=crash(p,'after',contend=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as tasks:
        rows=list(tasks.map(lambda _:run(p,'retry',ok=None),range(6)))
    successes=[r for r in rows if r['ok']]
    failures=[r['error'] for r in rows if not r['ok']]
    assert successes and sum(r['calls'] for r in successes)==1,rows
    assert all(f==locked['concurrent_retry_error'] for f in failures),failures
    r=run(p,'retry')
    c=final(r,2)
    assert all(z['state']==r['state'] and z['ledger']==c for z in successes)
    assert sum(not z['decision']['replay'] for z in successes)==1
    assert r['decision']['replay'] and r['calls']==0
    return dict(while_locked=locked['concurrent_retry_error'],contenders=len(rows),
                busy=len(failures),echoes=len(successes)-1,new_commits=1,
                observed_forwards_before=1,observed_forwards_during=1,cost=c)


def negative(root):
    out={}
    for mode in ['legacy','stop']:
        p=root/mode;p.mkdir()
        run(p,'reserve')
        a=run(p,mode,ok=mode=='stop')
        out[mode]=dict(original_error=a['error'],retry_error=reject(p,'retry'),
                       commit_error=reject(p,'commit'))
        z=run(p,'status')
        assert z['pending'] and z['ledger'] is None and not z['state']['sequence']
    p=root/'past_due';p.mkdir()
    run(p,'reserve')
    crash(p,'result')
    r=run(p,'late_commit')
    assert r['calls']==0 and r['decision']['candidate']=='abstain'
    out['late_durable']=dict(decision='abstain',cost=final(r,1))
    # Preserve a complete new frame, give only the previous witness to
    # an independent copy. The native gate must refuse to auto-promote it.
    for case,prior,full in [('grant','reservation','before'),('result','before','result')]:
        copied=[]
        for stage in (full,prior):
            p=root/('cut_'+case+'_'+stage);p.mkdir()
            run(p,'reserve')
            if stage!='reservation':crash(p,stage)
            copied.append(pair(p))
        raw,partial=copied
        assert raw[LOG].startswith(partial[LOG]) and raw[WIT].startswith(partial[WIT])
        p=root/('missing_'+case);p.mkdir()
        (p/LOG).write_bytes(raw[LOG]);(p/WIT).write_bytes(partial[WIT])
        out[case+'_missing_witness']=reject(p,'retry')
        assert out[case+'_missing_witness']=='CommitUncertain'
        p=root/('short_'+case);p.mkdir()
        (p/LOG).write_bytes(partial[LOG]);(p/WIT).write_bytes(raw[WIT])
        out[case+'_missing_history']=reject(p,'retry')
        assert out[case+'_missing_history']=='AcknowledgedHistoryMissing'
    return out


def lost_ack(root):
    out={}
    for n,stage in enumerate(('issue','result','commit'),2):
        p=root/('lost_'+stage);p.mkdir()
        run(p,'reserve')
        observed=run(p,'lose_'+stage,ok=False)
        assert observed['error']=='CommitUncertain' and observed['lose_ack']==n,observed
        assert observed['calls']==int(n!=2)
        before=pair(p)
        status=run(p,'status')
        assert pair(p)==before
        state=status['ledger']
        assert state['issued']==1 and state['committed']==(n==4)
        assert state['completed']==[int(n!=2),1]
        z=run(p,'retry')
        assert z['calls']==int(n==2)
        assert z['decision']['replay']==(n==4)
        if n==4:assert before==pair(p)
        out[stage]=dict(caller_observed=observed,recovered_before_retry=state,
                        retry_evaluations=z['calls'],post=final(z,1+int(n==2)))
    tight=root/'tight';tight.mkdir()
    run(tight,'reserve')
    out['tight_capacity']=reject(tight,'tight')
    assert out['tight_capacity']=='CapacityExceeded'
    run(tight,'stop')
    return out


def trajectory(root,faults):
    p=root/('trajectory'+str(int(faults)));p.mkdir()
    previous=[0]*8
    rows=[]
    calls=charges=confirmed=0
    for i,pitch in enumerate(range(7),1):
        q=job(i,pitch)
        run(p,'reserve',q)
        n=1
        if faults:
            stage=('before','after','result','commit')[(i-1)%4]
            calls+=crash(p,stage,q)['observed']['calls']
            n+=int(stage in ('before','after'))
        next_state=run(p,'retry',q)
        c=final(next_state,n,i)
        decision=next_state['decision']
        assert decision['drive']==onehot(pitch) and decision['prediction']==previous
        previous=next_state['state']['trace_q24']
        assert decision['after']==next_state['state']['checkpoint']
        if rows:assert decision['before']==rows[-1]['after']
        rows.append({k:decision[k] for k in ['drive','prediction','candidate','after']})
        calls+=next_state['calls']
        charges+=c['reserve_macs']
        confirmed+=c['confirmed_macs']
    data=pair(p)
    old=run(p,'retry',job(1,0))
    assert old['decision']['replay'] and old['decision']['after']==rows[0]['after']
    assert old['calls']==0 and pair(p)==data and old['state']==next_state['state']
    return rows,dict(events=len(rows),observed_forwards=calls,reserved_macs=charges,
                     confirmed_macs=confirmed,observed_macs=63*calls,
                     candidates=[r['candidate'] for r in rows],
                     trajectory_sha256=sha(json.dumps(rows,sort_keys=True).encode()))


def main(root):
    assert __debug__ and os.name=='posix' and EXE.is_file()
    a,b=ambiguous(root,'before'),ambiguous(root,'after')
    assert a[0]==b[0] and a[1]['post_state']==b[1]['post_state']
    c,e=limited(root,'before'),limited(root,'after')
    assert c[0]==e[0]
    durable_runs={stage:durable(root,stage) for stage in ('result','commit')}
    assert all(r['state']==a[1]['post_state'] for r in durable_runs.values())
    baseline,restarting=trajectory(root,False),trajectory(root,True)
    assert baseline[0]==restarting[0]
    return dict(scope='pure-pitch-v1 offline numerical profile only; no effects, no monetary billing',
                mechanism='SIGKILL own child after flushed observer barrier; restart from journal and witness',
                first_prefix_equal=True,first_prefix=info(a[0]),after_one=dict(before=a[1],after=b[1]),
                three_prefixes_equal=True,third_prefix=info(c[0]),exhausted=dict(before=c[1],after=e[1]),
                durable=durable_runs,competition=competition(root),negative=negative(root),lost_ack=lost_ack(root),
                trajectory_equal=True,baseline=baseline[1],restarting=restarting[1])


if __name__=='__main__':
    if not __debug__:raise SystemExit('requires assertions')
    with tempfile.TemporaryDirectory(prefix='offline-numerical-cell-') as d:
        report=main(Path(d))
    print(json.dumps(report,sort_keys=True,indent=2))
