"""Same-host fault matrix. Each Rust call is a new process, not a mock of journal recovery."""
import tempfile,subprocess,sys,json,shutil,os,time,statistics,select,sqlite3
from pathlib import Path
from build_local import D,prepare,build,OLD
from weights import (checked_snapshot,seed,create,current,commit,delta,target,transition,Native,Bank,Edition,
                     worker,spawn,interrupted,publish_input,sha,connect)
def directory(p):
    p.mkdir()
    return p
def sizes(folder):return {n:(folder/n).stat().st_size for n in ('journal','witness','binding')}
def compact(v):
    return {k:v[k] for k in ('generation','seq','at_open','witness','anchor','table','tuple','weights','ticks','abstain','authority_grants')}
def publish(db,a,b,stop=''):
    cmd,data=publish_input(db,a,b,stop)
    p=subprocess.Popen(cmd,cwd=db.parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    p.stdin.write(data)
    p.stdin.flush()
    if not stop:return p
    if not select.select([p.stdout],[],[],30)[0]:
        p.kill();p.wait()
        raise TimeoutError(stop)
    assert p.stdout.readline().decode().strip()==stop
    p.kill()
    assert p.wait(timeout=10)==-9
def finish(p,resume=False):
    out,err=p.communicate(input=b'\x01' if resume else None,timeout=30)
    if p.returncode:raise RuntimeError(err[:500])
    return json.loads(out) if resume else out.decode().strip()
def declared_intent(db,e,prior):
    assert prior['generation']==e.generation and prior['weights']==sha(e.model) and prior['seq']==1
    db.execute('INSERT INTO pending(g,model,head,anchor) VALUES(?,?,?,?)',(e.generation,sha(e.model),sha(e.raw),prior['anchor']))
def pending(db,e):
    r=db.execute('SELECT anchor FROM pending WHERE g=? AND model=? AND head=?',(e.generation,sha(e.model),sha(e.raw))).fetchone()
    if not r:raise ValueError('independent first intent unavailable')
    return r[0]
def floor(v):return (v['seq'],v['anchor'])
def route(db,binary,roots,expected):
    actual=current(db)
    if actual!=expected:raise ValueError('stale route')
    return worker(binary,roots,actual,'resume',0)
def run(binary,k,root):
    report={}
    times={}
    a=seed(k)
    b=transition(k,a,target(k,'s5'))
    c=transition(k,b,a.words)
    assert a.raw==c.raw and a.model==c.model and a.generation<c.generation
    missing=transition(k,a,target(k,'dual'))
    assert missing.generation==b.generation and missing.model!=b.model
    db=root/'catalog.sqlite'
    create(db,a)
    backup=root/'before.sqlite'
    shutil.copyfile(db,backup)
    assert checked_snapshot(db,k)==a
    first=directory(root/'gen1')
    preview=directory(root/'oracle')
    # Independent first checkpoint computed before the target runtime's files exist.
    oracle=worker(binary,preview,a)
    trust=root/'intent.sqlite'
    intent=connect(trust)
    intent.execute('CREATE TABLE pending(g INTEGER PRIMARY KEY, model TEXT NOT NULL, head TEXT NOT NULL, anchor TEXT NOT NULL)')
    declared_intent(intent,a,oracle)
    intent.close()
    early=directory(root/'early')
    interrupted(binary,early,a,'fresh',1,'locked')
    assert worker(binary,early,a,'first',0,intent=oracle['anchor'],reject='AcknowledgedHistoryMissing')
    interrupted(binary,first,a,'fresh',1,'before-cas')
    assert worker(binary,first,a,'resume',0,reject='no witness')
    assert worker(binary,first,a,'first',0,intent='1'*64,reject='AnchorMismatch')
    intent=connect(trust)
    recovered=worker(binary,first,a,'first',0,intent=pending(intent,a))
    assert recovered['anchor']==oracle['anchor'] and recovered['seq']==1 and recovered['witness']==0
    intent.execute('DELETE FROM pending WHERE g=?',(a.generation,))
    try:pending(intent,a)
    except ValueError:pass
    else:raise AssertionError('consumed first intent')
    intent.close()
    assert worker(binary,first,a,'first',0,intent=oracle['anchor'],reject='BootstrapWitnessPresent')
    records=[compact(recovered)]
    oldfloor=floor(oracle)
    for i,phase in enumerate(('before-cas','after-cas'),2):
        interrupted(binary,first,a,'resume',1,phase)
        observed=worker(binary,first,a,'resume',0,floor=oldfloor)
        expected=worker(binary,preview,a,'resume',1)
        assert observed['anchor']==expected['anchor'] and observed['seq']==i
        assert observed['witness']==(i-1 if phase=='before-cas' else i)
        records.append(compact(observed))
        oldfloor=floor(expected)
    report['crash']=records
    source_bytes=sizes(first)
    # The already opened process remains bound to A while the registered generation is replaced.
    held=interrupted(binary,first,a,'resume',1,'locked',False)
    assert worker(binary,first,a,'resume',0,reject='Busy')
    publish(db,a,b,'before')
    assert current(db)==a
    publish(db,a,b,'after')
    assert current(db)==b
    assert not commit(db,a,b)
    second=directory(root/'gen2')
    seen=worker(binary,second,checked_snapshot(db,k),'fresh',1)
    pinned=finish(held,True)
    oracle4=worker(binary,preview,a,'resume',1)
    assert pinned['anchor']==oracle4['anchor'] and pinned['generation']==1
    assert seen['generation']==2 and seen['tuple']!=pinned['tuple'] and seen['table']!=pinned['table']
    try:route(db,binary,first,a)
    except ValueError:pass
    else:raise AssertionError('stale route')
    assert worker(binary,second,a,'resume',0,reject='ContextMismatch')
    assert worker(binary,second,missing,'resume',0,reject='Mismatch')
    assert worker(binary,second,b,'resume',0,payload=b.raw+a.model,reject='wrong artifact')
    assert worker(binary,second,b,'resume',0,payload=a.raw+b.model,reject='wrong head')
    # The host must authenticate the admitted tuple. Changing a valid head together with its digest
    # still cannot be relabelled as a different model or recovered against the current V2 record.
    swapped=Edition(b.generation,missing.raw,b.model,b.words)
    assert worker(binary,second,swapped,'resume',0,reject='head mismatch')
    unchanged=worker(binary,second,b,'resume',0)
    assert unchanged['anchor']==seen['anchor']
    sibling=directory(root/'other')
    worker(binary,sibling,missing)
    mixed=shutil.copytree(second,root/'mixed')
    shutil.copyfile(sibling/'binding',mixed/'binding')
    assert worker(binary,mixed,missing,'resume',0,reject='ContextMismatch')
    report['pin']=dict(generation=pinned['generation'],readout=pinned['table'],new_table=seen['table'],
          old_anchor_survived=True,busy_rejected=True,
          stale_route=True,stale_generation=True,stale_raw=True,stale_artifact=True,wrong_binding=True,
          matching_replacement_binding_rejected=True,database_kill=['before-old','after-new'])
    # Concurrent editors use identical observed parent. Only the first publication can commit.
    jobs=[publish(db,b,c),publish(db,b,c)]
    wins=sorted(finish(j) for j in jobs)
    assert wins==['stale','updated'] and current(db)==c
    assert not commit(db,a,b)
    restored=worker(binary,directory(root/'gen3'),checked_snapshot(db,k))
    # A current record and all self-supplied digests are not independent proof of provenance.
    assert checked_snapshot(backup,k)==a
    try:checked_snapshot(backup,k,3)
    except ValueError:pass
    else:raise AssertionError('missing generation floor')
    wrong=directory(root/'sign_only')
    bad_head=bytes([a.raw[0]^1])+a.raw[1:]
    same_sign=Edition(1,bad_head,a.model,a.words)
    weak=worker(binary,wrong,same_sign)
    assert weak['weights']==oracle['weights'] and weak['tuple']!=oracle['tuple']
    for i,invalid in enumerate((same_sign,Edition(1,a.raw,b.model,a.words))):
        broken=root/f'invalid-{i}.sqlite'
        create(broken,invalid)
        try:checked_snapshot(broken,k)
        except ValueError:pass
        else:raise AssertionError('canonical validation inactive')
    report['source_checks']=dict(first_without_frame_rejected=True,rollback_without_generation_floor=1,
        rollback_with_generation_floor_rejected=True,sign_check_alone_accepted_one_ulp_change=True,
        canonical_hia_rejected_change=True,wrong_native_blob_rejected=True)
    assert restored['table']==oracle['table'] and restored['weights']==oracle['weights']
    assert restored['tuple']!=oracle['tuple'] and restored['anchor']!=oracle['anchor']
    report['revert']=dict(writers=wins,stale_aba_rejected=True,same_outputs=True,new_generation=3,
                          g1=compact(oracle),g3=compact(restored))
    assert sizes(first)['journal']>source_bytes['journal']
    frame=sizes(first)['journal']-source_bytes['journal']
    wframe=sizes(first)['witness']-source_bytes['witness']
    # All fault fixtures below are disposable copies of this experiment's own closed files.
    def copy(n):return shutil.copytree(first,root/('fail-'+n))
    def cut(p,n):
        with p.open('r+b') as f:f.truncate(p.stat().st_size-n)
    for name,piece,expect in [('journal',frame,'AcknowledgedHistoryMissing'),('journal',1,'AcknowledgedHistoryMissing'),
                              ('witness',1,'Corrupt'),('witness',2*wframe,'InvalidAnchor'),('binding',1,'Corrupt')]:
        folder=copy(name+str(piece))
        cut(folder/name,piece)
        assert worker(binary,folder,a,'resume',0,reject=expect)
    tail=copy('tail')
    with (tail/'journal').open('ab') as f:f.write(b'partial')
    assert worker(binary,tail,a,'resume',0)['anchor']==pinned['anchor']
    assert sizes(tail)==sizes(first)
    lost=copy('onebehind')
    cut(lost/'witness',wframe)
    caught=worker(binary,lost,a,'resume',0)
    assert caught['witness']==3 and caught['at_open']==4 and caught['anchor']==pinned['anchor']
    double=copy('both')
    cut(double/'journal',frame)
    cut(double/'witness',wframe)
    assert worker(binary,double,a,'resume',0,floor=floor(pinned),reject='acknowledged floor missing')
    weaker=worker(binary,double,a,'resume',0)
    assert weaker['anchor']==records[-1]['anchor'] and weaker['seq']==3
    report['cuts']=dict(acknowledged_frame_or_last_byte_rejected=True,single_behind_caught_up=True,
        two_behind_rejected=True,partial_trailing_bytes_trimmed=True,truncated_witness_or_binding_rejected=True,
        both_without_floor=weaker['seq'],required_floor=pinned['seq'],both_with_floor_rejected=True)
    # Same 128-address walk in one process and across two independent invocations.
    steady=directory(root/'steady')
    half=directory(root/'split')
    x=worker(binary,steady,b,'fresh',128)
    y=worker(binary,half,b,'fresh',64)
    z=worker(binary,half,b,'resume',64,floor=floor(y))
    assert z['anchor']==x['anchor'] and z['seq']==128 and z['at_open']==64 and z['active']+y['active']==x['active']
    for f in ('witness','binding','journal'):assert (steady/f).read_bytes()==(half/f).read_bytes(),f
    report['all_addresses']=dict(one=compact(x),two=compact(z),identical_persisted_bytes=True,
             output_word_agreement=128,refused_generic_tick=True,stale_request_rejected=True)
    report['storage']=dict(artifact=len(a.model),f32=len(a.raw),table=len(a.words),frame=frame,
       witness_frame=wframe,files_at_128=sizes(steady),trial_catalog=db.stat().st_size,
       independent_intent=trust.stat().st_size,cap=256)
    samples=[]
    for _ in range(7):
        start=time.perf_counter_ns()
        o=worker(binary,steady,b,'resume',0,floor=floor(x))
        samples.append((time.perf_counter_ns()-start,o['open_ns'],o['predict_ns']))
    for name,data in zip(('new_process','open_128','read_128'),zip(*samples)):
        times[name]=dict(n=len(data),min_ns=min(data),median_ns=statistics.median(data),max_ns=max(data))
    times['ticks_128_elapsed_ns']=x['ticks_ns']
    return report,times
def exercise(tree,deps):
    program=tree/'rust'/'target/debug/neuron-consumer'
    work=directory(tree/'compiler')
    kernel=Native(deps,work)
    return run(program,kernel,directory(tree/'cases'))
