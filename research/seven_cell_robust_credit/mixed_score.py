"""Independent set-scoring, exact breakpoint sweep on B, and the untouched test conditions."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
from mixed_source import HERE,PLAN,check,digest,normalized
from trace_source import rows

ONE=1<<24
ARMS=("base","one","raw","safe","veto","exact","exact_safe","transfer","transfer_raw")
SPECIAL=("threshold","threshold_safe","expanded")
GUARDED=("safe","veto","exact_safe","transfer","threshold_safe","expanded")
BOOK="BookRestaurant"


def legal(base,candidate):
    return (len(base)<2 or candidate==base) and (BOOK not in candidate or BOOK in base)


def protection(base,action,target):
    check(legal(base,action),"constraint")
    check(not (len(target)>1 and target==base and action!=target),"protected hit")
    check(not (BOOK not in target and BOOK not in base and BOOK in action),"new booking error")


def sweep(items,labels):
    # Threshold is inclusive. If a label set can be picked, the exact-match
    # thresholds are an interval bounded by its worst member and best non-member.
    count=Counter()
    changes=Counter()
    seen=0
    for values,goal in items:
        count.update(values)
        if not goal<=set(labels):
            continue
        low=max((v for k,v in zip(labels,values,strict=True) if k not in goal),default=-1)+1
        high=min((v for k,v in zip(labels,values,strict=True) if k in goal),default=ONE+1)
        if low<=high:
            changes[high]+=1
            changes[low-1]-=1
            seen+=1
    score=predicted=0
    best=(-1,0,0)
    for t in sorted({ONE+1,*count},reverse=True):
        score+=changes[t]
        predicted+=count[t]
        best=max(best,(score,-predicted,t))
    hits,size,k=best
    answers=[{label for label,v in zip(labels,values,strict=True) if v>=k} for values,_ in items]
    check(sum(len(a) for a in answers)==-size and sum(a==g for a,(_,g) in zip(answers,items,strict=True))==hits,
          "direct threshold check")
    return dict(threshold=k,emitted=-size,correct=hits,upper=seen,intervals=len(count)+1)


def expand(points,old,initial):
    floor=old+(max(0,initial-old)+1)//2
    best=None
    n=improvement=moves=0
    for g in [-1,*sorted(points)]:
        if g>=0:
            n+=points[g]["choices"]
            improvement+=points[g]["delta"]
            moves+=points[g]["multi"]
        if initial+improvement>=floor:
            key=(moves,initial+improvement,-n,g)
            best=max(best,key) if best is not None else key
    if best is None:
        return dict(expansion=None,expanded=0,expanded_hits=old,expanded_multi_gain=0)
    return dict(expansion=best[3],expanded=-best[2],expanded_hits=best[1],expanded_multi_gain=best[0])


def run(dataset,phase,train,panel,ticket,outcomes,*extra):
    q=json.loads(ticket.read_bytes())
    check(q["domain"]==dataset and q["phase"]==phase and q["plan"]==PLAN,"registered phase")
    check(q["proposals"]==digest(outcomes) and q["code"]==digest(HERE/"mixed_head.py"),"immutable proposals")
    a=HERE/("mixed_"+dataset+"_a.json")
    check(digest(a)==q["fit"],"fitted policy")
    lock=json.loads(a.read_bytes())
    labels=q["vocabulary"]
    check(labels==lock["model"]["vocabulary"],"label order")
    train_doc=HERE/("mixed_"+dataset+"_train.json")
    check(digest(train_doc)==lock["training"] and digest(train/"free"/"items")==json.loads(train_doc.read_bytes())["free"],
          "training set")
    seen={normalized(s) for _,s in rows(train/"free"/"items")}
    arms=ARMS
    if phase=="C":
        (dev,)=extra
        d=HERE/("mixed_"+dataset+"_dev.json")
        check(digest(dev/"free"/"items")==json.loads(d.read_bytes())["free"],"dev set")
        seen.update(normalized(s) for _,s in rows(dev/"free"/"items"))
        arms+=SPECIAL
    else:
        check(phase=="B" and not extra,"B first")
    source=HERE/("mixed_"+dataset+("_test.json" if phase=="C" else "_dev.json"))
    inputs=json.loads(source.read_bytes())
    check(inputs["judge"]==digest(panel/"judge"/"items") and inputs["free"]==q["features"]==
          digest(panel/"free"/"items"),"independent channels")
    total={k:Counter() for k in arms}
    unique={k:Counter() for k in arms}
    breakdown={k:defaultdict(Counter) for k in arms}
    sizes=Counter()
    intervals=[]
    points=defaultdict(Counter)
    new=0
    unknown=0
    expansion_changes=0
    files=rows(panel/"free"/"items"),rows(panel/"judge"/"items"),rows(outcomes)
    for (i,text),(j,y),(n,scores,answers,gap,proposed) in zip(*files,strict=True):
        check(i==j==n and len(scores)==len(labels) and all(0<=p<=ONE for p in scores),"alignment")
        check(set(answers)==set(arms),"comparisons")
        truth=set(y)
        unknown+=int(not truth<=set(labels))
        fresh=normalized(text) not in seen
        new+=int(fresh)
        sizes[len(truth)]+=1
        old=set(answers["base"])
        main=set(answers["safe"])
        addition=set(proposed)
        if gap is not None:
            check(gap>=0 and len(main)<2 and len(addition)>=2,"expansion domain")
            protection(old,addition,truth)
            points[gap].update(dict(choices=1,delta=int(addition==truth)-int(main==truth),multi=int(addition==truth)))
        if phase=="B":
            intervals.append((scores,truth))
        else:
            cut=q["selection"]["threshold"]
            more=q["selection"]["expansion"]
            rule={key for key,v in zip(labels,scores,strict=True) if v>=cut}
            check(set(answers["threshold"])==rule and set(answers["threshold_safe"])==(rule if legal(old,rule) else old),
                  "B threshold")
            chosen=old if more is None else addition if gap is not None and gap<=more else main
            check(set(answers["expanded"])==chosen,"B expansion")
            expansion_changes+=int(chosen!=main)
        for name,arr in answers.items():
            act=set(arr)
            check(arr==sorted(act) and act<=set(labels),"action")
            if name in GUARDED:
                protection(old,act,truth)
            stats=dict(n=1,correct=int(act==truth),multi=int(len(truth)>1 and act==truth),
                       extra_booking=int(BOOK in act-truth),missed_booking=int(BOOK in truth-act),
                       fixed=int(old!=truth and act==truth),lost=int(old==truth and act!=truth),
                       changed=int(old!=act),proposed=len(act),target=len(truth),hits=len(act&truth))
            total[name].update(stats)
            if fresh:
                unique[name].update(stats)
            for item in act|truth:
                breakdown[name][item]["hit" if item in act&truth else "extra" if item in act else "miss"]+=1
    check(sum(sizes.values())==q["n"]==inputs["rows"],"denominator")
    for view in [total,unique]:
        for v in view.values():
            check(v["correct"]-view["base"]["correct"]==v["fixed"]-v["lost"],"paired count")
            v["micro_f1"]=round(2*v["hits"]/max(1,v["target"]+v["proposed"]),8)
    main=total["safe"]
    out=dict(plan=PLAN,domain=dataset,phase=phase,source=digest(Path(__file__)),original=digest(source),ticket=digest(ticket),
             summary=total,unseen=unique,unseen_count=new,by_tag=breakdown,sizes=dict(sizes),unknown_truth=unknown,
             booking_applicable=BOOK in labels)
    if phase=="B":
        out["selection"]={**sweep(intervals,labels),**expand(points,total["base"]["correct"],main["correct"])}
    else:
        gates={k:main["correct"]>total[k]["correct"] for k in ("base","threshold_safe","transfer")}
        gates["multi"]=main["multi"]>=total["base"]["multi"]
        if BOOK in labels:
            gates["booking"]=main["extra_booking"]<=total["base"]["extra_booking"]
        out.update(gates=gates,passed=all(gates.values()),selection=q["selection"],expansion_changes=expansion_changes)
    return out


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:3],*map(Path,sys.argv[3:])),sort_keys=True,indent=2))
