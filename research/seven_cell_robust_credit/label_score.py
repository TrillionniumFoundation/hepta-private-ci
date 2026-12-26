"""Separate ordinary fixed-count policies from all truth-derived evidence diagnostics."""
from collections import Counter
import json
from pathlib import Path
import sys

from label_issue import VALUES,POLICIES
from nlu_source import HERE,digest,check
from trace_source import rows


def score(root,d,p,record,path):
    ticket=json.loads(record.read_bytes())
    check(ticket["record"]==digest(path) and ticket["source"]==digest(HERE/"label_issue.py")
          and ticket["plan"]==digest(HERE/"LABEL_PLAN.md") and ticket["phase"]==p and ticket["domain"]==d,"ticket")
    info=json.loads((HERE/f"nlu_{d}_{p}_input.json").read_bytes())
    locked=HERE/f"nlu_{d}_{p}.json"
    past=json.loads(locked.read_bytes())
    check(ticket["basis"]==past["ticket"],"upstream")
    gold=root/f"{d}_{p}"/"judge"
    check(digest(gold)==info["judge"],"targets")
    labels=info["labels"]
    flag=labels.index(info["sensitive"])
    arms={k:{name:Counter() for name in VALUES} for k in POLICIES}
    cap=Counter()
    ranks={k:Counter() for k in VALUES}
    for i,((j,base,orders,predictions),(m,y)) in enumerate(zip(rows(path),rows(gold),strict=True)):
        check(i==j==m and set(orders)==set(VALUES)==set(predictions),"coverage")
        b=set(base)
        goal={labels.index(v) for v in y}
        blocked=flag in goal-b
        many=len(b)>1
        ok=goal==b
        cardinality=len(goal)
        length_ok=cardinality==len(b)
        unrestricted=not blocked
        current=unrestricted and (not many or ok)
        informed=unrestricted and (not many or not length_ok or ok)
        cap.update(rows=1,baseline=int(ok),preserve=int(current),true_count=int(informed),
                   no_multi_requirement=int(unrestricted),omitted_sensitive=int(blocked),
                   differing_count=int(informed and not current),same_count=int(unrestricted and not informed))
        for name in VALUES:
            order=orders[name]
            allowed=set(range(len(labels)))-({flag}-b)
            check(len(order)==len(allowed) and set(order)==allowed,"allowed ranking")
            def proposed(n):
                return set(order[:n])
            count_choice=b if many and length_ok else proposed(cardinality)
            no_limit=b if many else proposed(cardinality)
            oracle_order=(count_choice==goal)
            prior_order=(no_limit==goal)
            check((not oracle_order or informed) and (not prior_order or current),"attainability")
            ranks[name].update(oracle_length=int(oracle_order),protected_prefix=int(prior_order),
                               protected_prefix4=int((cardinality<=4 and prior_order) or ok),
                               changed_by_fact=int(count_choice!=no_limit),added_by_fact=int(oracle_order and not prior_order))
            for k in POLICIES:
                old=set(predictions["original"][k])
                a=set(predictions[name][k])
                check(len(a)==len(old) and a==(b if many else proposed(len(old))) and flag not in a-b,
                      "fixed output length")
                exact=a==goal
                arms[k][name].update(n=1,correct=int(exact),multi=int(exact and cardinality>1),
                                     extra=int(flag in a-goal),missed=int(flag in goal-a),changed=int(a!=old),
                                     fixed=int(exact and old!=goal),lost=int(not exact and old==goal),
                                     count_possible=int(current and cardinality==len(a)),hits=len(goal&a),
                                     emitted=len(a),actual=cardinality)
    check(cap["rows"]==info["rows"] and cap["preserve"]+cap["differing_count"]==cap["true_count"]
          and cap["true_count"]+cap["same_count"]==cap["no_multi_requirement"]
          and cap["no_multi_requirement"]+cap["omitted_sensitive"]==cap["rows"],"bounds")
    for k in POLICIES:
        source=arms[k]["original"]
        check(all(source[t]==past["summary"][k][t] for t in ("n","correct","multi","extra","missed")),"baseline")
        for v in arms[k].values():
            check(v["correct"]-source["correct"]==v["fixed"]-v["lost"] and v["correct"]<=v["count_possible"] and
                  v["emitted"]==source["emitted"],"counts")
            v["micro_f1"]=round(2*v["hits"]/max(v["emitted"]+v["actual"],1),8)
    if p=="b":
        selected={k:max(VALUES,key=lambda name:arms[k][name]["correct"]) for k in POLICIES}
    else:
        earlier=json.loads((HERE/f"label_{d}_b.json").read_bytes())
        check(p=="c" and earlier["code"]==digest(Path(__file__)) and earlier["plan"]==ticket["plan"] and
              earlier["fit"]==ticket["calibration"],"frozen validation")
        selected=earlier["selected"]
    return dict(code=digest(Path(__file__)),plan=ticket["plan"],fit=ticket["calibration"],original=digest(locked),
                orders=digest(record),phase=p,domain=d,posthoc=True,ordinary=arms,selected=selected,
                oracle_only=dict(limits=cap,by_order=ranks))


if __name__=="__main__":
    print(json.dumps(score(Path(sys.argv[1]),*sys.argv[2:4],*map(Path,sys.argv[4:])),indent=2,sort_keys=True))
