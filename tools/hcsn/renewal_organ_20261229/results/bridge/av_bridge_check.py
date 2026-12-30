#!/usr/bin/env python3
"""Drive the private synthetic fixture on ordinary disk under a new empty directory."""
from pathlib import Path
from contextlib import contextmanager
import json, os, tempfile, subprocess, time, selectors, sys, hashlib, statistics

HERE=Path(__file__).resolve().parent
BINARY=HERE/'target/release/examples/av_bridge'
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


def snapshot(path):
    return {f.name:f.read_bytes() for f in path.iterdir()}

def blocked(path,j,mode='repair',arg=OPT,layout='append',expected=None):
    before=snapshot(path)
    v=invoke(path,j,mode,arg,layout=layout)
    check(not v['ok'] and v.get('proposal') is None and v.get('calls',0)==0,v)
    if expected is not None:check(v['error']==expected,v)
    check(snapshot(path)==before,'denial changed a file')
    return v['error']

def persist(f,b):
    with f.open('wb') as out:out.write(b);out.flush();os.fsync(out.fileno())

def damage(path,j,layout,other):
    out={}
    saved=snapshot(path)
    name='g4-cell.'
    p,w,h=[saved[name+key] for key in ('journal','witness','prepare')]
    extent=16384
    # The first slot is complete and ordinary witness is exactly one
    # predecessor short at this barrier. The fresh other journal has
    # independently valid context and records, but a different event.
    check(len(h)==112*3 and len(p)==40+4*extent and len(w)==112*5,'wrong preconditions')
    def corrupt(raw,at):return raw[:at]+bytes([raw[at]^1])+raw[at+1:]
    def probe(label,replacements):
        try:
            for k,raw in replacements.items():
                f=path/(name+k)
                if raw is None:f.unlink()
                else:persist(f,raw)
            out[label]=blocked(path,j,layout=layout)
        finally:
            for k in replacements:
                persist(path/(name+k),saved[name+k])
        check(snapshot(path)==saved,label)
    for k in ('journal','witness','prepare'):
        raw=saved[name+k]
        probe(k+'_missing',{k:None})
        probe(k+'_empty',{k:b''})
        probe(k+'_short',{k:raw[:-1]})
        probe(k+'_bad_frame',{k:corrupt(raw,133)})
    probe('old_slot_magic',{'journal':b'HPTALV04'+p[8:]})
    probe('two_missing_witness_records',{'witness':w[:112]+b'\xa5'*(4*112)})
    probe('prepared_lags',{'prepare':h[:-112]})
    probe('prepared_but_missing_primary',{'journal':p[:40+extent]+b'\xa5'*(extent*3)})
    probe('primary_behind_witness',{'journal':p[:40]+b'\xa5'*(extent*4),'prepare':h[:112]})
    if other:
        for ks in (('prepare',),('witness',),('journal',),('journal','prepare'),
                   ('journal','prepare','witness')):
            probe('alternate_'+'_'.join(ks),{k:other[name+k] for k in ks})
    return out

def another(path,j,layout,admitted):
    other=dict(j,generation=5,at=MONO())
    v=invoke(path,other,'install',OPT,layout=layout)
    check(v['ok'] and v['admitted']==admitted,v)
    if not admitted:
        v['blocked_action']=blocked(path,other,'run_joined','',layout,'previous_request_held')
    return v

def worker(path,j,layout):
    from concurrent.futures import ThreadPoolExecutor
    import threading
    barrier=threading.Barrier(2)
    def attempt():
        barrier.wait(timeout=10)
        return invoke(path,j,'repair',OPT,layout=layout)
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(lambda i:attempt(),range(2)))
    check(sum(bool(v.get('changed')) for v in rows)==1,rows)
    for v in rows:
        if not v['ok']:rejected(v,'WriterUnavailable')
        else:check(v['calls']==0 and not v['proposal'] and not v['settled'],v)
    return rows

