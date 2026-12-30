#!/usr/bin/env python3
"""Drive the private synthetic fixture on ordinary disk under a new empty directory."""
from pathlib import Path
from contextlib import contextmanager
import json, os, tempfile, subprocess, time, selectors, sys, hashlib, statistics

HERE=Path(__file__).resolve().parent
BINARY=HERE/'target/release/examples/av_redo'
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

def another(path,j,layout,admitted):
    other=dict(j,generation=5,at=MONO())
    v=invoke(path,other,'install',OPT,layout=layout)
    check(v['ok'] and v['admitted']==admitted,v)
    if not admitted:
        v['blocked_action']=blocked(path,other,'run_joined','',layout,'previous_request_held')
    return v


H='g4-cell.journal'
W='g4-cell.witness'
L='slots'
half=8192
offset=40+4*half
EMPTY=bytes([0xa5])*half

def section(data,i):
    p=40+i*half
    e=offset+i*half
    a=data[e+32:e+half]
    n=int.from_bytes(a[:4],'big')+36
    check(len(data)==65576 and data[:8]==b'HPTARD05' and 37<=n<=half-32,n)
    check(a[n:]==EMPTY[n+32:],'E padding')
    return p,e,a[:n]

def filled_image(data,i):
    p,_,a=section(data,i)
    check(data[p:p+half]==EMPTY,'H must be completely untouched')
    return data[:p]+a+data[p+len(a):]

def matched(data,i):
    p,_,a=section(data,i)
    check(data[p:p+half]==a+EMPTY[len(a):],'not E==H')
    return len(a)

def kill_at(path,j,mode,other):
    p,mark=invoke(path,j,mode,OPT,wait=True,layout=L)
    try:
        check(mark['calls']==0 and not mark.get('proposal'),mark)
        mark['contender']=blocked(path,j,other,OPT,L,'WriterUnavailable')
    finally:
        p.kill();p.communicate(timeout=5);check(p.returncode==-9,p.returncode)
    return mark

def race(path,j,mode):
    from concurrent.futures import ThreadPoolExecutor
    import threading
    bar=threading.Barrier(2)
    def one(_):
        bar.wait(timeout=10)
        return invoke(path,j,mode,OPT,layout=L)
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(one,range(2)))
    for v in rows:
        if not v['ok']:rejected(v,'WriterUnavailable')
        else:check(v['calls']==0 and not v['proposal'],v)
    winners=sum(v['ok'] and (v.get('changed') if mode=='repair' else not v['idempotent']) for v in rows)
    check(winners==1,rows)
    return rows

def flip(a,k):return a[:k]+bytes([a[k]^1])+a[k+1:]

def damaged(path,j,out,label,mode,changes):
    good=snapshot(path)
    try:
        for name,b in changes.items():
            if b is None:(path/name).unlink()
            else:persist(path/name,b)
        out[label]=blocked(path,j,mode,OPT,L)
    finally:
        for name in changes:persist(path/name,good[name])
    check(good==snapshot(path),label)

def data_faults(path,j):
    out={}
    data=snapshot(path)
    buf=data[H];w=data[W]
    p,e,copy=section(buf,1)
    check(buf[p:p+half]==EMPTY,'H target not empty')
    examples={
      'torn_h_prefix':{H:buf[:p]+copy[:16]+buf[p+16:]},
      'h_dirty_tail':{H:flip(buf,p+half-1)},
      'e_bad_tag':{H:flip(buf,e)},
      'e_bad_data':{H:flip(buf,e+48)},
      'e_bad_fill':{H:flip(buf,e+half-1)},
      'e_missing_first':{H:buf[:offset]+EMPTY+buf[offset+half:]},
      'h_missing_first':{H:buf[:40]+EMPTY+buf[40+half:]},
      'w_lost_two':{W:w[:112]+EMPTY[:448]},
      'w_changed':{W:flip(w,130)},
      'old_header':{H:b'HPTABR04'+buf[8:]},
      'no_w':{W:None},
      'partial_file':{H:buf[:-1]},
      'h_without_e':{H:filled_image(buf,1)[:e]+EMPTY+buf[e+half:]},
    }
    for k,wrong in examples.items():damaged(path,j,out,k,'repair',wrong)
    return out

