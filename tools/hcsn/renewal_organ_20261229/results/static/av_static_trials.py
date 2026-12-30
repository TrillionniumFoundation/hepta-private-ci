#!/usr/bin/env python3
"""Drive the private synthetic fixture on ordinary disk under a new empty directory."""
from pathlib import Path
from contextlib import contextmanager
import json, os, tempfile, subprocess, time, selectors, sys, hashlib, statistics

HERE=Path(__file__).resolve().parent
BINARY=HERE/'target/release/examples/av_static'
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

def invoke(path,j,mode='run',flag='',wait=False,exe=BINARY):
    start=MONO()
    p=subprocess.Popen([exe,mode,str(start),flag],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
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


def fresh(path,j,phase,batch,cut='run',exe=BINARY,signal=None):
    # Both arms start the same setup and pipe protocol in a fresh private
    # directory. No pitch, clock of arrival or UI event is in the static plan.
    plan={k:v for k,v in j.items() if k not in ('pitch','at')}
    start=MONO()
    p=subprocess.Popen([exe,':'.join((phase,batch,cut)),str(start),OPT],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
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
        if signal is not None:j['pitch']=signal()
        result=message(j['pitch'])
        end=MONO()
        r={'installation':ready.get('installation'),'setup':ready.get('setup'),'ready_definition':ready.get('definition'),'phase':phase,'batch':batch,'arm':j['arm'],'generation':j['generation'],'pitch':j['pitch'],
           'expected':j['permutation'][j['pitch']],'setup_us':ready['owner_setup_us'],
           'setup_seen_us':seen-start,'arrival_to_read_us':end-j['at'],'total_to_read_us':end-start}
        if ready.get('definition') and 'definition' in result:
            check(ready['definition']==result['definition'],'changed definition')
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
            r['audit']=a=invoke(path,j,'inspect',exe=exe)
            if result['ok']:valid(result,j,a)
            else:check(not result.get('proposal'),r)
        else:check(not result['ok'],r)
        return r
    except BaseException:
        if p.poll() is None:p.kill()
        p.communicate(timeout=5)
        raise


OLD=HERE/'target/release/examples/av_warm'
def plan(arm):
    j=job(4,arm)
    del j['at'],j['pitch']
    return j

def micro():
    with private() as p:
        data=invoke(p,plan('cell'),'micro',OPT)
    n=data['batch_size'];raw=data['batch_ns_head_then_request_digest']
    data['head_average_ns_per_call_min_median']=[op(x[0]/n for x in raw) for op in (min,statistics.median)]
    data['digest_average_ns_per_call_min_median']=[op(x[1]/n for x in raw) for op in (min,statistics.median)]
    return data

import concurrent.futures
import threading

def invoke_trial(k,arm,entry,parallel=False,barrier=None):
    phase,source,batch=entry.split('-')
    with private() as path:
        j=plan(arm)
        if barrier:barrier.wait(timeout=15)
        begun=MONO()
        row=fresh(path,j,phase,batch,exe=(BINARY if source=='static' else OLD),signal=lambda:[4,1,6,0,3,5,2][k])
        row.update(index=k,entry=entry,parallel=parallel)
        return row,begun,MONO()

def runall():
    rows=[];windows=[]
    order=['cold-thin-joined','warm-static-packed','warm-thin-joined','cold-static-packed','warm-static-joined','parallel']
    for k in range(7):
        for i in range(6):
            entry=order[(i+5*k)%6]
            if entry=='parallel':
                barrier=threading.Barrier(2)
                with concurrent.futures.ThreadPoolExecutor(2) as workers:
                    tasks=[workers.submit(invoke_trial,k,a,'warm-static-packed',True,barrier) for a in ('cell','neuron')]
                    pair=[x.result() for x in tasks]
                rows.extend(x[0] for x in pair)
                windows.append(dict(index=k,launch_skew_us=max(x[1] for x in pair)-min(x[1] for x in pair),
                    full_overlap_including_audit_us=max(0,min(x[2] for x in pair)-max(x[1] for x in pair)),
                    end_to_end_pair_us=max(x[2] for x in pair)-min(x[1] for x in pair)))
            else:
                for arm in (('cell','neuron') if (i+k)%2==0 else ('neuron','cell')):
                    rows.append(invoke_trial(k,arm,entry)[0])
    return rows,windows

def dist(v):
    return dict(n=len(v),minimum=min(v),median=statistics.median(v),maximum=max(v)) if v else dict(n=0)

def measures(rows):
    from collections import Counter
    out={}
    def key(r):return r['arm']+'-'+r['entry']+('-parallel' if r['parallel'] else '')
    for label in sorted({key(r) for r in rows}):
        group=[r for r in rows if key(r)==label]
        check(len(group)==7 and sorted(r['pitch'] for r in group)==list(range(7)),label)
        ts=[r['output'].get('timing',{}) for r in group]
        stage={}
        for name,a,b in [('admit','owner_start','owner_done'),('open','owner_done','opened'),
           ('permit','opened','grant'),('numeric','forward_start_us','computed'),
           ('publish','computed','lease_verified_us'),('observe_settle','lease_verified_us','settled_us'),
           ('control_span','owner_start','settled_us')]:
            stage[name]=dist([x[b]-x[a] for x in ts if b in x and a in x])
        for f in ('native_execution','event_received'):
            stage[f]=dist([t[f] for t in ts if f in t])
        stage['head']=dist([r['audit']['latency_us'] for r in group if 'latency_us' in r.get('audit',{})])
        out[label]=dict(trials=len(group),proposals=sum(r['output']['ok'] for r in group),
           forwards=sum(r['output'].get('calls',0) for r in group),reasons=Counter(r['output']['error'] for r in group if not r['output']['ok']),
           full=dist([r['total_to_read_us'] for r in group]),arrival=dist([r['arrival_to_read_us'] for r in group]),
           setup=dist([r['setup_seen_us'] for r in group]),stages=stage)
    return out

def paired(rows):
    idx={(r['arm'],r['index'],r['entry'],r['parallel']):r for r in rows}
    out={}
    for label,base,other,parallel in (
            ('all_changes_warm','warm-thin-joined','warm-static-packed',False),
            ('all_changes_cold','cold-thin-joined','cold-static-packed',False),
            ('static_only','warm-thin-joined','warm-static-joined',False),
            ('terminal_only','warm-static-joined','warm-static-packed',False),
            ('prewarm','cold-static-packed','warm-static-packed',False),
            ('contention','warm-static-packed','warm-static-packed',True)):
        vals=[];full=[];gains=loss=0
        for arm in ('cell','neuron'):
            for i in range(7):
                a=idx[(arm,i,base,False)]; b=idx[(arm,i,other,parallel)]
                check(a['expected']==b['expected'] and a['pitch']==b['pitch'],[a,b])
                vals.append(b['arrival_to_read_us']-a['arrival_to_read_us'])
                full.append(b['total_to_read_us']-a['total_to_read_us'])
                gains+=int(b['output']['ok'] and not a['output']['ok'])
                loss+=int(a['output']['ok'] and not b['output']['ok'])
        out[label]=dict(arrival_difference=dist(vals),full_difference=dist(full),faster_arrival=sum(x<0 for x in vals),
             faster_full=sum(x<0 for x in full),newly_accepted=gains,newly_rejected=loss)
    return out

if __name__=='__main__':
    rows,windows=runall()
    assert len(rows)==84
    for arm in ('cell','neuron'):
        rr=[r for r in rows if r['arm']==arm and r['installation'] is not None]
        check(len(rr)==28 and len({r['installation'] for r in rr})==len({r['ready_definition'] for r in rr})==1,arm)
        check(len({r['output']['activation'] for r in rr})==28,arm)
    print(json.dumps(dict(rows=rows,windows=windows,micro=micro(),groups=measures(rows),paired=paired(rows),
          hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (OLD,BINARY)}),sort_keys=True,indent=2))
