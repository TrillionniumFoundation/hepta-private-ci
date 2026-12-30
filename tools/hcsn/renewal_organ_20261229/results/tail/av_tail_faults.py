#!/usr/bin/env python3
"""Drive the private synthetic fixture on ordinary disk under a new empty directory."""
from pathlib import Path
from contextlib import contextmanager
import json, os, tempfile, subprocess, time, selectors, sys, hashlib, statistics

HERE=Path(__file__).resolve().parent
BINARY=HERE/'target/release/examples/av_tail'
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

def invoke(path,j,mode='run',flag='',wait=False,exe=BINARY,layout="append"):
    start=MONO()
    p=subprocess.Popen([exe,mode,str(start),flag,layout],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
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


def fresh(path,j,phase,batch,cut='run',exe=BINARY,signal=None,layout='append'):
    # Both arms start the same setup and pipe protocol in a fresh private
    # directory. No pitch, clock of arrival or UI event is in the static plan.
    plan={k:v for k,v in j.items() if k not in ('pitch','at')}
    start=MONO()
    p=subprocess.Popen([exe,':'.join((phase,batch,cut)),str(start),OPT,layout],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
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
        r={'layout':layout,'installation':ready.get('installation'),'setup':ready.get('setup'),'ready_definition':ready.get('definition'),'phase':phase,'batch':batch,'arm':j['arm'],'generation':j['generation'],'pitch':j['pitch'],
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
            r['audit']=a=invoke(path,j,'inspect',exe=exe,layout=layout)
            if result['ok']:valid(result,j,a)
            else:check(not result.get('proposal'),r)
        else:check(not result['ok'],r)
        return r
    except BaseException:
        if p.poll() is None:p.kill()
        p.communicate(timeout=5)
        raise



def plan(arm):
    j=job(4,arm)
    del j['at'],j['pitch']
    return j

def exercise(layout,cut):
    with private() as path:
        j=plan('cell')
        r=fresh(path,j,'warm','packed',cut=cut,signal=lambda:5,layout=layout)
        r['cut']=cut
        if 'mark' not in r:
            r['missed']=True
            return r
        def call(mode,arg=''):return invoke(path,j,mode,arg,layout=layout)
        r['reopen']=a=call('inspect')
        count=int(cut not in ('stop_gd','stop_grant'))
        check(r['mark']['calls']==count,r)
        if layout=='slots' and cut=='stop_grant':
            r['damage']=damage(path,call)
        r['cancel']=v=call('revoke')
        check(v['state']=='Cancelling',v)
        if cut in ('stop_gd','stop_pd'):
            r['no_read']=rejected(a,'CommitUncertain')
            r['no_close']=rejected(call('fence','unknown'),'CommitUncertain')
            r['no_drain']=rejected(call('drain'),'CommitUncertain')
            new={**j,'generation':5,'at':MONO()}
            r['swap']=v=invoke(path,new,'install',OPT,layout=layout)
            check(v['ok'] and not v['admitted'],v)
            r['held']=rejected(invoke(path,new,'run_joined',layout=layout),'previous_request_held')
        elif cut in ('stop_grant','stop_computed'):
            check(a['state']=='Assigned' and a['outstanding']==1 and not a['typed'],a)
            r['wrong_parent']=rejected(call('fence','wrong'),'stale_lease_anchor')
            r['close']=v=call('fence',a['anchor'])
            check(v['closed_permission'] and not v['terminal_observed'] and v['calls']==0 and v['charge']==63,v)
            r['refence']=w=call('probe_fence',a['anchor'])
            check(w['idempotent'] and w['check_no_grant'] and w['revision']==v['revision'],w)
            r['after']=v=call('inspect')
            check(v['state']=='Indeterminate' and v['usage']==63 and not v['typed'],v)
        else:
            check(a['state']=='Assigned' and a['lease']==1 and not a['typed'],a)
            r['no_forget']=rejected(call('fence',a['anchor']),'committed_requires_drain')
            r['drain']=v=call('drain')
            check(v['state']=='Completed' and v['proposal'] is None and v['calls']==0 and v['charge']==63,v)
            r['after']=v=call('inspect')
            check(v['typed'] and v['usage']==63 and not v['active'],v)
        return r

def damage(path,call):
    def save(f,raw):
        with f.open('wb') as out:
            out.write(raw);out.flush();os.fsync(out.fileno())
    out={}
    for tag,dim,head in [('journal',16384,40),('witness',112,112)]:
        f=path/('g4-cell.'+tag)
        data=f.read_bytes()
        check(len(data)==head+4*dim and data[-dim:]==b'\xa5'*dim,len(data))
        samples={
          'short':data[:-1],
          'unused_flipped':data[:-1]+b'\x00',
          'missing_record':data[:head]+b'\xa5'*dim+data[head+dim:],
          'hole':data[:-dim]+data[head:head+dim],
          'wrong_header':bytes([data[0]^1])+data[1:],
          'changed_first':data[:head+17]+bytes([data[head+17]^1])+data[head+18:]
        }
        for name,wrong in samples.items():
            save(f,wrong)
            try:
                v=call('inspect')
                check(not v['ok'] and not v.get('proposal'),v)
                out[tag+'_'+name]=v['error']
            finally:save(f,data)
        check(f.read_bytes()==data and call('inspect')['ok'],'clean restoration')
    return out

if __name__=='__main__':
    rows=[]
    for i,cut in enumerate(('stop_gd','stop_grant','stop_computed','stop_pd','stop_pw')):
        for layout in (('slots','append') if i%2==0 else ('append','slots')):
            rows.append(exercise(layout,cut))
    print(json.dumps({'rows':rows,'completed':sum('mark' in r for r in rows),'sha256':hashlib.sha256(BINARY.read_bytes()).hexdigest()},sort_keys=True,indent=2))