def outer_faults(path,j,stage):
    out={}
    saved=snapshot(path)
    for key in ('journal','binding','witness'):
        k='g4-neuron.'+key
        damaged(path,j,out,'changed_'+key,'outer_retire',{k:flip(saved[k],-2+len(saved[k]))})
    damaged(path,j,out,'missing_file','outer_retire',{'g4-neuron.witness':None})
    if stage=='after':
        lines=saved['policy'].splitlines(keepends=True)
        check(b'OuterUnknown' in lines[-1],lines[-1])
        short=b''.join(lines[:-1])
        damaged(path,j,out,'missing_marker','outer_retire',{'policy':short})
        damaged(path,j,out,'no_audit_without_marker','inspect',{'policy':short})
        last=json.loads(lines[-1])
        last['OuterUnknown'][1]='0'*64
        damaged(path,j,out,'wrong_marker','outer_retire',{'policy':short+json.dumps(last).encode()+b'\n'})
    return out

def exercise(arm,cut,challenge='race'):
    with private() as path:
        j=plan(arm)
        r=fresh(path,j,'warm','packed',cut=cut,signal=lambda:5,layout=L)
        r.update(cut=cut,challenge=challenge,kills={})
        if 'mark' not in r:
            r['missed']=True
            return r
        def call(m,a=''):return invoke(path,j,m,a,layout=L)
        def deny(m,a='',expect=None):return blocked(path,j,m,a,L,expect)
        def kill(m,other):r['kills'][m]=kill_at(path,j,m,other)
        pub=cut in ('stop_pd','stop_proof_p')
        i=int(pub)
        need_fill=cut.startswith('stop_proof_')
        check(r['mark']['calls']==i and r['mark']['primary']!=need_fill,r)
        r['unrepaired']=deny('inspect','','CommitUncertain')
        r['active']=deny('repair',OPT,'not_retired')
        r['revoke']=v=call('revoke');check(v['state']=='Cancelling',v)
        r['denied']={'no_opt_in':deny('repair','','opt_in_required'),
            'retry':deny('retry','bad','inactive'),
            'wrong_layout':blocked(path,j,'repair',OPT,'append','redo_fixed_only')}
        for key in ('pitch','at','subject','object','task','generation'):
            r['denied'][key]=blocked(path,dict(j,**{key:j[key]+1}),'repair',OPT,L)
        if challenge=='fill':r['damage']=data_faults(path,j)
        before=snapshot(path)
        expected=filled_image(before[H],i) if need_fill else before[H]
        r['expected_copy_bytes']=matched(expected,i)
        if challenge=='fill':
            kill('stop_fill','repair')
            check(snapshot(path)=={**before,H:expected},'interrupted H fill changed another file')
            r['unwitnessed']=deny('inspect','','CommitUncertain')
            kill('stop_repair','repair')
            check(not r['kills']['stop_repair']['filled'] and r['kills']['stop_repair']['changed'],r)
        else:
            r['race']=race(path,j,'repair')
            hit=next(v for v in r['race'] if v.get('changed'))
            check(hit['filled']==need_fill,hit)
        after=snapshot(path)
        check(after[W]!=before[W] and after=={**before,H:expected,W:after[W]},'recovery changed more than E-mandated H bytes and W')
        r['verified_copy']=need_fill
        r['repeat']=v=call('repair',OPT)
        check(v['ok'] and not v['changed'] and not v['filled'] and not v['settled'] and not v['proposal'] and
            v['calls']==0 and v['sequence']==i+1 and v['permits']==1 and after==snapshot(path),v)
        r['pending']=v=call('inspect')
        check(v['state']=='Cancelling' and not v['typed'] and v['outstanding']==1-i and v['lease']==i and v['slots']==1,v)
        r['no_reissue']=deny('retry',v['anchor'],'inactive')
        if need_fill:
            p,e,_=section(after[H],i)
            gaps={}
            damaged(path,j,gaps,'W_ahead','inspect',{H:before[H]})
            damaged(path,j,gaps,'W_ahead_repair','repair',{H:before[H]})
            r['no_ack_loss_repair']=gaps
        if not pub:
            if arm=='neuron':r['no_inner']=deny('outer_retire',OPT,'inner_incomplete')
            r['close']=z=call('fence',v['anchor'])
            check(z['state']=='Indeterminate' and not z['terminal_observed'] and z['closed_permission'],z)
            zz=call('probe_fence',v['anchor']);check(zz['idempotent'] and zz['check_no_grant'],zz)
        elif arm=='cell':
            r['close']=z=call('drain')
            check(z['state']=='Completed' and z['drained'],z)
            r['no_duplicate']=deny('drain','','not_in_flight')
        else:
            r['no_outer_drain']=deny('drain','','no_neuron_anchor')
            r['no_implicit']=deny('outer_retire','','opt_in_required')
            if challenge=='outer':
                r['outer_before']=outer_faults(path,j,'before')
                kill('stop_outer_mark','outer_retire')
                r['marked']=a=call('inspect')
                check(a['state']=='Cancelling' and not a['typed'],a)
                kill('stop_outer_typed','outer_retire')
                r['typed']=a=call('inspect')
                check(a['state']=='Cancelling' and a['typed'],a)
                kill('stop_outer_settled','outer_retire')
                r['outer_after']=outer_faults(path,j,'after')
            else:r['outer_race']=race(path,j,'outer_retire')
            at_rest=snapshot(path)
            r['close']=z=call('outer_retire',OPT)
            check(z['ok'] and z['idempotent'] and z['inner_state']=='Completed' and z['outer_state']=='Indeterminate'
                and not z['outer_observed'] and at_rest==snapshot(path),z)
            check(all(at_rest[k]==after[k] for k in after if '-neuron.' in k or k in (H,W)),'outer close touched original numerical or neuron bytes')
            r['unmodified_neuron']=True
        check(z['charge']==63 and z['calls']==0 and z['proposal'] is None,z)
        r['no_terminal_repair']=deny('repair',OPT,'not_cancelling')
        r['after']=z=call('inspect')
        check(z['usage']==63 and z['slots']==1 and z['outstanding']==0 and not z['active'] and z['typed']==pub,z)
        if arm=='neuron' and pub:
            check(z['outer_state']=='Indeterminate' and not z['outer_observed'] and 'neuron_after' not in z,z)
        r['next']=another(path,j,L,True)
        return r

