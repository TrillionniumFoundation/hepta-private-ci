"""Exhaustive tied-block validation and independent per-example enforcement of both constraints."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
from trace_source import HERE,digest,rows,check
from preserve_proof import PLAN,LOCK


def booked(action):
    return {x for x in action if x.startswith("book_")}


def observations(action,truth):
    return dict(n=1,hit=int(action==truth),multiple=int(action==truth and len(truth)>=2),
                single=int(action==truth and len(truth)==1),empty=int(action==truth and not truth),
                extra_booking=int(bool(booked(action)-set(truth))),miss_booking=len(booked(truth)-set(action)),
                booking_hits=len(booked(truth)&set(action)),missed=len(set(truth)-set(action)),
                extra=len(set(action)-set(truth)),wrong_multi=int(len(action)>1 and action!=truth))


def dominates(original,answer,target):
    check(answer==sorted(set(answer)) and (len(original)<2 or answer==original),"keep multi")
    check(booked(answer)<=booked(original),"booking subset")
    check(not (len(target)>1 and original==target and answer!=target),"lost multi-label match")
    check(bool(booked(original)-set(target)) or not booked(answer)-set(target),"new booking error")


def choose(steps,baseline,primary):
    required=max(0,primary-baseline+1)//2
    best=None
    count=delta=multi=0
    for x in [-1,*sorted(steps)]:
        if x>=0:
            count+=steps[x]["count"]
            delta+=steps[x]["correct"]
            multi+=steps[x]["multi"]
        value=primary+delta
        if value>=baseline+required:
            choice=(multi,value,-count,x)
            best=max(best,choice) if best is not None else choice
    check(best is not None,"no admissible expansion")
    return dict(cap=best[3],expansions=-best[2],extra_multi=best[0],hits=best[1],required_gain=required)


def run(root,outputs,ticket):
    meta=json.loads(ticket.read_bytes())
    phase=meta["phase"]
    check(digest(outputs)==meta["issued"] and meta["plan"]==PLAN and meta["library"]==LOCK,"orders")
    check(digest(HERE/"preserve_issue.py")==meta["code"],"generator")
    ref=HERE/("count_"+phase.lower()+".json")
    prev=json.loads(ref.read_bytes())
    old=HERE/("trace_"+phase.lower()+".json")
    check(digest(old)==prev["reference"] and digest(root/"turns")==json.loads(old.read_bytes())["truth"],"labels")
    arms=("base","raw","veto","safe")+(("expand",) if phase=="C" else ())
    total={k:Counter() for k in arms}
    individual={k:defaultdict(Counter) for k in arms}
    by_file={k:Counter() for k in arms}
    per_subject={k:Counter() for k in arms}
    groups=defaultdict(Counter)
    quantity=changed=0
    for (i,file,subject,b,arms_i,regret,candidate),(j,target) in zip(rows(outputs),rows(root/"turns"),strict=True):
        check(i==j and set(arms_i)==set(arms),"subjects")
        origin=arms_i["base"]
        current=arms_i["safe"]
        quantity+=b
        if regret is not None:
            check(regret>=0 and len(current)<2 and len(candidate)>=2,"eligible expansion")
            dominates(origin,candidate,target)
            groups[regret].update(dict(count=1,correct=int(candidate==target)-int(current==target),
                                       multi=int(candidate==target)))
        if phase=="C":
            expand=regret is not None and regret<=meta["cap"]
            check(arms_i["expand"]==(candidate if expand else current),"frozen policy")
            changed+=int(expand)
        for key,a in arms_i.items():
            if key not in ("base","raw"):
                dominates(origin,a,target)
            result=observations(a,target)
            result.update(net=32*result["hit"]-b,changes=int(a!=origin),fixed=int(a==target and origin!=target),
                          harmed=int(a!=target and origin==target))
            total[key].update(result)
            for y in set(a)|set(target):
                item="hit" if y in target and y in a else "extra" if y in a else "miss"
                individual[key][y][item]+=1
            delta=int(a==target)-int(origin==target)
            by_file[key][file]+=delta
            per_subject[key][subject]+=delta
    for k,reference in (("base","base"),("raw","pair")):
        prior=prev["totals"][reference]
        check(total[k]["hit"]==prior["correct"] and total[k]["net"]==prior["net"]
              and total[k]["extra_booking"]==prior["booking_error"] and meta["bytes"]==prior["bytes"]
              and total[k]["n"]==prior["n"] and quantity==prior["orders"]==meta["paid"],"prior totals")
    paired={}
    for k,tab in per_subject.items():
        check(sum(tab.values())==sum(by_file[k].values())==total[k]["hit"]-total["base"]["hit"],"paired")
        paired[k]=dict(win=sum(v>0 for v in tab.values()),tie=sum(v==0 for v in tab.values()),
                       loss=sum(v<0 for v in tab.values()),worst=min(tab.values()))
    output=dict(phase=phase,result=total,by_label=individual,by_file=by_file,paired=paired,
                plan=PLAN,ticket=digest(ticket),source=digest(Path(__file__)),prior=digest(ref),
                additional_independent_confirmation=False)
    if phase=="B":
        output.update(choose(groups,total["base"]["hit"],total["safe"]["hit"]))
    else:
        output.update(cap=meta["cap"],expansions=changed)
    return output


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
