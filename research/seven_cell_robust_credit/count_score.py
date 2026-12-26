"""Score sealed set outputs and freeze one threshold from B. No model loading."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
from trace_source import HERE,check,digest,rows
from trace_judge import tally

BASE=("base","one","pair","exact","single","free_side","paid_side","agree")


def choose(table):
    # Score thresholds at tied block boundaries. A zero threshold is included.
    top=max([0,*table])
    best=(0,0,top)
    changes=all_gain=many_gain=extra=0
    for value in sorted((x for x in table if x>0),reverse=True):
        item=table[value]
        all_gain+=item["gain"]
        many_gain+=item["many"]
        extra+=item["extra"]
        changes+=item["changes"]
        if many_gain>=0 and extra<=0 and all_gain>=0:
            best=max(best,(all_gain,-changes,value-1))
    return best


def score(root,answers,ticket):
    lock=json.loads(ticket.read_bytes())
    phase=lock["phase"]
    check(phase in ("B","C") and digest(answers)==lock["issued"],"frozen outputs")
    check(lock["source"]==digest(HERE/"count_issue.py"),"fixed proposal")
    book=HERE/("trace_"+phase.lower()+".json")
    prev=json.loads(book.read_bytes())
    check(digest(root/"turns")==prev["truth"] and lock["prior"]==prev["prior"],"identities")
    arms=BASE+(("protected",) if phase=="C" else ())
    totals={name:Counter() for name in arms}
    by_arity={n:{k:Counter() for k in arms} for n in ("empty","one","many")}
    labels={name:defaultdict(Counter) for name in arms}
    pairs={name:Counter() for name in arms}
    cases={name:Counter() for name in arms}
    thresholds=defaultdict(Counter)
    bits=seen=0
    for (_,truth),(_,file,subject,paid,gain,actions) in zip(rows(root/"turns"),rows(answers),strict=True):
        check(set(arms)==set(actions) and paid in (0,1),"complete response")
        seen+=1
        bits+=paid
        arity=("empty","one","many")[min(2,len(truth))]
        old=actions["base"]
        before=tally(old,truth,paid,0)
        for name,a in actions.items():
            check(a==sorted(set(a)),"canonical set")
            result=tally(a,truth,paid,0)
            change=result["correct"]-before["correct"]
            result.update(changed=int(a!=old),fixed=int(change>0),harmed=int(change<0))
            totals[name].update(result)
            by_arity[arity][name].update(result)
            for value in set(truth)|set(a):
                kind="hit" if value in a and value in truth else "extra" if value in a else "miss"
                labels[name][value][kind]+=1
            pairs[name][subject]+=change
            cases[name][file]+=change
            if name=="pair" and a!=old:
                check(gain>0,"improvement action")
                thresholds[gain].update(dict(changes=1,gain=change,many=change*int(arity=="many"),
                                            extra=result["booking_error"]-before["booking_error"]))
        if phase=="C":
            check(actions["protected"]==(actions["pair"] if gain>lock["selection"] else old),"B threshold")
    original=prev["summary"]["overall"]["dual"]
    check((seen,bits,lock["bytes"])==(lock["decisions"],lock["orders"],original["bytes"]),"orders unchanged")
    check(all(totals["base"][k]==v for k,v in original.items() if k!="bytes"),"same dual reader")
    for k,v in totals.items():
        v["bytes"]=lock["bytes"]
        check(v["correct"]-totals["base"]["correct"]==sum(cases[k].values())
              ==v["fixed"]-v["harmed"]==sum(pairs[k].values()),"all differences")
        for small in by_arity.values():
            del small[k]["bytes"]
    breakdown={k:dict(won=sum(x>0 for x in v.values()),tied=sum(x==0 for x in v.values()),
                       lost=sum(x<0 for x in v.values()),worst=min(v.values()),best=max(v.values())) for k,v in pairs.items()}
    out=dict(phase=phase,fit=lock["fit"],totals=totals,by_arity=by_arity,by_intent=labels,by_file=cases,
             dialogues=breakdown,ticket=digest(ticket),source=digest(Path(__file__)),reference=digest(book),
             development_only=True,additional_independent_confirmation=False)
    if phase=="B":
        improvement,negative_count,cut=choose(thresholds)
        out.update(threshold=cut,B_improvement=improvement,B_changes=-negative_count)
    else:
        out.update(threshold=lock["selection"])
    return out


if __name__=="__main__":
    print(json.dumps(score(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
