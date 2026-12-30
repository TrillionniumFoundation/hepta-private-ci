"""Receipts are aggregate. All evaluation metadata remains on this side of the boundary."""
from collections import Counter,defaultdict
from dialogue_state import normalize as N
from context_transfer.model import need
from .model import MODES,EMPTY
from .old import F,FIELDS

PRIMARY='ground'
DETAIL={'ground','alias','direct','no_system'}
PAIRS=('alias','direct','no_system','no_selection','allow_assertion','keep_cancel','keep_shift','no_expiry')


def summarize(rows,outputs):
    support=Counter()
    errors=Counter()
    counts={k:Counter() for k in MODES}
    slots={k:{f:Counter() for f in FIELDS[1:]} for k in DETAIL}
    deltas={k:Counter() for k in PAIRS}
    trace=defaultdict(Counter)
    for (history,x,(_,svc,task,gold,scope)),pred in zip(rows,outputs,strict=True):
        turns=(*history,('USER',x))
        support['n']+=1
        target=task in F.SPEC or task in ('book_restaurant','state_proxy')
        full=target and all(gold[1:])
        family='full' if full else 'partial' if target else 'outside'
        support[family]+=1
        if pred is None:
            support['unreadable']+=1
            pred=dict.fromkeys(MODES,EMPTY)
        outcome={}
        for k,(active,got) in pred.items():
            c=counts[k]
            ready=bool(active and all(got))
            need(len(got)==3 and (active or not any(got)))
            c[family+'_routed']+=int(active)
            c[family+'_ready']+=int(ready)
            if not target:
                c['outside_old_rows']+=sum(1 for p in got if p and p[0]<len(history))
            match=[]
            for i,p in enumerate(got,1):
                if p:
                    j,a,b,u,kind,v,w=p
                    need(0<=j<=u<len(turns) and 0<=a<b<=len(turns[j][1]))
                    if k not in ('alias','direct'):
                        need((u==j and kind=='assertion') or turns[u][0]=='USER')
                    value=turns[j][1][a:b]
                if not target:
                    continue
                name=FIELDS[i]
                q=slots[k][name] if k in DETAIL else None
                if not gold[i]:
                    if q is not None:
                        q['no_standard_value']+=1
                        q['unexpected']+=int(bool(p))
                    match.append('none')
                    continue
                if not p:
                    match.append('missing')
                    if q is not None:
                        q['missing']+=1
                    continue
                ok=N.equiv(i,value,gold[i]) not in ('mismatch','absent')
                tag='right' if ok else 'wrong'
                match.append(tag)
                c['slot_'+tag]+=1
                if q is not None:
                    q[tag]+=1
                    q['system_'+tag]+=int(turns[j][0]=='SYSTEM')
                if j<len(history):
                    c['old_'+tag]+=1
                    if scope[j] and svc not in scope[j]:
                        c['cross_'+tag]+=1
                if k==PRIMARY:
                    trace[name+'.'+kind][tag]+=1
            good=bool(full and ready and match==['right']*3)
            bad=bool(full and ready and not good)
            if full:
                c['exact']+=int(good)
                c['wrong']+=int(bad)
                c['missing']+=int(not ready)
                if k==PRIMARY and not good:
                    cause='+'.join(FIELDS[i+1]+'_'+z for i,z in enumerate(match) if z!='right')
                    errors[cause if active else 'unrouted']+=1
            outcome[k]=(good,bad,active,ready,match)
        good,bad,active,ready,match=outcome[PRIMARY]
        for k in PAIRS:
            g,b,a,r,m=outcome[k]
            c=deltas[k]
            if full:
                c['gain']+=int(good and not g)
                c['loss']+=int(g and not good)
                c['bad_gain']+=int(bad and not b)
                c['bad_loss']+=int(b and not bad)
                if k in ('alias','direct'):
                    for name,u,v in zip(FIELDS[1:],m,match):
                        if u!=v:
                            c[name+'.'+u+'_to_'+v]+=1
            if not target:
                c['false_added']+=int(active and not a)
                c['false_removed']+=int(a and not active)
    return dict(support=support,counts=counts,fields=slots,changes_vs=deltas,
                ground_error_combinations=errors,ground_sources=trace)
