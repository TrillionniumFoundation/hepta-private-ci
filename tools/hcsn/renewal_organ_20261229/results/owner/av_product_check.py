#!/usr/bin/env python3
"""Drive the private synthetic fixture on ordinary disk under a new empty directory."""
from pathlib import Path
from contextlib import contextmanager
import json, os, tempfile, subprocess, time, selectors, sys, hashlib, statistics

HERE=Path(__file__).resolve().parent
BINARY=HERE/'target/release/examples/av_product_owner'
MONO=lambda:time.monotonic_ns()//1000
OPT='--opt-in-fixture'
def check(expr,detail):
    if not expr: raise AssertionError(detail)

def job(g=1,arm='cell',pitch=2,cap=2,age=0):
    return dict(generation=g,permutation=[(i+2*g)%7+1 for i in range(7)],subject=1,object=2,task=3,
                pitch=pitch,arm=arm,at=MONO()-age,max_attempts=cap)

@contextmanager
def private():
    with tempfile.TemporaryDirectory(dir=HERE,prefix='av-owner-') as tmp:
        yield Path(tmp)

def invoke(path,j,mode='run',flag='',wait=False):
    start=MONO()
    p=subprocess.Popen([BINARY,mode,str(start),flag],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
        cwd=path,env=dict(os.environ,TMPDIR=str(HERE)),text=True)
    data=json.dumps(j)
    try:
        if wait:
            p.stdin.write(data);p.stdin.close();p.stdin=None
            with selectors.DefaultSelector() as sel:
                sel.register(p.stdout,selectors.EVENT_READ)
                check(sel.select(15),'barrier wait timeout')
                line=p.stdout.readline()
            if line and 'barrier' in json.loads(line):
                mark=json.loads(line)
                check(mark['barrier']==mode,mark)
                return p,mark['observed']
            raise RuntimeError(line or p.stderr.read())
        out,err=p.communicate(data,timeout=18)
        check(out.strip() and p.returncode in [0,2] and not err, [p.returncode,out,err])
        v=json.loads(out)
        check(v['ok']==(p.returncode==0) and v['service_actions']==0,v)
        v['process_us']=MONO()-start
        if v.get('proposal'):
            v['source_to_observer_us']=MONO()-j['at']
            if v['source_to_observer_us']>=2_000_000:
                v['proposal']=None;v['ok']=False;v['error']='observer_late'
        return v
    except BaseException:
        if p.poll() is None:p.kill()
        p.communicate(timeout=2)
        raise

def install(path,j):
    v=invoke(path,j,'install',OPT);check(v['ok'],v);return v

def stop(path,j,mode,race=False):
    p,mark=invoke(path,j,mode,wait=True)
    try:
        if race:
            v=invoke(path,j,'inspect')
            check(v.get('error')=='WriterUnavailable',v)
            mark['contender']=v['error']
    finally:
        p.kill();p.communicate(timeout=3)
        check(p.returncode==-9,p.returncode)
    return mark

def rejected(out,*errors):
    check(out.get('error') in errors and out.get('proposal') is None and out.get('calls',0)==0, out)
    return out['error']

