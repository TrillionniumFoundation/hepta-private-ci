"""Compile a hidden-state bank using the original dense child, before language features."""
from large_lanes import step,inputs,audit,COUNT,ROWS,head,signals,restore,aggregate,diff_state,digest,dct_program,AMP
from large_episodes import child,ROOTS,save,check
import numpy as np, gc
def make(d,size):
    p,w,base,undo=child(size)
    U=dct_program(p).copy()
    res=[]
    facts=[]
    for i in range(0,COUNT,64):
        ids=np.arange(i,i+64)
        h,state,obs=step(p.config,w,inputs(ids),None,True)
        facts.append(audit(ids,obs,state[0]))
        res.append(h.copy())
    H=np.vstack(res)
    decoded=head(w,H)[:,ROWS]
    check((decoded*signals()).min()>.05,'original SCAN')
    restore(w,undo)
    check(aggregate(diff_state(w))==ROOTS[size][0],'undo')
    C=H@U/AMP
    diag=np.diag(C)
    check(diag.min()>.05,'magnitude')
    report=dict(size=size,child=ROOTS[size][1],matrix=digest(H),dct=digest(U),shape=H.shape,
        positive_min=float(diag.min()),positive_max=float(diag.max()),relative_leakage=float(
            (abs(C/diag[:,None]-np.eye(COUNT)).sum(1)).max()),scan_min=float((decoded*signals()).min()),
        cold_switch_bound=min(f['gap_min']for f in facts),restored=True)
    np.savez(d/(size+'.npz'),H=H,U=U)
    print(size,report,flush=True)
    return report
def run(d):
    r={}
    for size in ROOTS:
        r[size]=make(d,size)
        gc.collect()
    save(d,'mass_features.json',r)
