"""Constrained output edits for appending eight addresses to a V6 model."""
from time import process_time_ns
import numpy as np
from reg93_memory import start,finish,restore,encode
from lineage_source import check

MARGIN=4.
LIMIT=1.e-4


def project(row,index):
    # Shift competitors upward, then pool precisely those above the fitted target.
    others=np.delete(row,index)+MARGIN
    total=row[index]
    count=1
    for high in sorted(others,reverse=True):
        if high<=total/count:
            break
        total+=high
        count+=1
    level=total/count
    out=np.minimum(row,level-MARGIN)
    out[index]=level
    check(abs(float((out-row).sum()))<1.e-10)
    return out


def design(c,group):
    data=encode([k for k,y,e in group],64)
    return np.column_stack((np.tanh(data@c.A+c.a),np.ones(len(group))))


def edit(group,seed,parent):
    clock=process_time_ns()
    c=start(group,seed,parent)
    initial=c.parameters_digest()
    h=design(c,group)
    w=np.vstack((c.B,c.b))
    scores=h@w
    target=scores.copy()
    for i,(x,y,e) in enumerate(group[24:],24):
        target[i]=project(scores[i],c.catalog.index(y))
    # Row i has one constraint per output including columns added by the append.
    correction,_,rank,sing=np.linalg.lstsq(h,target-scores,rcond=1.e-12)
    if rank!=len(group):
        return None,dict(reason="rank",rank=int(rank))
    updated=w+correction
    if not np.isfinite(updated).all():
        return None,dict(reason="nonfinite")
    c.B,c.b=updated[:-1],updated[-1]
    before=float(np.max(np.abs(h@updated-target)))
    c=finish(c,group,seed,parent,initial,"v6-readout-projection",0,32,clock)
    c=restore(c)
    readback=design(c,group)@np.vstack((c.B,c.b))
    after=float(np.max(np.abs(readback-target)))
    actual=readback[24:]
    gap=min(float(row[j]-np.max(np.delete(row,j),initial=-np.inf))
            for row,(_,value,_) in zip(actual,group[24:],strict=True)
            for j in [c.catalog.index(value)])
    if not (np.isfinite(after) and before<=LIMIT and after<=LIMIT and gap>=MARGIN-2*LIMIT):
        return None,dict(reason="readback",before=before,after=after)
    # This is a numerical and algebraic certificate only. Score old predictions separately.
    return c,dict(rank=int(rank),condition=float(sing[0]/sing[-1]),before=before,after=after,
                  change=float(np.linalg.norm(correction)),min_gap=gap,old_addresses=24,arrivals=8,
                  design_entries=int(h.size),output_entries=int(w.size))