def valid(result,j,audit,cost=63):
    check(result['ok'] and result['proposal']==j['permutation'][j['pitch']] and result['authority']=='deny_all',result)
    check(audit['ok'] and audit['state']=='Completed' and audit['typed'] and audit['calls']==0 and
          audit['lease']==1 and audit['usage']==cost and audit['quota']==j['max_attempts']*63 and
          audit[j['arm']+'_after']==result['after'] and audit['outstanding']==0,(result,audit))
    check(result['calls']==1 and audit['slots']==cost//63,(result,audit))
    check(result['source_to_observer_us']<2_000_000,result)

def simple(arm,k):
    with private() as path:
        j=job(k+1,arm,k)
        i=install(path,j)
        out=invoke(path,j)
        a=invoke(path,j,'inspect')
        row=dict(arm=arm,generation=j['generation'],pitch=k,expected=j['permutation'][k],installed=i,output=out,audit=a)
        if out['ok']:
            valid(out,j,a)
            row['duplicate']=rejected(invoke(path,j),'already_seen','queue_expired','expired')
        else:
            check('proposal' not in out or out['proposal'] is None,out)
        return row

def identity():
    with private() as path:
        j=job()
        negatives={'default':rejected(invoke(path,j),'inactive'),
                   'no_opt_in':rejected(invoke(path,j,'install'),'opt_in_required')}
        install(path,j)
        values=dict(subject=2,object=3,task=4,generation=2,pitch=3,permutation=job(2)['permutation'],arm='neuron',at=j['at']+1,max_attempts=3)
        for k,x in values.items():
            negatives[k]=rejected(invoke(path,{**j,k:x}),'inactive')
        negatives['wrong_revoke']=rejected(invoke(path,{**j,'object':8},'revoke'),'wrong_target')
        negatives['budget_range']=rejected(invoke(path,{**j,'max_attempts':4}),'invalid_job')
        negatives['bad_head']=rejected(invoke(path,{**j,'permutation':[1]*7}),'not_bijective')
        negatives['duplicate_epoch']=rejected(invoke(path,job(),'install',OPT),'generation_fence')
        a=invoke(path,j,'inspect');check(a['state']=='absent',a)
        return negatives

def obsolete():
    with private() as path:
        j=job(1);install(path,j)
        time.sleep(max(0,(j['at']+2_010_000-MONO())/1_000_000))
        late=rejected(invoke(path,j),'expired')
        old=rejected(invoke(path,j,'install',OPT),'expired')
        a=invoke(path,j,'inspect');check(a['state']=='absent',a)
        return dict(old=old,late=late,after=a)

def switch(mode):
    with private() as path:
        old=job(1,'cell')
        i=install(path,old)
        mark=stop(path,old,mode,race=mode=='stop_observed')
        before=invoke(path,old,'inspect')
        new=job(2,'neuron',4)
        ii=install(path,new)
        check(not ii['admitted'],ii)
        out=dict(marker=mark,installed=i,before=before,switched=ii,
          old_replay=rejected(invoke(path,old),'inactive'),
          gated=rejected(invoke(path,new),'previous_request_held'))
        if mode=='stop_observed':
            out['bad_worker']=rejected(invoke(path,old,'wrong_generation'),'AssignmentMismatch')
            out['over_tokens']=rejected(invoke(path,old,'over_tokens'),'UsageExceeded')
        retired=invoke(path,old,'retire');out['retire']=retired
        if mode=='stop_reserved':
            check(mark['calls']==0 and before['state']=='Reserved' and retired['state']=='Cancelled',out)
        elif mode=='stop_grant':
            check(before['slots']==1 and before['outstanding']==1 and retired['state']=='Cancelling',out)
            out['no_proof']=rejected(invoke(path,old,'drain'),'no_committed_row')
            out['no_retry']=rejected(invoke(path,old,'retry',mark['anchor']),'inactive')
            out['blocked']=rejected(invoke(path,new),'previous_request_held')
            out['after']=invoke(path,old,'inspect')
            check(out['after']['state']=='Cancelling' and out['after']['usage']==0,out)
            return out
        else:
            check(mark['calls']==1 and before['lease']==1 and before['typed']==(mode=='stop_observed') and retired['state']=='Cancelling',out)
            drain=invoke(path,old,'drain');out['drain']=drain
            check(drain['ok'] and drain['proposal'] is None and drain['calls']==0 and drain['charge']==63,drain)
            out['after']=invoke(path,old,'inspect')
            check(out['after']['state']=='Completed' and out['after']['typed'] and out['after']['usage']==63 and not out['after']['active'],out)
            out['drain_again']=rejected(invoke(path,old,'drain'),'not_in_flight')
        out['new_result']=r=invoke(path,new)
        out['new_audit']=audit=invoke(path,new,'inspect')
        if r['ok']: valid(r,new,audit)
        else:check('proposal' not in r or r['proposal'] is None,r)
        return out

def revocation():
    with private() as path:
        j=job()
        install(path,j)
        mark=stop(path,j,'stop_observed')
        out=dict(marker=mark)
        for k in ('revoke','revoke_again'):
            out[k]=invoke(path,j,'revoke')
            check(out[k]['state']=='Cancelling',out[k])
        out['resubmit']=rejected(invoke(path,j),'inactive')
        out['stale_epoch']=rejected(invoke(path,job(),'install',OPT),'generation_fence')
        out['settle']=invoke(path,j,'drain')
        out['closed']=invoke(path,j,'inspect')
        check(out['settle']['ok'] and out['closed']['state']=='Completed' and out['closed']['typed'] and not out['closed']['active'],out)
        z=job(2,'cell',6)
        out['reinstall']=install(path,z)
        out['new_result']=r=invoke(path,z)
        out['new_audit']=a=invoke(path,z,'inspect')
        if r['ok']: valid(r,z,a)
        else:check('proposal' not in r or r['proposal'] is None,r)
        return out

def retry(cap,mode='stop_computed'):
    with private() as path:
        j=job(cap=cap);install(path,j)
        mark=stop(path,j,mode);key=mark['anchor']
        out=dict(marker=mark)
        s=invoke(path,j,'retry','wrong-key')
        out['wrong_anchor']=rejected(s,'stale_lease_anchor','queue_expired','expired')
        out['result']=r=invoke(path,j,'retry',key)
        out['after']=a=invoke(path,j,'inspect')
        out['observed_forwards']=mark['calls']+r.get('calls',0)
        if cap==1:
            out['rejected']=rejected(r,'retry_budget','queue_expired','expired')
            check(a['slots']==1 and a['outstanding']==1 and a['state']=='Assigned' and not a['typed'],out)
        elif r['ok']:
            valid(r,j,a,126)
            out['after_replay']=rejected(invoke(path,j,'retry',key),'retry_forbidden','expired','queue_expired')
        else:check('proposal' not in r or r['proposal'] is None,r)
        return out

def challenge(call):
    failures=[]
    for _ in range(2):
        try:
            out=call()
            return dict(precondition_misses=failures,case=out)
        except RuntimeError as e:
            failure=json.loads(str(e))
            check(failure.get('error') in ('queue_expired','expired','InvalidTransition','DeadlineExceeded'),failure)
            failures.append(failure)
    return dict(precondition_misses=failures,case=None)

def test():
    rows=[simple(arm,k) for k in range(7) for arm in ('cell','neuron')]
    cases={}
    for label,call in [('binding',identity),('expiry',obsolete),('retry_denied',lambda:retry(1)),
                        ('retry_after_compute',lambda:retry(2)),('retry_after_grant',lambda:retry(2,'stop_grant')),
                        ('revocation',revocation)]+[(m,lambda m=m:switch(m)) for m in
                        ('stop_reserved','stop_grant','stop_lease','stop_observed')]:
        cases[label]=challenge(call)
    return rows,cases

def report(rows,cases):
    return dict(ordinary_disk=True,network=False,external_actions=0,
      executable_sha256=hashlib.sha256(BINARY.read_bytes()).hexdigest(),
      rows=rows,cases=cases,summary={
        'accepted':{arm:sum(r['output']['ok'] for r in rows if r['arm']==arm) for arm in ('cell','neuron')},
        'trials_per_arm':7,
        'rejections':[r['output']['error'] for r in rows if not r['output']['ok']],
        'cases_completed':[k for k,v in cases.items() if v['case'] is not None],
        'barrier_misses':sum(len(v['precondition_misses']) for v in cases.values()),
        'wall_us':[r['output'].get('source_to_observer_us') for r in rows]})
if __name__=='__main__':
    print(json.dumps(report(*test()),sort_keys=True,indent=2))
