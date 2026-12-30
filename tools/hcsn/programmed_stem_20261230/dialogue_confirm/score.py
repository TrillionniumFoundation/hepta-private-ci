"""Only this and the cohort-selection code see public scoring annotations."""
from collections import Counter
from dialogue_state.normalize import equiv
from context_transfer.model import need
from . import model as M

FIELDS=('time','name','location')


def result(entry,mode):
    turns,pred,tag,refs=entry
    active,items=pred[mode]
    ready=active and all(items)
    full=tag=='full'
    right=True
    counts=Counter()
    counts[tag+'_routed']+=int(active)
    counts[tag+'_ready']+=int(ready)
    if tag in ('partial','full'):
        counts['required_unfilled']+=sum(int(not item and bool(std)) for item,std in zip(items,refs[1:],strict=True))
        counts['asked_slots']+=sum(not x for x in items)
    for i,(label,p) in enumerate(zip(FIELDS,items),1):
        if p:
            j,a,b,u,relation,v,w=p
            need(active and 0<=j<=u<len(turns) and 0<=a<b<=len(turns[j][1]))
            role=turns[j][0]
            counts['system_addresses']+=int(role=='SYSTEM')
            counts['echo_addresses']+=int(relation=='echo')
            if mode=='strict':
                need(role=='USER' and j==u)
        if tag not in ('partial','full'):
            continue
        if not refs[i]:
            counts['extra']+=int(bool(p))
            continue
        if not p:
            counts[label+'_missing']+=1
            right=False
            continue
        good=equiv(i,turns[j][1][a:b],refs[i]) not in ('absent','mismatch')
        counts[label+('_right' if good else '_wrong')]+=1
        counts['old_wrong']+=int(not good and j<len(turns)-1)
        right=right and good
    success=bool(full and ready and right)
    error=bool(full and ready and not right)
    if full:
        counts['exact']+=int(success)
        counts['wrong']+=int(error)
        counts['missing']+=int(not ready)
        counts['complete_deficit']+=sum(x is None for x in items)
    return counts,(success,error,ready,active)


def measure(rows):
    totals=Counter(n=len(rows))
    counts={k:Counter() for k in M.MODES}
    deltas={k:Counter() for k in M.MODES if k!='strict'}
    for entry in rows:
        turns,pred,tag,refs=entry
        totals[tag]+=1
        result_by_mode={}
        for k in M.MODES:
            n,flags=result(entry,k)
            counts[k].update(n)
            result_by_mode[k]=flags
        good,bad,complete,on=result_by_mode['strict']
        for mode,d in deltas.items():
            g,b,r,a=result_by_mode[mode]
            if tag=='full':
                d['added']+=int(good and not g)
                d['lost']+=int(g and not good)
                d['wrong_added']+=int(bad and not b)
                d['wrong_removed']+=int(b and not bad)
            if tag=='outside':
                d['false_added']+=int(on and not a)
                d['false_removed']+=int(a and not on)
    return dict(support=totals,methods=counts,strict_vs=deltas)


def timing(paths):
    out={k:Counter() for k in M.MODES}
    bins=Counter()
    for series in paths:
        need(1<=len(series)<=6 and all(r[2]=='full' for r in series))
        bins[str(len(series))]+=1
        for mode,c in out.items():
            flags=[result(r,mode)[1] for r in series]
            first=next((j for j,q in enumerate(flags) if q[2]),None)
            hit=first is not None
            depth=first if hit else len(series)-1
            c['observed_user_turns']+=1+depth
            c['extra_user_turns']+=depth
            c['ready_immediate']+=int(first==0)
            c['ready_after_wait']+=int(hit and first>0)
            c['not_ready']+=int(not hit)
            c['any_exact']+=int(any(q[0] for q in flags))
            c['first_exact']+=int(hit and flags[first][0])
            c['first_wrong']+=int(hit and flags[first][1])
            c['delayed_exact']+=int(hit and first>0 and flags[first][0])
            c['later_correct_after_wrong']+=int(hit and flags[first][1] and any(q[0] for q in flags[first+1:]))
    return dict(n=len(paths),length=bins,methods=out)
