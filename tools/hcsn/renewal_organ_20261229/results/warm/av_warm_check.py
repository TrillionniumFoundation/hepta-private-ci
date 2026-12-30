#!/usr/bin/env python3
"""Drive the private synthetic fixture on ordinary disk under a new empty directory."""
from pathlib import Path
from contextlib import contextmanager
import json, os, tempfile, subprocess, time, selectors, sys, hashlib, statistics

HERE=Path(__file__).resolve().parent
BINARY=HERE/'target/release/examples/av_warm'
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
                check(sel.select(50),'barrier wait timeout')
                line=p.stdout.readline()
            if line and 'barrier' in json.loads(line):
                mark=json.loads(line)
                check(mark['barrier']==mode,mark)
                return p,mark['observed']
            raise RuntimeError(line or p.stderr.read())
        out,err=p.communicate(data,timeout=50)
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


def fresh(path,j,phase,batch,cut='run'):
    # Both arms start the same setup and pipe protocol in a fresh private
    # directory. No pitch, clock of arrival or UI event is in the static plan.
    plan={k:v for k,v in j.items() if k not in ('pitch','at')}
    start=MONO()
    p=subprocess.Popen([BINARY,':'.join((phase,batch,cut)),str(start),OPT],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,cwd=path,env=dict(os.environ,TMPDIR=str(HERE)),text=True)
    def message(data):
        p.stdin.write(json.dumps(data)+'\n');p.stdin.flush()
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout,selectors.EVENT_READ);check(sel.select(50),'timeout')
            line=p.stdout.readline();check(line,p.stderr.read() if not line else 'unexpected empty output')
        return json.loads(line)
    try:
        ready=message(plan)
        seen=MONO()
        check(ready['ready'],ready)
        j['at']=ready['at']
        check(j['at']==(start+ready['owner_setup_us'] if phase=='warm' else start),ready)
        result=message(j['pitch'])
        end=MONO()
        r={'phase':phase,'batch':batch,'arm':j['arm'],'generation':j['generation'],'pitch':j['pitch'],
           'expected':j['permutation'][j['pitch']],'setup_us':ready['owner_setup_us'],
           'setup_seen_us':seen-start,'arrival_to_read_us':end-j['at'],'total_to_read_us':end-start}
        if 'barrier' in result:
            check(cut==result['barrier'],result)
            r['mark']=result['observed']
            p.kill();p.communicate(timeout=5);check(p.returncode==-9,p.returncode)
            return r
        out,err=p.communicate(timeout=5)
        check(not out and not err and p.returncode in (0,2) and result['service_actions']==0,(out,err,p.returncode,result))
        r['output']=result
        if result.get('proposal') is not None:
            result['source_to_observer_us']=r['arrival_to_read_us']
            if r['arrival_to_read_us']>=2_000_000:
                result['proposal']=None;result['ok']=False;result['error']='observer_late'
        if result.get('definition') is not None:
            r['audit']=a=invoke(path,j,'inspect')
            if result['ok']:valid(result,j,a)
            else:check(not result.get('proposal'),r)
        else:check(not result['ok'],r)
        return r
    except BaseException:
        if p.poll() is None:p.kill()
        p.communicate(timeout=5)
        raise

def timings(n=4):
    options=[('cold','serial'),('cold','joined'),('warm','serial'),('warm','joined')]
    rows=[]
    for k in range(n):
        for off in range(4):
            phase,batch=options[(off+k)%4]
            for arm in (('cell','neuron') if (off+k)%2==0 else ('neuron','cell')):
                j=job(k+1,arm,(2*k+1)%7)
                with private() as path:
                    rows.append(fresh(path,j,phase,batch))
    return rows

def summary(rows):
    result={}
    for arm in ('cell','neuron'):
        for phase in ('cold','warm'):
            for batch in ('serial','joined'):
                group=[x for x in rows if (x['arm'],x['phase'],x['batch'])==(arm,phase,batch)]
                if not group:continue
                def med(v):
                    return statistics.median(v) if v else None
                times=[w['output'].get('timing',{}) for w in group]
                owner=[x['owner_done']-x['owner_start'] for x in times if 'owner_done' in x]
                result['-'.join((arm,phase,batch))]={
                    'events':len(group),'proposals':sum(w['output']['ok'] for w in group),
                    'rejections':[w['output']['error'] for w in group if not w['output']['ok']],
                    'forward_count':sum(w['output'].get('calls',0) for w in group),
                    'setup_median':med([w['setup_seen_us'] for w in group]),
                    'arrival_median':med([w['arrival_to_read_us'] for w in group]),
                    'total_median':med([w['total_to_read_us'] for w in group]),
                    'owner_completed':len(owner),'owner_median':med(owner),
                    'native_exec_median':med([x['native_execution'] for x in times if 'native_execution' in x])}
    return result

