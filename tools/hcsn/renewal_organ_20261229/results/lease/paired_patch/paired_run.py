"""Error-triggered patch editing and atomic publication on the released SQLite owner."""
import os,sys,tempfile,json,sqlite3,random,math
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from paired_gate import *
from paired_native import Native
from async_native import coordinates
from async_run import capture
import numpy as np

def signal(c):
    x=np.zeros(32)
    x[1]=(-1.,1.,0.)[int(c)]
    return x
def must_fail(fn):
    try:fn()
    except (ValueError,ArithmeticError)as exc:return str(exc)
    raise ArithmeticError('expected rejection')
def stream(db,s,w):
    return [db.advance(s,k,signal(c))for k,c in enumerate(w)]
def crash(factory,where,fn):
    # Callers close all database handles prior to fork. No crash simulation by exceptions.
    child=os.fork()
    if child==0:
        try:
            q=factory(where)
            fn(q)
        except BaseException:
            import traceback
            traceback.print_exc()
            os._exit(90)
        os._exit(91)
    _,status=os.waitpid(child,0)
    need(os.waitstatus_to_exitcode(status)==72,'fault not reached '+where)
    q=factory()
    need(q.one('PRAGMA integrity_check')==('ok',) and not q.db.execute('PRAGMA foreign_key_check').fetchall(),'integrity')
    return q
def check_events(db,factory):
    db.begin('p','fault')
    pre=db.snapshot('fault')
    reports={}
    for stage in ['core','patch','commit']:
        db.close()
        db=crash(factory,stage,lambda d:d.advance('fault',0,signal(1),-0.0))
        after=db.snapshot('fault')
        counts=[db.one('SELECT count(*) FROM '+t+' WHERE session=?','fault')[0]for t in ('events','paired')]
        if stage=='commit':
            need(counts==[1,1]and after['cursor']==after['q']==1,'committed')
        else:need(counts==[0,0]and after==pre,'rolled back')
        reports[stage]=dict(cursor=after['cursor'],stored=counts,answer=after['q'],exit=72)
    before=db.base.native.calls
    a=db.advance('fault',0,signal(1),0.)
    b=db.advance('fault',0,signal(1),-0.)
    need(a==b and db.base.native.calls==before and db.snapshot('fault')==after,'duplicate')
    neg=[must_fail(fn)for fn in (lambda:db.advance('fault',0,signal(0),0.),
          lambda:db.advance('fault',0,signal(1),1.),
          lambda:db.advance('fault',2,signal(1)),lambda:db.advance('fault',1,np.ones(32)))]
    db.advance('fault',1,signal(0))
    need(db.advance('fault',0,signal(1),0.)==a and db.snapshot('fault')['cursor']==2,'old receipt')
    db.divide('fault','split','grand')
    need(db.snapshot('grand')['q']==db.snapshot('fault')['q'] and db.snapshot('grand')['cursor']==2,'frontier')
    db.advance('grand',2,signal(0))
    db.advance('fault',2,signal(1))
    gr=db.replay('grand','replayed')
    need(gr==db.snapshot('grand')and db.snapshot('grand')['sha']!=db.snapshot('fault')['sha'],'fork')
    db.begin('p','negative')
    db.db.execute("UPDATE locks SET payload=3 WHERE session='negative'")
    neg.append(must_fail(lambda:db.snapshot('negative')))
    db.db.execute("UPDATE locks SET payload=0 WHERE session='negative'")
    db.load('negative')
    return db,dict(cutpoints=reports,retry_core_calls=0,rejections=neg,ancestral_replay=True,
                   forked_answers=[db.snapshot(s)['q']for s in ('grand','fault')])

