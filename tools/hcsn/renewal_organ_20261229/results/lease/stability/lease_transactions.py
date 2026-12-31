"""Independent duties: synthetic transaction fixtures and elapsed contracts."""
import sqlite3
from pathlib import Path
import numpy as np
from lease_setup import sha,clone,need
from lease_elapsed import canonical_elapsed,event_step,model_step,POLICY

def statehash(s):
    from tools.hcsn.leased_stem_20261230.owner import encode_state
    return sha(encode_state(s))

def must_fail(call,why):
    try:call()
    except ValueError as exc:
        need(why in str(exc),'unexpected failure '+str(exc))
        return str(exc)
    raise AssertionError('failure not reproduced: '+why)

def elapsed_fixtures(m,native,tmp):
    from tools.hcsn.leased_stem_20261230.owner import Owner
    from tools.hcsn.leased_stem_20261230.model import runtime_id
    o=Owner(Path(tmp)/'clock.sqlite',native=native)
    o.register('r','BASE',m)
    x=np.zeros(32)
    keys=[('ext.015',np.longdouble('0.015')),('ext.near2',np.longdouble('1.9999999999999999')),
          ('zero-',-0.0),('zero+',0.),('f64.015',.015),('f64.06',.06),('f32',np.float32(.015)),
          ('i32',np.int32(33)),('u64',np.uint64(22)),('max',1e6),
          ('minimum',float.fromhex('0x0.0000000000001p-1022'))]
    result=[]
    orig_id=m.runtime
    for label,dt in keys:
        row=dict(case=label,canonical=canonical_elapsed(dt).hex())
        for mode in ['direct','adapter']:
            src=mode+label
            o.begin('r',src)
            ev=event_step(o,src,0,x,elapsed=dt) if mode=='adapter' else o.step(src,0,x,elapsed=dt)
            before=o.snapshot(src)[1]
            if mode=='adapter':
                _,standalone,_=model_step(m,x,elapsed=dt,native=native)
                need(statehash(before)==statehash(standalone),'standalone')
            replay=src+'-rr'
            o.replay_with_active(src,replay)
            b=o.snapshot(replay)[1]
            again=o.step(src,0,x,elapsed=canonical_elapsed(dt) if mode=='adapter' else float(dt))
            fresh=o.step(replay,0,x,elapsed=canonical_elapsed(dt) if mode=='adapter' else float(dt))
            need(ev==again and o.snapshot(src)[1].cursor==1,'idempotence')
            sh=statehash(before)
            fine=sh==statehash(b)
            item=dict(identical=fine,theta_slots_changed=int((before.memory.view('u8')!=b.memory.view('u8')).sum()),
                      output_slots_changed=int((np.array(ev['values']).view('u8')!=np.array(fresh['values']).view('u8')).sum()))
            if not fine or label=='ext.015':
                item.update(state_sha=sh,replay_sha=statehash(b),max_abs_theta=float(abs(before.memory-b.memory).max()))
            if mode=='adapter':need(fine and item['output_slots_changed']==0,'canonical replay')
            row[mode]=item
        result.append(row)
    refused=[None,True,np.float16(np.inf),np.timedelta64(4,"s"),np.bool_(False),np.array([1.]),np.array(1.),complex(1.,0.),'0',
             -0.5,-np.inf,np.inf,np.nan,1000001,np.nextafter(np.longdouble(1e6),np.longdouble(np.inf)),
             np.nextafter(np.longdouble(0),np.longdouble(-1))]
    if np.finfo(np.longdouble).minexp<np.finfo(float).minexp:
        refused.append(np.nextafter(np.longdouble(0),np.longdouble(1)))
    o.begin('r','reject')
    for v in refused:must_fail(lambda:event_step(o,'reject',0,x,elapsed=v),'')
    need(o.snapshot('reject')[1].cursor==0,'rejected event committed')
    o.begin('r','calendar')
    event_step(o,'calendar',0,x,elapsed=1e6)
    a=o.snapshot('calendar')[1]
    y=np.full(32,.5);y[0]=0
    event_step(o,'calendar',1,y,elapsed=1e-11)
    b=o.snapshot('calendar')[1]
    o.replay_with_active('calendar','calendarR')
    need(b.physical_time==a.physical_time and (a.memory!=b.memory).any()
         and statehash(o.snapshot('calendarR')[1])==statehash(b),'calendar distinction')
    o.close()
    need(orig_id==runtime_id()==m.runtime,'modified identity')
    return dict(policy=POLICY,runtime_unchanged=True,sqlite=sqlite3.sqlite_version,
                longdouble_mantissa_bits=int(np.finfo(np.longdouble).nmant)+1,
                trials=result,refused=len(refused),elapsed_saturated=dict(start=a.physical_time,elapsed=1e-11,
                end=b.physical_time,theta_changes=int((a.memory!=b.memory).sum()),exact_replay=True))

