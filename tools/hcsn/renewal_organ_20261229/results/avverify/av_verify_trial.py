"""Frozen source/transport pilot. This program cannot post, buy or operate a device."""
from pathlib import Path
from collections import Counter,defaultdict
import os,sys,time,json,tempfile,resource
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[name]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_verify_signals as raw
import av_verify_store as store
import av_joint_check as trial
from av_joint_check import must,digest,draft
ALLOW='--private-verify-experiment'

def cohort(records,truth,other):
    # Called only after all sealed rows have been retired.
    # This scores fixed policies and impossibility bounds. It never returns row IDs.
    flags={name:[[0,0],[0,0]]for name in ('media','image','speech','both','manual_review','blocked',
           'agreement','media_agreement','both_agreement','nonconflict','both_raw')}
    outcomes={k:[0,0]for k in ('automatic','review','reject')}
    strata={k:defaultdict(lambda:[0,0])for k in ('admitted','evidence','evidence_plus_agreement','pair','pair_plus_evidence')}
    pred_images=pred_audio=0
    discord=Counter()
    for row,z,rival in zip(records,truth,other,strict=True):
        proposal,ok,v,a,category=row
        match=proposal==z
        agree=proposal==tuple(rival)
        y=int(match);pred_images+=int(proposal[0]==z[0]);pred_audio+=int(proposal[1]==z[1])
        outcomes[category][y]+=1
        policies=dict(media=ok,image=ok and v==1,speech=ok and a==1,both=category=='automatic',
            manual_review=category=='review',blocked=category=='reject',
            agreement=agree,media_agreement=ok and agree,both_agreement=category=='automatic' and agree,
            nonconflict=ok and min(v,a)>=0,both_raw=v==a==1)
        for name,passed in policies.items():flags[name][y][int(passed)]+=1
        if ok:
            discord['same_pair_wrong']+=int(agree and not match)
            discord['strong_conflict_removed_wrong']+=int(category=='reject'and not match)
            discord['strong_conflict_lost_right']+=int(category=='reject'and match)
            for key,x in [('admitted',0),('evidence',(v,a)),('evidence_plus_agreement',(v,a,agree)),
                        ('pair',proposal),('pair_plus_evidence',(proposal,v,a))]:
                strata[key][x][y]+=1
    bounds={}
    for k,q in strata.items():
        # If an action cannot separate members of each equivalence class,
        # retaining a mixed class necessarily admits a false draft.
        cells=q.values()
        bounds[k]=dict(groups=len(q),mixed=sum(w*c>0 for w,c in cells),
            pure_right_sum=sum(c for w,c in cells if w==0),
            right_in_mixed=sum(c for w,c in cells if w>0),
            balanced_decision_error_floor=sum(min(w,c)for w,c in cells))
    joint=[]
    for y in (0,1):
        m,v,a,b=(flags[t][y][1]for t in ('media','image','speech','both'))
        assert max(0,v+a-m)<=b<=min(v,a)
        joint.append(dict(n=m,visual=v,auditory=a,tight_low=max(0,v+a-m),actual=b,
                         tight_high=min(v,a),independence_expectation=v*a/m if m else None))
    return dict(total=len(truth),pair_correct=sum(flags['media'][1]),category_correct=pred_images,
        number_correct=pred_audio,decisions=outcomes,comparisons=flags,errors=dict(discord),
        intersection_wrong_then_right=joint,indistinguishability=bounds)
def generation(path,db,g,rows,views,board,bank,ears):
    audit={};records=[];visible=[];start=time.perf_counter()
    with trial.grant(path,rows,g,audit)as lease:
        for i,x in enumerate(views):
            with lease.hold():
                z=lease.rows[i]
                v,a=raw.signals(x,z)
                items=trial.produce(z,board,bank)
                box=trial.owner.Sealed(lease,i,items)
                try:
                    values=tuple(box.open(lease,i))
                    must(values==items)
                    obs,clock=ears.observe(values)
                    approved=trial.flags(obs,clock,z)['admitted']
                    route=raw.decision(approved,v,a)
                    records.append((z,approved,v,a,route))
                    if route=='automatic':visible.append((i,z[0],z[1],values[5]))
                finally:box.close()
        audit['store']=store.exercise(db,lease,rows,visible)
    must(store.invoke(db,path,rows,g,'resume')=='refused')
    audit['blocked_after_rust_withdrawal']=True
    audit['seconds']=time.perf_counter()-start
    return audit,records
