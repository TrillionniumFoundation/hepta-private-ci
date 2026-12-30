"""External protocol and auditor. The teacher is separate from the integer feedback API."""
from adapt import *
from collections import Counter
from bank import physical_score
SEEN=18
INPUT=((CODES+1)//2).astype(np.int64)
def instances():
    rng=np.random.Generator(np.random.PCG64(83124519))
    fresh=rng.integers(-4096,4097,size=(20,7),dtype=np.int64)
    gain=rng.choice(np.array([*range(-8,0),*range(1,9)],np.int64),size=20)
    trig=np.array(TRIPLES)[rng.integers(0,35,size=20,dtype=np.int64)]
    old=np.asarray(json.loads((HERE.parent/'stem_capacity'/'COLUMNS.json').read_bytes())['columns'],np.int64).T
    assert old.shape==(SEEN,7)
    base=np.vstack((old,fresh[SEEN:]))
    return {'archived':(base,np.zeros(N,np.int64),trig),'interacting':(base,gain,trig),'new':(fresh,gain,trig)}

def truth(w,c,t):
    return w@INPUT.T+c[:,None]*((MASKS[None,:]&t[:,None])==t[:,None])

def algebra(log):
    # Independent solver uses an odd triangle and forward substitution.
    y=dict(log)
    first=(y[3]+y[5]-y[6])//2
    a=[first]
    for j in range(6):a.append(y[3<<j]-a[-1])
    linear=np.array(a)@INPUT.T
    c=y[127]-sum(a)
    if c==0:return linear,linear
    ok=[]
    for t in TRIPLES:
        if all(linear[q]+c*int((t&q)==t)==v for q,v in log):ok.append(t)
    assert len(ok)==1
    return linear+c*((MASKS&ok[0])==ok[0]),linear

def results(pred,y,mask):
    a=abs(pred-y)[mask]
    return dict(count=int(a.size),exact=int((a==0).sum()),mae=float(np.mean(a)),peak=int(a.max()))
def outputs(m):
    y=m.res.raw(m.W)
    ref=m.res.reference(m.W)
    cert=np.stack([p.certain() for p in m.programs()])
    return y,np.rint(y).astype(np.int64),ref,cert
def evaluation(params):
    y=truth(*params)
    train=np.arange(N)<SEEN
    held=train[:,None]&HOLD[None,:]
    nofeedback=(~train[:,None])&HOLD[None,:]
    model=Learner()
    original=model.fingerprint()
    history=[[] for i in range(N)]
    receipts=[]
    epochs=[]
    base_y,pred,_,cert=outputs(model)
    covered=np.zeros_like(y,bool)
    counts=Counter()
    scores=pred==y
    peak=0
    while True:
        before,known=scores.copy(),cert.copy()
        count=Counter()
        for i in range(SEEN):
            j=model.next_probe(i)
            if j is None:continue
            assert not HOLD[j] and not covered[i,j]
            reply=int(y[i,j])
            ticket,err,written,active=model.observe(i,j,reply)
            history[i].append((j,reply))
            receipts.append(ticket)
            covered[i,j]=True
            count['observations']+=1
            count['residual_nonzero']+=int(err!=0)
            count['bit_writes']+=written
            count['derived_changes']+=active
            # Fail hard on any loss of evidence or any numerically changed old certificate.
            current=np.rint(model.res.raw(model.W)).astype(np.int64)
            assert np.array_equal(pred[cert],current[cert])
            assert np.array_equal(current[covered],y[covered])
            keep=np.arange(N)!=i
            assert np.array_equal(current[keep],pred[keep])
            pred=current
        if not count:break
        counts.update(count)
        raw,pred,ref,cert=outputs(model)
        assert np.all(~known|cert)
        assert np.array_equal(pred[cert],y[cert])
        assert np.array_equal(pred,np.rint(ref))
        peak=max(peak,float(np.max(abs(raw-ref))))
        scores=(pred==y)
        active=held&cert
        epochs.append(dict(updates=dict(count),old_correct_lost=int((before&~scores&held).sum()),
            newly_correct=int((~before&scores&held).sum()),eager_correct=int((scores&held).sum()),
            certified=int(active.sum()),certified_errors=int((~scores&active).sum()),
            max_f32_f64=float(abs(raw-ref).max()),max_to_integer=float(abs(raw-pred).max()),
            retained_receipts=int(covered.sum()),joint_version=model.fingerprint()))
        assert len(epochs)<=14
    assert np.all(cert[held]) and not np.any(cert[nofeedback])
    assert np.array_equal(y[train],pred[train])
    prior=np.zeros_like(y)
    linear=np.zeros_like(y)
    direct=np.zeros_like(y)
    for i in range(SEEN):
        direct[i],linear[i]=algebra(history[i])
        for q,r in history[i]:prior[i,q]=r
    assert np.array_equal(direct[train],y[train])
    other=train[:,None]&~covered&~held
    # Never use this shadow world for fitting. It agrees on every probe.
    outside=y+HOLD.astype(np.int64)[None,:]
    assert np.array_equal(outside[covered],y[covered])
    record=model.export()
    restored=Learner.restore(record)
    assert np.array_equal(outputs(restored)[1],pred)
    bits=model.bits()
    raw_bits=physical_score(model.mem._axes,model.mem._W)
    assert np.array_equal(raw_bits>0,bits.astype(bool))
    changed=0
    for p in range(0,M,7):
        assert model.mem.score(*[row for row in (model.res.x[0],model.res.q[p])])*int(bits[0,p]*2-1)>0
        changed+=1
    report=dict(teacher=sha(y.astype('<i8').tobytes()),updates=dict(counts),epochs=epochs,
        main=results(pred,y,held),linear=results(linear,y,held),direct=results(direct,y,held),
        frozen_zero=results(np.zeros_like(y),y,held),memorize_fill_zero=results(prior,y,held),
        memorize_covered=int((covered&held).sum()),other_unseen=results(pred,y,other),
        new_sources_eager=results(pred,y,nofeedback),new_sources_accepted=int(cert[nofeedback].sum()),
        outside=results(pred,outside,held),memory_verified=int(bits.size),individual_bit_checks=changed,
        final_f32_error=float(np.max(abs(raw[train]-y[train]))),worst_f32_f64=peak,whole=results(pred,y,train[:,None]&np.ones_like(y,bool)),
        per_source_observations=[len(h) for h in history[:SEEN]],cold_restart=True)
    try:model.undo(receipts[0])
    except ValueError:report['stale_rejected']=True
    else:raise AssertionError()
    for ticket in reversed(receipts):model.undo(ticket)
    assert original==model.fingerprint()
    report['rollback']=True
    return report,record

def adverse():
    m=Learner()
    before=m.fingerprint()
    try:m.observe(0,3,16384)
    except ValueError:pass
    else:raise AssertionError()
    assert before==m.fingerprint()
    try:m.observe(0,6,0)
    except ValueError:pass
    else:raise AssertionError()
    assert before==m.fingerprint()
    # An isolated invalid odd-cycle observation is rejected.
    for _ in range(6):m.observe(0,m.next_probe(0),0)
    prior=m.fingerprint()
    try:m.observe(0,5,1)
    except ValueError:pass
    else:raise AssertionError()
    assert m.fingerprint()==prior
    # One erroneous complement can select a different still-feasible conjunction.
    actual=1+2+64
    targets=((MASKS&actual)==actual).astype(np.int64)
    while True:
        q=m.next_probe(0)
        if q==123:break
        m.observe(0,q,int(targets[q]))
    assert targets[q]==1
    prior=m.fingerprint()
    ticket=m.observe(0,123,0)[0]
    assert m.next_probe(0) is None
    wrong=outputs(m)[1][0]
    assert m.current(0).trigger()==7
    lost=results(wrong[None,:],targets[None,:],HOLD[None,:])
    m.undo(ticket)
    assert prior==m.fingerprint()
    while m.next_probe(0) is not None:
        q=m.next_probe(0)
        m.observe(0,q,int(targets[q]))
    assert np.array_equal(outputs(m)[1][0],targets)
    return dict(range_rejected=True,stale_probe_rejected=True,nonintegral_rejected=True,
                true_trigger=actual,wrong_trigger=7,corrupted_probe=123,wrong_result=lost,
                rollback_and_truth_recovered=True)
def run():
    records={}
    reports=dict(lock=sha((HERE/'LOCK.json').read_bytes()),groups={})
    for k,v in instances().items():
        r,records[k]=evaluation(v)
        reports['groups'][k]=r
    reports['adverse']=adverse()
    return reports,records
if __name__=='__main__':
    report,records=run()
    for name,value in [('RESULTS.json',report),('PROGRAMS.json',records)]:
        with (HERE/name).open('x') as f:f.write(json.dumps(value,indent=1,sort_keys=True)+'\n')
