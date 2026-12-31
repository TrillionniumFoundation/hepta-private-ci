"""Re-run all adaptive updates in a reserved front block. Require full legacy bit identity."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import star_bank as s
import star_front as f
from star_front import DATA,POL,ZONE,h,need,SOURCE,assemble,observe,wire,bits

def play(weights,final,typed,plan,export=None):
    np.seterr(over='raise',invalid='raise')
    mother,original,_,trace,ref=assemble(weights,final,typed,plan)
    anchor=mother.digest()
    active=f.configure(mother)
    budget=f.boundary(active)
    raw=h.frozen('star_full.json')
    op,check=s.compiled()
    s.controls(op)
    agent,alog=s.compile_vm(s.VM)
    feed=raw['feedback']
    log=[]
    stages=[]
    saved=[]
    empty=np.zeros((608,2),dtype=np.int64)
    seq=[wire(i) for i in plan['ids']]
    for i,x in enumerate(seq):
        x[(i+1)%5]^=31
    stream=[sum(seq,[])+[31]]
    warm,reference=observe(mother,stream)
    def commit(old,new,label):
        goal=new[ZONE,:2]
        before=old[ZONE,:2]
        delta=f.install(active,before,goal)
        view,err=f.read(active)
        need(np.array_equal(view,goal),'new pane')
        existing,prior,lat=h.read(active)
        drift=bits(lat,ref)
        need(np.array_equal(existing,original) and drift==0,'legacy cold drift')
        need(active.actions()==trace['act'],'actions')
        need(s.event_checks(existing)==trace['events'],'draft')
        now,receipt=observe(active,stream)
        need(np.array_equal(now,warm) and receipt==reference,'legacy history drift')
        # Logical join only for the estimator, after checking both distinct real reads.
        joined=existing.copy()
        joined[ZONE,:2]=view
        need(np.array_equal(joined,new),'union')
        states=dict(tag=label,pin=active.digest(),writes=delta,new_error=err,old_error=prior,
                    same_bits=lat.size,stream=receipt['sha'],joined=s.digest(joined))
        stages.append(states)
        saved.append((goal.copy(),before.copy()))
        return joined
    need(np.array_equal(original[ZONE,:2],empty),'slots')
    after=original.copy()
    after[DATA,:2]=s.encode(raw['initial'])
    after[POL,:2]=s.policy([[0]*4 for _ in range(8)])
    joined=commit(original,after,'initial')
    for j in range(8):
        _,pref=s.unpack(joined)
        choice,_=s.choose(agent,joined,[[0]*4 for _ in range(8)])
        stored,shown,arms,sha=s.predict(op,joined,feed,choice)
        after=joined.copy()
        after[DATA,:2]=stored
        joined=commit(joined,after,'counts'+str(j))
        again,q,opts,ch=s.predict(op,joined,[[0]*3 for _ in range(64)],choice)
        need(ch==sha and q==shown and opts==arms and np.array_equal(again,stored),'forecast')
        record=dict(prior=pref,picks=choice,q=q,parent=sha)
        log.append(record)
        if j<7:
            feed=raw['windows'][j]['all']
            votes=s.awards(opts,feed)
            frozen,new=s.choose(agent,joined,votes)
            need(frozen==choice,'outcome-independent')
            after=joined.copy()
            after[POL,:2]=new
            joined=commit(joined,after,'preference'+str(j))
            record.update(votes=votes,next=s.unpack(joined)[1])
    pin=active.digest()
    # Read the baseline receipt only after the final state is immutable.
    oracle=h.frozen('star_bank.json')
    need(log==oracle['forecasts'],'baseline predictions')
    for state,orig in zip(stages,oracle['states'],strict=True):
        need(state['tag']==orig['tag'] and state['writes']==orig['writes'] and
             state['joined']==orig['field'],'logical digest')
    manifest=dict(anchor=anchor,blank=active.base,pin=pin,source='star_full.json',
        digits=joined[ZONE,:2].ravel().tolist(),scale=budget['scale'],rows=f.OUT.tolist())
    if export:
        with export.open('xb') as out:
            for spec in active.prog.specs:
                out.write(active.w[spec.name])
        with export.open('rb') as inp:
            need(hashlib.file_digest(inp,'sha256').hexdigest()==pin,'export')
    restored=0
    for (source,target),expected in reversed(list(zip(saved,[active.base]+[v['pin'] for v in stages[:-1]],strict=True))):
        f.install(active,source,target)
        need(active.digest()==expected,'undo')
        restored+=1
    need(active.digest()==active.base and mother.digest()==anchor,'isolation')
    SOURCE.check()
    return dict(manifest=manifest,checks=check,agent=alog,ref=reference,stages=stages,restored=restored,
                outputs=len(log)*128,devices=0)

if __name__=='__main__':
    params=list(map(Path,sys.argv[1:]))
    need(len(params) in (3,4),'arguments')
    print(json.dumps(play(*params[:3],json.load(sys.stdin),*params[3:]),sort_keys=True,separators=(',',':')))
