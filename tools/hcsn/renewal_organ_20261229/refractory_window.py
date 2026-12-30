"""Compile a short-window jump flag into mass-preserving HIA Q38 rows."""
from pathlib import Path
from hashlib import sha256
from math import ceil
import json
import argparse
import numpy as np
import count_bridge as cb

Q,S,check=cb.Q,cb.S,cb.check


def tail(law,p,date,size):
    a=law.evaluate(*p,date,0.)['tails']
    check(len(a)<=size,'tail storage')
    return np.pad(np.r_[1.,a],(0,size-len(a)))


def one(law,p,left,right,size):
    check(left<right and right-left<=p[-1],'one jump window')
    before,after=[tail(law,p,date,size) for date in (left,right)]
    mass=before[:-1]-before[1:]
    joint=np.diag(before[:-1]-after[1:])
    jump=after[1:]-before[1:]
    check(min(jump.min(),joint.min())>=-1e-13 and jump[-1]==0,'bad transition')
    joint+=np.diag(jump[:-1],1)
    joint=np.maximum(0,joint)
    check(abs(joint.sum()-1)<1e-12,'joint mass')
    return mass,joint


def schedule(law,p,s,t,n,partitions,engine,mirror):
    # The anchor is a fixed observation of exactly n events at s.
    # Propagate the two probabilities (no additional event, already fired).
    dim=ceil(t/p[-1])+3
    start=tail(law,p,s,dim)
    den=start[n]-start[n+1]
    check(den>1e-11 and t-s<=p[-1],'invalid anchor')
    source=(Q,0)
    program=[]
    worst=0.
    for date in np.linspace(s,t,partitions+1)[1:]:
        current=tail(law,p,date,dim)
        desired=(start[n]-current[n+1])/den
        check(-1e-11<=desired<=1+1e-11,'survival')
        target=round(Q*desired)
        previous=source[0]
        check(0<=target<=previous,'nonmonotone target')
        r=S if previous==0 else (S*target+previous-1)//previous
        w=((0,0,r,0,0),(1,1,r,0,S-r))+((0,)*5,)*18
        x=source+(0,)*30
        rounding=(0,S-1)+(0,)*18
        out,rest=engine.step(x,w,rounding)
        check((out,rest)==mirror.step(x,w,rounding),'HIA backend')
        check(out[:2]==(target,Q-target) and not any(out[2:]),'mass ledger')
        for i in range(2):
            check(divmod(source[i]*r+i*((S-r)*Q+S-1),S)==(out[i],rest[i]),'Q38')
        worst=max(worst,abs(out[0]/Q-desired))
        program.append(r)
        source=out[:2]
    check(worst<=.5/Q+2e-14,'grid')
    return source,program,worst


def main(path,reference):
    law=cb.upstream(path)
    engine,mirror=cb.h.CarryNative(),cb.h.CarryAssembly()
    evidence=json.loads(reference.read_text())
    check(evidence["source"]==cb.PIN and evidence["script"]==sha256(Path(cb.__file__).read_bytes()).hexdigest() and len(evidence["rows"])==12,"prior")
    rows=[]
    for base in evidence['rows']:
        s,_,t=base['dates']
        p=base['parameters']
        if t-s>p[-1]:
            continue
        dim=ceil(t/p[-1])+3
        rank=ceil(s/p[-1])+1
        first,gold=one(law,p,s,t,dim)
        target=np.asarray(base['joint'])
        diff=float(abs(gold[:target.shape[0],:target.shape[1]]-target).sum())
        check(diff<1e-12,'different formula')
        trials={}
        for partitions in (2,4,16,64):
            times=np.linspace(s,t,partitions+1)
            naive=np.eye(dim)
            for left,right in zip(times[:-1],times[1:],strict=True):
                mass,k=one(law,p,left,right,dim)
                cond=np.divide(k,mass[:,None],out=np.zeros_like(k),where=mass[:,None]>0)
                naive=naive@cond
            ordinary=first[:,None]*naive
            check(abs(ordinary.sum()-1)<1e-12,'composition')
            q=np.zeros_like(gold)
            programs=[]
            worst=0.
            for n in range(rank):
                weights,block,gap=schedule(law,p,s,t,n,partitions,engine,mirror)
                q[n,n:n+2]=first[n]*np.asarray(weights)/Q
                programs.append(block)
                worst=max(worst,gap)
            naive_violation=float(np.triu(ordinary,2).sum())
            gap=float(abs(q-gold).sum()/2)
            check(naive_violation>0 and not np.triu(q,2).any() and gap<=.5/Q+2e-14,
                  'forbidden transition or rounding')
            check(abs(q.sum()-1)<1e-12,'outgoing mass')
            if partitions==2:
                check(abs(naive_violation-base['forbidden_mass_composed'])<1e-12,
                      'two-interval disagreement')
            trials[str(partitions)]=dict(naive_double=naive_violation,
                native_double=float(np.triu(q,2).sum()),native_total_variation=gap,
                max_intermediate_error=worst,program_sha256=sha256(
                    np.asarray(programs,dtype='<i8').tobytes()).hexdigest(),
                program_q38=programs if partitions==4 else None)
        rows.append(dict(parameters=p,start=s,end=t,observed_count_states=rank,
                         max_formula_l1=diff,grids=trials))
    return dict(script=sha256(Path(__file__).read_bytes()).hexdigest(),source=cb.PIN,
                prior=sha256(reference.read_bytes()).hexdigest(),
                native_calls=engine.calls,assembly_calls=mirror.calls,rows=rows)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('model',type=Path)
    ap.add_argument('prior',type=Path)
    ap.add_argument('out',type=Path)
    a=ap.parse_args()
    check(not a.out.exists(),'output exists')
    report=main(a.model,a.prior)
    with a.out.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write('\n')