def lifecycle(m,native,tmp):
    from tools.hcsn.leased_stem_20261230.owner import Owner,Evaluation
    db=Path(tmp)/'txn.sqlite'
    o=Owner(db,native=native)
    rng=np.random.default_rng(53641)
    xx=rng.uniform(-.7,.7,(24,32));xx[:,0]=0;xx[[1,4,8],0]=[1,-1,1]
    ts=[.5,1e-7,0.,1.,1e2,.27,.015,1e-4,2.]
    submissions=[]
    def eval_fixture(parent,candidate):
        # Synthetic target is fixed +1 on output 24. Protect all ACT entries.
        old=[];new=[];delta=[]
        for i in range(9,24):
            x=xx[i].copy();x[0]=i%3-1
            a=parent.step(x,elapsed=.125,native=native)[0]
            b=candidate.step(x,elapsed=.125,native=native)[0]
            old.append((a[24]-1)**2);new.append((b[24]-1)**2)
            delta.append(float(abs(a[20:24]-b[20:24]).max()))
        ev=Evaluation(float(np.mean(old)),float(np.mean(new)),max(delta),len(old),'synthetic_constant_and_base_act')
        submissions.append(vars(ev))
        return ev
    def add(segment,start,end):
        for i in range(start,end):event_step(o,segment,i,xx[i],elapsed=ts[i])
    def fail(callback,msg):
        rows0=list(o.db.iterdump())
        result=must_fail(callback,msg)
        need(rows0==list(o.db.iterdump()),'failed transaction changed rows')
        return result
    o.register('r','BASE',m);o.begin('r','src');add('src',0,3)
    old=o.snapshot('src')[1]
    W=m.readout.copy();W[24]=0;W[24,-1]=1
    head=m.replace_readout(W)
    need(head.core_id==m.core_id and o.adopt('r',head,0,eval_fixture)==1,'head')
    o.continue_with_active('src','next')
    o.divide('src','d','sibling','BRANCH')
    for name,model in [('next',head),('src',m),('sibling',m)]:
        tag,ss=o.snapshot(name)
        need(tag['model']==model.identity and statehash(ss)==statehash(old)
             and not any(a.flags.writeable for a in [ss.boundary,ss.ready,ss.memory]),'lease')
    errors=dict(stale=fail(lambda:o.adopt('r',head,0,eval_fixture),'stale'),
                conflict=fail(lambda:event_step(o,'src',0,xx[1],elapsed=ts[0]),'different input'),
                wrong_lineage=fail(lambda:o.rollback('d',0,head.identity),'outside'))
    add('next',3,5);add('sibling',3,6)
    event_step(o,'src',3,xx[8],elapsed=20.)
    need(o.snapshot('src')[1].receipt==1 and o.snapshot('sibling')[1].receipt==-1,'tail isolation')
    o.divide('sibling','dd','deep','LEAF');add('deep',6,9)
    o.close()
    o=Owner(db,native=native)
    old_core=dict(m.core)
    bias=old_core['blocks.0.drive.bias'].copy();bias[0]+=.125
    old_core['blocks.0.drive.bias']=bias
    edited=clone(m,readout=W,core=old_core)
    need(m.core_id!=edited.core_id and o.adopt('dd',edited,0,eval_fixture)==1,'core edit')
    errors['relabel']=fail(lambda:o.continue_with_active('deep','bad'),'mismatch')
    events_before=native.calls
    rr=o.replay_with_active('deep','migrated')
    initial_calls=native.calls-events_before
    need(rr['replayed_events']==9 and initial_calls==9*376,'retention')
    fresh=None
    for i in range(9):
        v,fresh,_=edited.step(xx[i],fresh,elapsed=ts[i],native=native)
        got=event_step(o,'migrated',i,xx[i],elapsed=ts[i])
        need(got['values']==v.tolist(),'ancestral replay result')
    need(statehash(fresh)==statehash(o.snapshot('migrated')[1]),'migrated state')
    olddeep=o.snapshot('deep')[1]
    change=float(abs(fresh.boundary-olddeep.boundary).max())
    need(change>1e-6,'transition modification')
    need(o.rollback('dd',1,m.identity)==2,'rollback')
    o.begin('dd','restored')
    need(o.snapshot('restored')[0]['model']==m.identity and
         o.snapshot('migrated')[0]['model']==edited.identity,'new and old leases')
    o.revoke(edited.identity)
    errors['revoked']=fail(lambda:o.snapshot('migrated'),'revoked')
    errors['revoked_rollback']=fail(lambda:o.rollback('dd',2,edited.identity),'revoked')
    need(o.snapshot('deep')[0]['model']==m.identity,'old unaffected')
    # Fault-inject an absent ancestral event in a private disposable database.
    o.db.execute('DELETE FROM events WHERE session="src" AND seq=1')
    errors['missing_prefix']=fail(lambda:o.replay_with_active('deep','bad2'),'incomplete')
    o.close()
    return dict(known_epochs=[0,1,2],head=head.identity,changed_core=edited.core_id,
        synthetic_adoptions=submissions,ancestral_segments=[3,3,3],ancestral_replayed_events=rr['replayed_events'],
        corresponding_hia_calls=initial_calls,matched_all_outputs=True,exact_full_state=statehash(fresh),
        boundary_change=change,old_lease_retained=True,restore_new_lease_only=True,
        expected_failures_no_db_changes=errors)
