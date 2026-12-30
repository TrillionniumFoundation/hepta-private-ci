"""Exploratory decomposition after the primary trial. No reference targets in policy fitting."""
import csv
import json
from collections import Counter
from pathlib import Path
import sys

from student import (SOURCES,HERE,REASONS,toolkit,owner,logs,writes,pending,text,outcomes,
                     score,simulator,COLS,np,re)

def cues(t,order,all_orders):
    card=text(t)
    names=[item.name.lower() for item in order.items]
    literal=bool(re.search('cancel',card))
    mention=any(n in card for n in names)
    partial=any(len(tok)>3 and tok in card for name in names for tok in name.split())
    def has(pattern):
        return bool(re.search(pattern,card))
    direct=has(r'cancel (?:all|any|every|the remaining|whatever)')
    cond=has(r'\b(if|unless|otherwise|unable|cannot|can.t|available)\b')
    explicit=has(r'\b(no longer|not needed|don.t need|not need)\b')
    mistake=has(r'\b(mistake|accidentally|by accident|mistakenly)\b')
    address=has('address')
    simple=has(r'(want|need|like|please) to cancel')
    details=[1,direct,cond,explicit,mistake,simple,address,mention,partial,len(all_orders)==1,
             order.order_id.lower() in card,has(r'\b(except|but not)\b'),has('pending'),
             has('return'),has('exchange'),has('refund'),has('instead'),has('payment')]
    return literal,np.array(details,dtype=float)

def local_rows(tasks,db,traces):
    rows=[]
    for i,t in enumerate(tasks):
        u=owner(db,t)
        o=pending(db,u)
        if not o:
            continue
        teach=np.stack([sum(outcomes(o,traces[t['id'],s],succ) for s in SOURCES)
                        for succ in (False,True)],axis=1)
        for k,versions in zip(o,teach,strict=True):
            literal,z=cues(t,o[k],o)
            rows.append((i,u,k,literal,z,versions))
    return rows

def policy(train,query,mode):
    # Binary operation propensity on cancellation contexts. Optional independent reason slot.
    # The student may abstain on low-confidence proposals.
    chosen=[]
    for x in train:
        if x[3]:
            y=x[5][mode]
            if sum(y):
                chosen.append((x[4],(y[1]+y[2])/sum(y)))
    X=np.array([z for z,y in chosen])
    y=np.array([y for z,y in chosen])
    assert len(chosen)>1
    levels=[1,4,16]
    keys=[('all','reason'),('short','reason'),('all','lexical')]
    out={}
    B=np.stack([x[4] for x in train if x[3]])
    counts=np.stack([x[5][mode] for x in train if x[3]])
    # Grow a soft reason head only on observed teacher calls.
    mask=counts[:,1:].sum(1)>0
    V=B[mask][:,[0,3,4]]
    labels=counts[mask,2]/counts[mask,1:].sum(1)
    w=np.linalg.solve(V.T@V+np.eye(3),V.T@labels)
    for block,reason in keys:
        D=18 if block=='all' else 6
        for lam in levels:
            A=X[:,:D]
            beta=np.linalg.solve(A.T@A+np.eye(D)*lam,A.T@y)
            for cutoff in [.25,.5,.75]:
                name=f'{mode}-{block}-{reason}-{lam}-{cutoff}'
                proposed=[]
                for i,_,order,literal,z,_ in query:
                    p=z[:D]@beta
                    if literal and p>=cutoff:
                        which=int(z[[0,3,4]]@w>.5) if reason=='reason' else int(z[4])
                        proposed.append((order,REASONS[which]))
                out[name]=proposed
    return out

def audit(repo,dest):
    db,tasks,Tool=toolkit(repo)
    traces,meta=logs(repo,tasks)
    data=local_rows(tasks,db,traces)
    records=[]
    for i,t in enumerate(tasks):
        u=owner(db,t)
        query=[x for x in data if x[0]==i]
        train=[x for x in data if x[1]!=u]
        variants={k:c for mode in [0,1] for k,c in policy(train,query,mode).items()}
        variants['scope']=[(k,REASONS[int(z[4])]) for _,_,k,literal,z,_ in query
                           if literal and (z[1] or z[5] or z[3] or z[4])]
        variants['simple']=[(k,REASONS[int(z[4])]) for _,_,k,literal,z,_ in query
                            if literal and (z[1] or z[5])]
        # Fixed class: one of two clear cues, no NLP learned from test labels.
        for q in [1,3,4,5]:
            variants['only'+str(q)]=[(k,REASONS[int(z[4])]) for _,_,k,literal,z,_ in query
                                      if literal and z[q]]
        target=writes(t)
        final=simulator(db,Tool,u,target)
        memo={}
        for name,proposal in variants.items():
            key=tuple(proposal)
            if key not in memo:
                memo[key]=simulator(db,Tool,u,proposal)==final
            records.append((i,name,*score(target,proposal,memo[key])))
    stats={}
    for name in variants:
        a=np.array([r[2:] for r in records if r[1]==name])
        stats[name]=dict(zip(COLS,a.sum(axis=0).tolist()))
    with (dest/'ablation.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['scheme',*COLS])
        for k,v in sorted(stats.items()):
            w.writerow([k,*v.values()])
    with (dest/'details.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['row','scheme',*COLS])
        w.writerows(records)
    for name in sorted(stats,key=lambda k:(-stats[k]['equal'],stats[k]['extra']))[:6]:
        print(name,*stats[name].values())

if __name__=='__main__':
    audit(sys.argv[1],Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