def run(root,elf,observer,first,second,images,labels,speech,flag):
    must(flag==ALLOW)
    t=time.perf_counter();cpu=time.process_time()
    lock=ROOT/'av_verify_lock.json';pins=json.loads(lock.read_text())
    rules=json.loads((ROOT/'av_verify_rules.json').read_text())
    must(digest(ROOT/'av_verify_signals.py')==rules['signals'])
    must(digest(ROOT/'av_joint_lock.json')==rules['joint_lock'])
    held=json.loads((ROOT/'av_joint_lock.json').read_text())
    for d in (held['files'],pins['files']):
        must(all(digest(ROOT/k)==v for k,v in d.items()))
    must(digest(root/'hia_q38.py')==held['engine']and digest(elf)==held['native'])
    must(trial.ear.opaque.pins()==json.loads((ROOT/'av_patch_lock.json').read_text())['model'])
    sys.path.insert(0,str(root));from hia_q38 import CarryNative
    h=CarryNative(elf)
    batches=draft.supplied([first,second])
    # Use all rows in their declared order. The two observers receive arrays
    # only. No predicted field or test truth is a decoder argument.
    start=time.perf_counter()
    views=[(raw.see(x),raw.hear(y))for x,y in raw.inputs(images,speech)]
    must(len(views)==120)
    source_seconds=time.perf_counter()-start
    ears=trial.Ears(h,observer)
    try:
        board=trial.ink.Strap(h);bank=trial.make_bank(h,True)
        negative=trial.controls(board,bank,ears)
        with draft.temporary()as path,tempfile.TemporaryDirectory(prefix='av-visibility-',dir=ROOT)as tmp:
            db=Path(tmp)/'candidates.sqlite'
            store.bootstrap(db)
            audit=[];sealed=[]
            for g,rows in enumerate(batches,1):
                outcome,decisions=generation(path,db,g,rows,views,board,bank,ears)
                audit.append(outcome);sealed.append(tuple(decisions))
            must(store.invoke(db,path,batches[0],1,'resume')=='refused')
            must(all(store.snapshots(db,g)[-2:]==[0,0]for g in (1,2)))
            must(not any(q[4]=='automatic' and not q[1]for cohort_ in sealed for q in cohort_))
    finally:ears.close()
    # Only this scoring section introduces truth. The media were already
    # cleared and Rust admissions withdrawn. No row identities are exported.
    import av_joint_score as scoring
    truth=scoring.ground_truth(labels,speech)
    summary=[cohort(data,truth,batches[1-j])for j,data in enumerate(sealed)]
    for j,(s,a)in enumerate(zip(summary,audit)):
        must((s['category_correct'],s['number_correct'],s['pair_correct'])==((64,70,37),(66,82,43))[j])
        must(sum(s['decisions']['automatic'])==a['store']['prepared'])
    must(not any(list(ROOT.glob(p))for p in ('av-visibility-*','av-local-draft-*','joint-clip-*')))
    c=resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(lock=digest(lock),rules=digest(ROOT/'av_verify_rules.json'),source_seconds=source_seconds,
      inputs=120,asr_views=240,binary=digest(draft.BIN),audit=audit,cohorts=summary,
      synthetic_failures_blocked=len(negative),stale_generation_denied=True,external_actions=0,
      q38=h.calls,total_seconds=time.perf_counter()-t,python_cpu=time.process_time()-cpu,
      child_cpu=c.ru_utime+c.ru_stime,peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
      peak_child_rss=c.ru_maxrss)
if __name__=='__main__':
    must(len(sys.argv)==10)
    print(json.dumps(run(*map(Path,sys.argv[1:9]),sys.argv[9]),sort_keys=True,indent=2))