def crash(cut,arm,interrupt):
    with private() as path:
        j=job(8,arm,4)
        row=fresh(path,j,'warm','joined',cut)
        row['cut']=cut
        if 'mark' not in row:
            row['missed_cut']=True
            return row
        mark=row['mark']
        row['initial_audit']=a=invoke(path,j,'inspect')
        if cut=='stop_joined':
            check(a.get('error')=='never_initialized',a)
            row['cancel']=invoke(path,j,'revoke')
            row['missing']=rejected(invoke(path,j,'fence','not-an-anchor'),'never_initialized')
            return row
        check(a['ok'] and a['state']=='Assigned',a)
        if cut=='stop_lease':
            row['cancel']=invoke(path,j,'revoke')
            row['known']=rejected(invoke(path,j,'fence',a['anchor']),'committed_requires_drain')
            row['drain']=v=invoke(path,j,'drain')
            check(v['drained'] and v['calls']==0 and v['proposal'] is None,v)
            return row
        check(mark['calls']==int(cut=='stop_computed') and a['outstanding']==1 and a['slots']==1 and
              a['lease']==0 and not a['typed'] and a['anchor']==mark['anchor'],row)
        anchor=mark['anchor']
        row['active_refusal']=rejected(invoke(path,j,'fence',anchor),'not_retired')
        row['cancel']=a=invoke(path,j,'revoke')
        check(a['state']=='Cancelling',a)
        row['wrong_anchor']=rejected(invoke(path,j,'fence','old-'+anchor),'stale_lease_anchor')
        row['wrong_task']=rejected(invoke(path,{**j,'task':44},'fence',anchor),'not_retired')
        if interrupt:
            row['interrupted']=stop_fence(path,j,anchor)
            row['intermediate']=v=invoke(path,j,'inspect')
            check(v['state']=='Cancelling' and v['usage']==0 and v['outstanding']==0 and v['fenced']==anchor,v)
            row['next_before']=n=job(9,'cell',3)
            row['next_before']={'generation':n['generation']}
            iv=install(path,n);check(not iv['admitted'],iv)
            row['held']=rejected(invoke(path,n,'run_joined'),'previous_request_held')
        row['closed']=v=invoke(path,j,'fence',anchor)
        check(v['closed_permission'] and v['calls']==0 and not v['terminal_observed'] and
              v['charge']==63 and v['unknown_forward_count']==[0,1] and not v['idempotent'],v)
        row['reclosed']=b=invoke(path,j,'probe_fence',anchor)
        check(b['idempotent'] and b['check_no_grant'] and b['revision']==v['revision'],b)
        row['final_audit']=a=invoke(path,j,'inspect')
        check(a['ok'] and a['state']=='Indeterminate' and not a['typed'] and a['fenced']==anchor and
              a['closed_permission'] and a['outstanding']==0 and a['lease']==0 and a['usage']==63,a)
        row['old_retry']=rejected(invoke(path,j,'retry',anchor),'inactive')
        # A fresh epoch must re-open and verify the retired permit and usage;
        # no timed-out request is refreshed or resubmitted in the same epoch.
        z=job(10,'cell',6)
        row['new_install']=i=install(path,z)
        check(i['admitted'],i)
        row['new_result']=v=invoke(path,z,'run_joined')
        row['new_audit']=a=invoke(path,z,'inspect')
        if v['ok']:valid(v,z,a)
        else:check(not v.get('proposal'),v)
        # Move ONLY a fixture-owned artifact out of this test's temporary
        # directory. An absent witness must block the next handoff.
        w=path/f"g{j['generation']}-cell.witness"
        with private() as p2:
            hold=p2/'saved';w.rename(hold)
            try:
                t=job(11,'cell')
                row['missing_witness_install']=bad=install(path,t)
                check(not bad['admitted'],bad)
                row['missing_witness_run']=bad=invoke(path,t,'run_joined')
                check(not bad['ok'] and not bad.get('calls') and not bad.get('proposal'),bad)
            finally:hold.rename(w)
        return row

def stop_fence(path,j,anchor):
    p,mark=invoke(path,j,'stop_fence',anchor,wait=True)
    try:
        bad=invoke(path,j,'inspect')
        check(bad.get('error')=='WriterUnavailable',bad)
        mark['rival']=bad['error']
    finally:
        p.kill();p.communicate(timeout=5);check(p.returncode==-9,p.returncode)
    return mark

def crashes():
    trials=[]
    for cut,arm,interrupt in [('stop_grant','cell',True),('stop_computed','cell',False),
                     ('stop_grant','neuron',False),('stop_computed','neuron',True),
                     ('stop_joined','cell',False),('stop_lease','cell',False)]:
        x=crash(cut,arm,interrupt);trials.append(x)
    return dict(rows=trials,summary=dict(misses=sum('missed_cut' in x for x in trials),
         sealed=sum('closed' in x for x in trials),before_accounting_kills=sum('interrupted' in x for x in trials),
         visible_precrash_calls=sum(x['mark']['calls'] for x in trials if 'closed' in x),
         postcrash_calls=sum(x['closed']['calls'] for x in trials if 'closed' in x),
         debits=sum(x['closed']['charge'] for x in trials if 'closed' in x),
         successor_proposals=sum(x['new_result']['ok'] for x in trials if 'closed' in x)))

if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='timings':
        rows=timings();r=dict(rows=rows,summary=summary(rows))
    elif mode=='crashes':
        r=crashes()
    else: raise SystemExit('choose timings or crashes')
    r['sha256']=hashlib.sha256(BINARY.read_bytes()).hexdigest()
    print(json.dumps(r,sort_keys=True,indent=2))
