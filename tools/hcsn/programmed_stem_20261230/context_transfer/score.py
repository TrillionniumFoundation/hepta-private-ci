"""Scoring is called only after the decision digest is finalized."""
from collections import Counter,defaultdict
import re
import numpy as np
from .model import LABELS,SPEC,NAMES,need,params


def exact(y,p,b):
    valid=y>=0
    cm=np.zeros((8,8),int)
    np.add.at(cm,(y,p),1)
    improved=(p==y)&(b!=y)
    harmed=(p!=y)&(b==y)
    count=lambda mask:[int((mask&(y==j)).sum()) for j in [*range(7),-1]]
    return dict(confusion=cm.tolist(),right=np.diag(cm).tolist(),
                positive_correct=int((valid&(y==p)).sum()),
                wrong_action=int((valid&(p>=0)&(p!=y)).sum()),missed=int((valid&(p<0)).sum()),
                false=int(((~valid)&(p>=0)).sum()),gain=count(improved),loss=count(harmed),
                introduced=int(((~valid)&(p>=0)&(b<0)).sum()),
                removed=int(((~valid)&(p<0)&(b>=0)).sum()),changed=int((p!=b).sum()))


def tagged(s,f):
    result=set()
    for h in f.get('slots',[]):
        a,b=h['start'],h['exclusive_end']
        need(0<=a<b<=len(s))
        result.add((SPEC['slots'].get(h['slot'],'unmapped_'+h['slot']),a,b))
    return result


def canonical(f):
    times=set()
    for act in f.get('actions',[]):
        if act.get('act')!='INFORM' or SPEC['slots'].get(act.get('slot'))!='time':
            continue
        for value in act.get('canonical_values',[]):
            match=re.fullmatch(r'([01]?\d|2[0-3]):([0-5]\d)(?::00)?',value)
            if match:
                times.add('%02d:%s'%(int(match[1]),match[2]))
    return next(iter(times)) if len(times)==1 else None


def spans(rows):
    counts=defaultdict(Counter)
    kinds=defaultdict(lambda:defaultdict(Counter))
    for text,frame,y,pred,outputs in rows:
        if y<0:
            continue
        gold=tagged(text,frame)
        time=canonical(frame)
        oracle=outputs.get(y)
        if oracle is None:
            oracle=params(y,text)
        for arm,guess in [*zip(NAMES,pred),('oracle_task',y)]:
            proposed,status,minute=(oracle if arm=='oracle_task' else
                                    outputs.get(guess,((),'abstain',None)))
            got=set(proposed)
            c=counts[arm]
            same=(y==guess)
            c['supported']+=1
            c['explicit']+=bool(gold)
            c['explicit_action_ok']+=bool(gold) and same
            c['exact_action_slots']+=same and gold==got
            c['exact_nonempty']+=bool(gold) and same and gold==got
            c['empty_expected_spurious']+=not gold and bool(got)
            c['empty_expected']+=not gold
            c['canonical_time_readable']+=time is not None
            c['canonical_time_exact']+=time is not None and same and minute==time
            c['status_'+status]+=1
            for k in sorted({z[0] for z in gold|got}):
                h=kinds[arm][k]
                subset={x for x in gold if x[0]==k}
                found={x for x in got if x[0]==k}
                h['gold']+=len(subset)
                h['predicted']+=len(found)
                h['exact_with_action']+=len(found&subset) if same else 0
    return dict(tasks=counts,by_kind=kinds)


def score(raw):
    rows=[]
    labels=[]
    for s,f,pred,outputs in raw:
        name=f['service']+'.'+f['state']['active_intent']
        labels.append(name)
        rows.append((s,f,SPEC['actions'].get(name,-1),pred,outputs))
    y=np.array([r[2] for r in rows],dtype='i1')
    p=dict(zip(NAMES,np.array([r[3] for r in rows],dtype='i1').T,strict=True))
    metrics={k:exact(y,v,p['field']) for k,v in p.items()}
    comparison={k:exact(y,p['child'],p[k]) for k in NAMES if k!='child'}
    sources=defaultdict(Counter)
    for j,t in enumerate(labels):
        u=sources[t]
        u['n']+=1
        for k,v in p.items():
            if y[j]>=0:
                u[k+'_correct']+=int(v[j]==y[j])
            else:
                u[k+'_false']+=int(v[j]>=0)
    return dict(n=len(rows),labels=list(LABELS)+['reject'],
                support=[int((y==k).sum()) for k in [*range(7),-1]],
                relative_field=metrics,child_vs=comparison,by_source=sources,slots=spans(rows))
