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
        check((path/'control').stat().st_size==0,'premature control record')
        check(json.loads((path/'policy').read_text())==dict(Install=plan),'unexpected install policy')
        header=(path/('g%d-cell.journal'%plan['generation'])).read_bytes()
        check(header.startswith(b'HPTALV03') and len(header)==40,'nonempty numeric lease')
        snapshot={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in path.iterdir()}
        if signal is not None:j['pitch']=signal()
        result=message(j['pitch'])
        end=MONO()
        r={'static_files':snapshot,'installation':ready.get('installation'),'setup':ready.get('setup'),'ready_definition':ready.get('definition'),'phase':phase,'batch':batch,'arm':j['arm'],'generation':j['generation'],'pitch':j['pitch'],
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

def rotate(first,second):
    with private() as hold:
        for name in ('g4-cell.journal','g4-cell.witness'):
            (first/name).rename(hold/name)
            (second/name).rename(first/name)
            (hold/name).rename(second/name)

def exercise(arm):
    details={}
    with private() as a,private() as b:
        j,k=plan(arm),plan(arm)
        x=fresh(a,j,'warm','packed','stop_grant',signal=lambda:5)
        y=fresh(b,k,'warm','packed','stop_computed',signal=lambda:1)
        static=x['static_files']==y['static_files']
        check(x['installation']==y['installation'] and x['ready_definition']==y['ready_definition'],[x,y])
        details.update(first=x,second=y,identical_pre_activation_files=static)
        for rec,path,job in [(x,a,j),(y,b,k)]:
            if 'mark' in rec:
                rec['verified']=v=invoke(path,job,'inspect')
                check(v['ok'] and v['state']=='Assigned' and v['outstanding']==v['slots']==1 and not v['typed'],v)
                rec['other_pitch']=rejected(invoke(path,{**job,'pitch':(job['pitch']+2)%7},'inspect'),'activation_mismatch')
                rec['other_time']=rejected(invoke(path,{**job,'at':job['at']+1},'inspect'),'activation_mismatch')
                rec['other_subject']=rejected(invoke(path,{**job,'subject':3},'inspect'),'unknown_job','activation_mismatch')
                rec['other_revocation']=rejected(invoke(path,{**job,'pitch':4},'revoke'),'activation_mismatch')
        if 'mark' in x and 'mark' in y:
            rotate(a,b)
            try:
                details['mismatch']=[invoke(a,j,'inspect'),invoke(b,k,'inspect')]
                check(all(not v['ok'] and not v.get('calls') for v in details['mismatch']),details['mismatch'])
            finally:rotate(a,b)
            check(invoke(a,j,'inspect')['ok'] and invoke(b,k,'inspect')['ok'],'restore')
        for rec,path,job in [(x,a,j),(y,b,k)]:
            if 'mark' not in rec:continue
            key=rec['mark']['anchor']
            rec['cancel']=invoke(path,job,'revoke')
            rec['close']=v=invoke(path,job,'fence',key)
            check(v['closed_permission'] and v['calls']==0 and not v['terminal_observed'] and v['charge']==63,v)
            rec['retry']=rejected(invoke(path,job,'retry',key),'inactive')
            rec['probe']=v=invoke(path,job,'probe_fence',key)
            check(v['idempotent'] and v['check_no_grant'],v)
            following={**job,'generation':5,'at':MONO(),'arm':'cell'}
            rec['handover']=v=install(path,following)
            check(v['admitted'],v)
    return details

if __name__=='__main__':
    print(json.dumps({a:exercise(a) for a in ('cell','neuron')},sort_keys=True,indent=2))
