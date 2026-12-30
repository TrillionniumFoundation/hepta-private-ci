"""Interventions, failure modes and active evidence withdrawal."""
from pathlib import Path
from itertools import combinations
from collections import Counter
import json,sys,copy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from trial import (Inducer,World,worlds,select,trace,judged,materialize,verify,
                   ensure,enroll,probes,WORDS,X,TOKENS,digest)


def snapshot(m):
    return dict(state=materialize(m),loss=m.loss.tolist(),
        log={i:row.tolist() for i,row in m.log.items()})


def checks():
    # Keep an example of autonomously generated numeric rows and released evidence.
    m=Inducer()
    w=World(worlds()[13])
    initial=snapshot(m)
    previous=initial
    records=[]
    states=[materialize(m)]
    changed=0
    while True:
        q=m.planner('position',{p for p,_ in records})
        if q is None:break
        y=w.act(q)
        i=len(records)
        m.observe(m.version,i,q,y)
        changed+=sum(a!=b for a,b in zip(previous['state']['terms'],m.W.tolist()))
        previous=snapshot(m)
        records.append((q,y))
        states.append(materialize(m))
    ensure(m.k==1)
    correct=judged(m,records,w)
    # Numeric control on an isolated copy, without changing the release gate.
    edited=copy.deepcopy(m)
    edited.W[:]=0
    _,out,_=edited.batch(X)
    accepted,original,_=m.batch(X)
    flip=int(((out!=original).any(1)&accepted).sum())
    ensure(flip>0)
    # Remove a non-last receipt and restore it by observing the same pair again.
    saved=snapshot(m)
    m.retract(m.version,0)
    forgotten=judged(m,records[1:],w)
    m.observe(m.version,0,records[0][0],w.act(records[0][0]))
    ensure(snapshot(m)==saved)
    for i in reversed(range(len(records))):m.retract(m.version,i)
    ensure(snapshot(m)==initial)
    rejects=0
    for f in [lambda:m.retract(m.version,42),lambda:m.observe(0,12,*records[0]),
          lambda:m.read(('novel',)),lambda:m.read(('qa',)*32),
          lambda:m.observe(m.version,4,('position',0,0,None),(0,0)),
          lambda:m.observe(m.version,7,records[0][0],(19,52))]:
        try:f()
        except ValueError:rejects+=1
        else:raise AssertionError('invalid input accepted')
        ensure(snapshot(m)==initial)
    return dict(replies=records,states=states,changed_rows=changed,exact=correct,
           remove_first=forgotten,zeroed_row_matrix_changes=flip,prior_restored=True,
           invalid_rejected=rejects)


def shift():
    total=Counter()
    for senses in worlds():
        first=World(senses)
        alternate=World((senses[1],senses[0],*senses[2:]))
        m=Inducer()
        old=select(m,first.act,'position')
        before=judged(m,old,alternate)
        total['before_wrong']+=before['wrong']
        total['before_correct']+=before['correct']
        stale_key=len(old)
        probe=probes('position')[1]
        observed=alternate.act(probe)
        m.observe(m.version,stale_key,probe,observed)
        mixed=judged(m,[*old,(probe,observed)],alternate)
        total['empty_after_conflict']+=m.k==0
        total['mixed_refusals']+=mixed['refused']
        for k in range(stale_key):m.retract(m.version,k)
        entries=[(probe,observed)]
        used={probe}
        while True:
            q=m.planner('position',used)
            if q is None:break
            value=alternate.act(q)
            m.observe(m.version,stale_key+len(entries),q,value)
            entries.append((q,value))
            used.add(q)
        recovered=judged(m,entries,alternate)
        total['after_correct']+=recovered['correct']
        total['after_wrong']+=recovered['wrong']
        total['new_receipts']+=len(entries)
        total['runs']+=1
    return total


def violation():
    # Pick the first pair of distinct synthetic response codes exactly distance two apart.
    q=probes('position')
    codes=[]
    for s in worlds():
        w=World(s)
        codes.append([(p,w.act(p)) for p in q])
    u,v=next((i,j) for i,j in combinations(range(24),2)
        if sum(a!=b for a,b in zip(codes[i],codes[j]))==2)
    left=codes[u]
    right=codes[v]
    unequal=[i for i in range(6) if left[i]!=right[i]]
    ambiguous=list(left)
    ambiguous[unequal[0]]=right[unequal[0]]
    def try_code(records,truth_id):
        m=Inducer(1)
        enroll(m,records)
        return judged(m,records,World(worlds()[truth_id]))
    under=try_code(ambiguous,u)
    over=try_code(right,u)
    ensure(under['wrong']==0 and under['remaining']>=2 and over['wrong']>0)
    return dict(distance=2,one_error=under,two_errors=over,
        valid_alternate=try_code(ambiguous,v))


def misspecification():
    # Outside the one-to-one hypothesis. Two words denote the same operation.
    w=World((0,0,1,2))
    # Probing a pair of synonyms can yield a terminal outside the restricted alphabet.
    qs=probes('position')
    direct_answer=w.act(qs[0])
    m=Inducer()
    rejected=False
    try:m.observe(0,0,qs[0],direct_answer)
    except ValueError:rejected=True
    ensure(rejected)
    # A weaker, still feasible prefix permits erroneous extrapolation.
    remaining=[(q,w.act(q)) for q in qs[1:]]
    for n in range(1,len(remaining)+1):
        m=Inducer()
        enroll(m,remaining[:n])
        z=judged(m,remaining[:n],w)
        if z['wrong']:break
    unrestricted=Inducer(free=True)
    observed=select(unrestricted,w.act,'position')
    fixed=judged(unrestricted,observed,w)
    return dict(out_of_alphabet=rejected,first_wrong_or_final=z,
             free_map=fixed)


if __name__=='__main__':
    result=dict(lock=verify(),edits=checks(),shift=shift(),
           noise=violation(),assumptions=misspecification())
    with Path(sys.argv[1]).open('x') as out:
        out.write(json.dumps(result,sort_keys=True,indent=1)+'\n')
    print(result)