def exercise(cut,layout,arm='cell',other=None):
    with private() as path:
        j=plan(arm)
        r=fresh(path,j,'warm','packed',cut=cut,signal=lambda:5,layout=layout)
        r['cut']=cut
        if 'mark' not in r:
            r['missed']=True
            return r,None
        name='g4-cell.'
        proof_only=cut.startswith('stop_proof_')
        publication=cut in ('stop_pd','stop_proof_p')
        check(r['mark']['calls']==int(publication) and r['mark']['primary']!=proof_only,r)
        def call(mode,arg=''):return invoke(path,j,mode,arg,layout=layout)
        def deny(mode='repair',arg=OPT,want=None):return blocked(path,j,mode,arg,layout,want)
        r['unrepaired']=deny('inspect','','CommitUncertain')
        r['active_denial']=deny(want='not_retired')
        r['cancel']=v=call('revoke')
        check(v['state']=='Cancelling',v)
        r['denied']={'no_opt_in':deny(arg='',want='opt_in_required'),
                     'fence':deny('fence','unknown','CommitUncertain'),
                     'drain':deny('drain','','CommitUncertain'),
                     'reissue':deny('retry','unknown','inactive')}
        for key in ('at','pitch','task','subject','generation'):
            r['denied'][key]=blocked(path,dict(j,**{key:j[key]+1}),layout=layout)
        if proof_only:
            r['proof_only']=deny(want='CommitUncertain')
            r['next']=another(path,j,layout,False)
            return r,None
        if layout=='slots' and publication and arm=='cell' and other:
            r['faults']=damage(path,j,layout,other)
        before=snapshot(path)
        if layout=='slots':
            holder,mark=invoke(path,j,'stop_repair',OPT,wait=True,layout=layout)
            try:
                check(mark['changed'] and mark['calls']==0 and not mark['proposal'] and not mark['settled'],mark)
                r['repair_killed_after_cas']=mark
                r['simultaneous_repair']=deny(want='WriterUnavailable')
            finally:
                holder.kill();holder.communicate(timeout=5)
                check(holder.returncode==-9,holder.returncode)
        else:
            r['race']=worker(path,j,layout)
        after=snapshot(path)
        check([k for k in after if before[k]!=after[k]]==[name+'witness'] and before.keys()==after.keys(),'not witness-only')
        r['changed_files']=['g4-cell.witness']
        r['repeat']=repeat=call('repair',OPT)
        check(repeat['ok'] and not repeat['changed'] and not repeat['settled'] and repeat['calls']==0 and
              repeat['sequence']==1+int(publication) and repeat['permits']==1 and
              repeat['committed_results']==int(publication) and snapshot(path)==after,repeat)
        r['still_held']=a=call('inspect')
        check(a['state']=='Cancelling' and a['slots']==1 and not a['typed'] and not a['active'] and
              a['lease']==int(publication) and a['outstanding']==int(not publication),a)
        r['stale_retry']=deny('retry',a['anchor'],'inactive')
        if publication:
            r['no_forget']=deny('fence',a['anchor'],'committed_requires_drain')
            if arm=='neuron':
                r['outer_missing']=deny('drain','','no_neuron_anchor')
                r['next']=another(path,j,layout,False)
                return r,None
            r['settled']=v=call('drain')
            check(v['state']=='Completed' and v['drained'],v)
            r['repeat_drain']=deny('drain','','not_in_flight')
        else:
            r['no_invent']=deny('drain','','no_committed_row' if arm=='cell' else 'no_neuron_anchor')
            r['settled']=v=call('fence',a['anchor'])
            check(v['state']=='Indeterminate' and not v['terminal_observed'] and v['closed_permission'],v)
            r['repeat_fence']=z=call('probe_fence',a['anchor'])
            check(z['idempotent'] and z['check_no_grant'] and z['revision']==v['revision'],z)
        check(v['charge']==63 and v['calls']==0 and not v['proposal'],v)
        r['no_terminal_repair']=deny(want='not_cancelling')
        r['after']=a=call('inspect')
        check(a['typed']==publication and a['usage']==63 and a['slots']==1 and a['outstanding']==0 and
              not a['active'] and a['state']==v['state'],a)
        r['next']=another(path,j,layout,True)
        return r,before

def control(layout,arm):
    with private() as path:
        j=plan(arm)
        r=fresh(path,j,'warm','packed',signal=lambda:2,layout=layout)
        if r['output']['ok']:
            r['repeat_forbidden']=blocked(path,j,'run_joined','',layout)
        return r

if __name__=='__main__':
    rows=[]
    # Collect an independent well-formed cut for substitution checks. No
    # snapshot contents or raw bytes are exported.
    row,other=exercise('stop_pd','slots')
    rows.append(row)
    for cut,layout,arm in [
        ('stop_gd','append','cell'),('stop_pd','append','cell'),('stop_gd','slots','cell'),
        ('stop_proof_g','append','cell'),('stop_proof_p','slots','cell'),
        ('stop_pd','slots','cell'),('stop_pd','append','neuron'),('stop_gd','append','neuron')]:
        row,_=exercise(cut,layout,arm,other)
        rows.append(row)
    controls=[control('append','cell'),control('slots','neuron')]
    print(json.dumps(dict(rows=rows,controls=controls,sha256=hashlib.sha256(BINARY.read_bytes()).hexdigest(),
        reached=sum('mark' in r for r in rows),repaired=sum('repeat' in r for r in rows),
        settled=sum('settled' in r for r in rows),sealed_held=sum('next' in r and not r['next']['admitted'] for r in rows),
        cas_crashes=sum('repair_killed_after_cas' in r for r in rows),races=sum('race' in r for r in rows),
        rejected_changes=sum(len(r.get('faults',{})) for r in rows),
        negative_cases=sum(len(r.get('denied',{})) for r in rows)),sort_keys=True,indent=2))
