"""Toy preconditions and independent before/after checks on symbolic append-only snapshots."""
from dataclasses import dataclass,replace
from collections import Counter
import json
if __package__:
    from .witness_bounds import need
else:
    from witness_bounds import need


@dataclass(frozen=True)
class Request:
    target:int
    revision:int
    fields:tuple


@dataclass(frozen=True)
class Permit:
    intent:Request
    allow:bool
    start:int
    stop:int
    serial:int


def before_check(permit,request,clock,spent,fields):
    ref=permit.intent
    checks=dict(authority=permit.allow,id=ref.target==request.target,
                revision=ref.revision==request.revision,live=permit.start<=clock<permit.stop,
                unspent=permit.serial not in spent)
    checks.update({k:x==y for k,x,y in zip(fields,ref.fields,request.fields,strict=True)})
    return checks


def row(request):
    return [request.target,request.revision,list(request.fields)]


def after_check(request,before,after,reopened):
    # Ordered append-only target. A correct last row alone cannot prove freshness.
    last=after[-1] if after else [None,None,None]
    return dict(persistent=after==reopened,post_id=last[0]==request.target,
                post_revision=last[1]==request.revision,post_payload=last[2]==list(request.fields),
                one_change=len(after)==len(before)+1,no_other_change=after[:len(before)]==before)


def simulate(i,fault,fields):
    ref=Request(i,2,tuple(1000*j+i for j in range(len(fields))))
    permit=Permit(ref,True,1,5,i+100)
    req=ref
    spent=set()
    now=4
    if fault=="authority":
        permit=replace(permit,allow=False)
    elif fault=="id":
        req=replace(req,target=i+50)
    elif fault=="revision":
        req=replace(req,revision=1)
    elif fault=="live":
        now=permit.stop
    elif fault=="unspent":
        spent.add(permit.serial)
    elif fault in fields:
        changed=list(req.fields)
        changed[fields.index(fault)]+=1
        req=replace(req,fields=tuple(changed))
    pre=before_check(permit,req,now,spent,fields)
    before=[[999,7,[-1]*len(fields)]]
    after=before+[row(req)]
    if fault=="post_id":
        after[-1][0]+=10
    elif fault=="post_revision":
        after[-1][1]-=1
    elif fault=="post_payload":
        after[-1][2][1]+=1
    elif fault=="one_change":
        after.append(row(req))
    elif fault=="no_other_change":
        after[0]=[999,8,[1]*len(fields)]
    elif fault=="stale_snapshot":
        before=before+[row(req)]
        after=before.copy()
    elif fault=="missing":
        after=before.copy()
    # Simulate a restart by serialization in memory. No actual execution or durable I/O is claimed.
    restored=json.loads(json.dumps(before if fault=="persistent" else after))
    post=after_check(req,before,after,restored)
    claim=[row(req),"saved"]
    views=[json.loads(json.dumps(claim)) for _ in range(3)]
    return pre,post,all(v==claim for v in views)


def tests(fields):
    template=simulate(0,None,fields)
    pre,post=[list(x) for x in template[:2]]
    outcomes={}
    for fault in [None,*pre,*post,"stale_snapshot","missing"]:
        counts=Counter()
        for i in range(10):
            first,second,echo=simulate(i,fault,fields)
            checks={**first,**second}
            failing=[k for k,v in checks.items() if not v]
            if fault=="missing":
                need(set(failing)=={"post_id","post_revision","post_payload","one_change"},"absence")
            elif fault=="stale_snapshot":
                need(failing==["one_change"],"stale same row")
            else:
                need(failing==([fault] if fault else []),"isolation")
            counts["copies_agree"]+=echo
            counts["pre_pass"]+=all(first.values())
            counts["post_pass"]+=all(second.values())
            counts["complete_pass"]+=all(checks.values())
            if fault in checks:
                counts["omit_one_pass"]+=all(v for k,v in checks.items() if k!=fault)
        outcomes[fault or "valid"]=dict(counts)
    return dict(semantic_pre=pre,sink_post=post,valid=10,
                mutations=10*(len(outcomes)-1),scenarios=outcomes)