def control(arm):
    with private() as path:
        j=plan(arm)
        r=fresh(path,j,'warm','packed',signal=lambda:1,layout=L)
        if r['output']['ok']:
            r['same_bytes']=[matched((path/H).read_bytes(),i) for i in range(2)]
            r['replay_denied']=blocked(path,j,'run_joined','',L)
        return r

if __name__=='__main__':
    rows=[]
    for spec in [('cell','stop_proof_g'),('cell','stop_proof_p','fill'),('neuron','stop_pd','outer'),
        ('neuron','stop_proof_p'),('neuron','stop_proof_g'),('cell','stop_gd'),('cell','stop_pd')]:
        rows.append(exercise(*spec))
    ctrls=[control(a) for a in ['cell','neuron']]
    print(json.dumps(dict(rows=rows,controls=ctrls,sha256=hashlib.sha256(BINARY.read_bytes()).hexdigest(),
          reached=sum('mark' in r for r in rows),released=sum(r.get('next',{}).get('admitted',False)for r in rows),
          filled=sum(r.get('verified_copy',False) for r in rows),
          outer_unknown=sum(r.get('unmodified_neuron',False) for r in rows),
          races=sum(int('race' in r)+int('outer_race' in r)for r in rows),
          kills=sum(len(r['kills'])+int('mark' in r) for r in rows),
          negative=sum(sum(len(r.get(k,{}))for k in ('outer_before','outer_after','no_ack_loss_repair','denied','damage'))for r in rows)),
          ensure_ascii=False,indent=2,sort_keys=True))