def race(factory,session,same):
    # Two independent processes and connections. Sort outcomes, never force a winner.
    rd,wr=os.pipe();ready,ack=os.pipe();children=[]
    for j in range(2):
        pid=os.fork()
        if pid==0:
            try:
                db=factory()
                os.write(ack,b'x')
                if os.read(rd,1)!=b'!':os._exit(88)
                n=db.base.native.calls
                try:db.advance(session,0,signal(j if not same else 1))
                except ValueError as e:
                    if 'same event index' in str(e):os._exit(23)
                    raise
                os._exit(21 if db.base.native.calls!=n else 22)
            except BaseException:os._exit(90)
        children.append(pid)
    os.close(ack);os.close(rd)
    for j in range(2):need(os.read(ready,1)==b'x','race ready')
    os.write(wr,b'!!');os.close(wr);os.close(ready)
    status=sorted(os.waitstatus_to_exitcode(os.waitpid(pid,0)[1])for pid in children)
    need(status==[21,22 if same else 23],'race result')
    db=factory()
    z=db.snapshot(session)
    matched=db.pair(session,0)
    expected=1 if np.frombuffer(db.one('SELECT input FROM events WHERE session=?',session)[0],
                               dtype='<f8')[1]==1 else 0
    need(z['cursor']==1 and z['q']==matched[1]==expected and (not same or expected==1),'concurrent post')
    db.close()
    return dict(outcomes=status,stored=1,consistent=True)
def assess(m,h,port,arms):
    # Independent diagnostic trajectories; nothing in this function proposes or installs weights.
    names=list(arms);funcs=[port.get(arms[k])for k in names]
    def stats():
        return {n:dict(event_errors=0,memory_errors=0,gain=0,loss=0,first_symbol=None,
                       first_memory=None,first_loss=None)for n in names}
    counts=[]
    def check(hist,s,live,expected,c,dt,res):
        nonlocal counts
        st=h.pulse(m,s,None if c==2 else c,dt)[1]
        x=coordinates(st)
        ans=expected if c==2 else 2*(expected%2)+c
        hit=[]
        branch=[]
        for name,fn,q in zip(names,funcs,live):
            a,token,recognised=fn(x,q)
            r=res[name]
            need((a,recognised)==decide(arms[name],x,q),'independent integers')
            ew=recognised!=c;mw=a!=ans
            r['event_errors']+=int(ew);r['memory_errors']+=int(mw)
            hit.append(not mw);branch.append(a)
            r['gain']+=int(hit[-1]and not hit[0]);r['loss']+=int(hit[0]and not hit[-1])
            for k,v in [('first_symbol',ew),('first_memory',mw),('first_loss',hit[0]and not hit[-1])]:
                if v and (r[k]is None or len(hist)<len(r[k])):r[k]=hist
        counts[-1]+=1
        return st,branch,ans
    tree=stats();counts.append(0)
    def visit(hist,s,live,expected,depth):
        if not depth:return
        for c in range(3):
            w=hist+str(c)
            a=check(w,s,live,expected,c,1.,tree)
            visit(w,*a,depth-1)
    empty=[0]*len(names)
    visit('',m.initial(),empty,0,7)
    need(counts[0]==3279 and tree['bad_union']['first_loss']=='10','bad merge regression')
    # New random streams are frozen diagnostics, not used by learning.
    rng=random.Random(2026123007)
    hold=stats();counts.append(0)
    for i in range(24):
        s=m.initial();q=empty;target=0
        for j in range(64):
            c=rng.randrange(3)
            s,q,target=check(f'{i}.{j}',s,q,target,c,.5+rng.randrange(1025)/1024,hold)
    need(tree['weaker_a']['first_symbol'] and tree['weaker_b']['first_symbol'],'weaker arms')
    minimal={}
    for tag,w in [('weaker_a','0000001'),('weaker_b','0100002'),('bad_union','10')]:
        s=m.initial();q=0;target=0
        for c in w:
            s=h.pulse(m,s,None if c=='2'else int(c),1.)[1]
            q,t,det=port.get(arms[tag])(coordinates(s),q)
            if c!='2':target=2*(target%2)+int(c)
        need(det!=int(w[-1]),'weaker witness')
        minimal[tag]=dict(ticks=w,symbol=det,memory=q,expected=target)
    for r in (tree,hold):
        need(all(r[k]['memory_errors']==r[k]['event_errors']==0 for k in ('merge','ac','full_q20')),'certified')
    return dict(order=names,counts=counts,minimal=minimal,exhaustive=tree,random_diagnostic=hold,seed=2026123007)
def experiment(m,h0,port,cover,tmp):
    from paired_owner import Ledger
    from tools.hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep
    native=NativeAffineStep(tmp)
    def factory(where=None):return Ledger(Path(tmp)/'only.sqlite',native,port,cover,where)
    db=factory();db.register('p',m)
    out={}
    db,out['events']=check_events(db,factory)
    db.begin('p','zero')
    db.begin('p','old')
    src=stream(db,'old','12')
    out['pre']=db.snapshot('old')
    for tag in ['a','b','c','ab','ba','ac']:db.divide('zero',tag,tag)
    arms={'base':BASE};heads={};reports={}
    for tag,hist,ray in [('a','000001','bias'),('b','12','bias'),('c','12','tilt')]:
        logs=stream(db,tag,hist)
        target=int(hist.replace('2','')[-2:],2)
        need(logs[-1]['payload']!=target,'trigger')
        head,report=db.feedback(tag,0,len(hist)-1,int(hist[-1]),ray)
        heads[tag]=head;arms[tag]=db.weights(head['patch'])
        report.update(trigger=hist,old=logs[-1]['payload'],correct=target)
        report['stale_feedback']=must_fail(lambda:db.feedback(tag,0,len(hist)-1,int(hist[-1]),ray))
        need(db.snapshot(tag)['patch']==key(BASE),'old lease remains')
        corrected=db.replay(tag,'fixed_'+tag)
        need(corrected['q']==target,'replayed correction')
        reports[tag]=report
    out['edits']=reports
    out['edits_without_mutation']=dict(
        dedup=merge(BASE,arms['a'],arms['a'])==arms['a'],
        conflict=must_fail(lambda:merge(BASE,arms['a'],edit(BASE,0,{5:160}))))
    pins=lambda *tags:[(t,heads[t])for t in tags]
    base=db.active('p')
    negative=must_fail(lambda:db.join('p',base,pins('a','b','c')))
    need(db.active('p')==base and not(set(changed(BASE,arms['b']))&set(changed(BASE,arms['c']))),'counterexample')
    out['unsafe']=dict(reason=negative,disjoint_weights=True,published=False)
    order={}
    for s in ['ab','ba','ac']:
        root=db.active(s)
        at,_=db.join(s,root,pins(s[0]),False)
        stale=must_fail(lambda:db.join(s,root,pins(s[1])))
        now,proof=db.join(s,at,pins(s[1]))
        order[s]=dict(first=at['patch'],stale=stale,rebased=now['patch'],proof=proof)
    need(order['ab']['rebased']==order['ba']['rebased'],'order')
    out['order']=order
    # Both complete AB and AC are separately admissible; a second merge still fails.
    sources=[(v,db.active(v)) for v in ('ab','ac')]
    out['unsafe']['certified_siblings']=must_fail(lambda:db.join('p',base,sources))
    need(out['unsafe']['certified_siblings']==negative and db.active('p')==base,'union rejected')
    stages={}
    for stage in ['epoch','version','version_commit']:
        db.close()
        db=crash(factory,stage,lambda q:q.join('p',base,pins('a','b')))
        new=db.active('p')
        if stage=='version_commit':need(new['epoch']==1 and new['patch']==order['ab']['rebased'],'new head')
        else:need(new==base,'no partial publication')
        stages[stage]=[new['epoch'],new['patch'],72]
    out['cutpoints']=stages
    live=db.active('p')
    out['lost_ack_retry']=must_fail(lambda:db.join('p',base,pins('a','b')))
    arms['merge']=db.weights(live['patch'])
    arms['ac']=merge(BASE,arms['a'],arms['c'])
    arms['bad_union']=merge(BASE,arms['merge'],arms['ac'])
    need(key(arms['ac'])==order['ac']['rebased'],'AC identity')
    arms['full_q20']=LINES
    arms['weaker_a']=edit(BASE,0,{5:96})
    arms['weaker_b']=edit(BASE,1,{5:-1248})
    old=db.snapshot('old')
    need(old==out['pre']and db.advance('old',1,signal(2))==src[-1],'old lease')
    out['fixed']=db.replay('old','fixed')
    core_pairs=0
    for a,b in [('a','fixed_a'),('b','fixed_b'),('c','fixed_c'),('old','fixed')]:
        for j in range(db.snapshot(a)['cursor']):
            left,right=[json.loads(db.one('SELECT result FROM events WHERE session=? AND seq=?',s,j)[0])for s in (a,b)]
            x,y=left['values'],right['values']
            need(len(x)==len(y)==28 and np.array(x).tobytes()==np.array(y).tobytes(),'original scores')
            core_pairs+=1
    out['paired_original_rows']=dict(events=core_pairs,columns=28,bit_differences=0)
    _,s,_,q=db.load('old')
    stale_post=h0.pulse(m,s,None,1.)[1]
    stale_q=port.get(arms['merge'])(coordinates(stale_post),q)[0]
    fresh_q=db.advance('fixed',2,signal(2))['payload']
    need((stale_q,fresh_q)==(2,1),'stale checkpoint distinction')
    out['direct_switch_vs_replay']=[stale_q,fresh_q]
    rollback=db.reset('p',live,0)
    bad=db.replay('old','back')
    need(bad['q']==old['q'] and db.snapshot('fixed')['patch']==live['patch'],'rollback')
    returned=db.reset('p',rollback,1)
    need(db.replay('old','return')['q']==1 and returned['epoch']==3,'restore')
    out['recovered_tasks']=dict(old_quarantined=old['q'],fixed=out['fixed']['q'],after_reset=bad['q'],after_restore=1)
    out['rollback_epochs']=[live['epoch'],rollback['epoch'],returned['epoch']]
    out['same_v2_model']=db.one('SELECT count(*) FROM models')[0]==1
    out['only_local_weights']=db.one('SELECT count(*) FROM patch')[0]
    need(out['same_v2_model'],'original')
    db.begin('p','falseclaim')
    db.advance('falseclaim',0,signal(1))
    out['false_feedback']=must_fail(lambda:db.feedback('falseclaim',3,0,0,'bias'))
    need(db.active('p')==returned,'incorrect feedback')
    db.begin('p','race_same');db.begin('p','race_other')
    db.close()
    out['concurrent']=[race(factory,'race_same',True),race(factory,'race_other',False)]
    # Cold reopen without either cache: the versioned weights are rebuilt from SQLite.
    fresh=Native(tmp)
    db=Ledger(Path(tmp)/'only.sqlite',NativeAffineStep(tmp),fresh,cover)
    before=db.base.native.calls
    z=db.snapshot('fixed')
    db.advance('fixed',0,signal(1))
    need(db.base.native.calls==before and z['q']==1 and z['patch']==live['patch'],'cold duplicate')
    zz=db.replay('old','cold')
    need(zz['q']==1 and zz['sha']==old['sha'],'cold replay')
    out['cold']=dict(duplicate_core_calls=0,replay_calls=db.base.native.calls,locked=z,
                     program_matches=all(fresh.stats[k]['patchstep']['source']==port.stats[k]['patchstep']['source']for k in fresh.stats))
    need(out['cold']['program_matches'],'cold executable')
    out['normal_owner_affines_in_parent']=native.calls
    out['arms']=arms
    db.close()
    # Negative control in a separate DB. A direct unpaired call cannot be used safely.
    orphan=Ledger(Path(tmp)/'unpaired.sqlite',NativeAffineStep(tmp),fresh,cover)
    orphan.register('root',m);orphan.begin('root','raw')
    orphan.base.step('raw',0,signal(1))
    out['bypass']=must_fail(lambda:orphan.snapshot('raw'))
    orphan.close()
    return out
def run(src,deps,lease,loop,slot):
    sys.path.insert(0,str(Path(slot).resolve()))
    from slot_trace import bootstrap
    out=dict(protocol='hepta-pair-Q8-transaction-v1',scripts={f:sha256((HERE/f).read_bytes()).hexdigest()for f in
      ('paired_gate.py','paired_native.py','paired_owner.py','paired_run.py')})
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        m,h0,out['identity']=bootstrap(src,deps,lease,loop,tmp)
        h=capture(m,h0,tmp)
        port=Native(tmp);cover=Cover(h.rows)
        out['V2']=m.identity
        out['work']=experiment(m,h,port,cover,tmp)
        out['diagnostic']=assess(m,h,port,out['work']['arms'])
        out['native']=port.stats
        out['core_observation_scalars']=h0.calls+h.calls
    return out
if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),ensure_ascii=False,indent=2))
