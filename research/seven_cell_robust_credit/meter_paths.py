"""Compare the published path with fixed learners and all adjacent-bit paths."""
from collections import Counter
import json
from pathlib import Path

from meter_review import HERE,check

FIELDS = ("cost","hits","reads")


def read():
    return [json.loads((HERE/f"meter_c{g}.json").read_bytes()) for g in range(10)]


def arms(test):
    def add(values):
        return {key:sum(item[key] for item in values) for key in FIELDS}
    controls = {}
    for field,n in (("fixed",12),("learners",8)):
        for i in range(n):
            controls[f"{field}_{i}"] = add([r[field][i] for r in test])
    for name in ("follow","last"):
        controls[name] = add([r["applied"][name] for r in test])
    return controls


def compare(all_records):
    test = all_records[1:]
    controls = arms(test)
    bound = min(v["cost"] for v in controls.values())
    leaders = [k for k,v in controls.items() if v["cost"]==bound]
    hits = max(controls[k]["hits"] for k in leaders)
    reads = min(controls[k]["reads"] for k in leaders)
    path = [r["source"] for r in all_records]
    check(path[0]==0,"initial state")
    points = []
    for g,row in enumerate(test,1):
        prev = path[g-1]
        now = path[g]
        rule = row["learners"][now]
        initial = row["learners"][0]
        prior = row["learners"][prev]
        check(row["prior_owner"]==prev and rule==row["applied"]["inherited"],"assignment")
        check(row["delta"]==rule["cost"]-prior["cost"],"increment")
        check(bool(row["changed"])==(rule["actions"]!=prior["actions"]),"behavior")
        points.append(dict(g=g,parent=prev,owner=now,changed=row["changed"],cost=rule["cost"],
                           next_use_delta=row["delta"],initial_delta=rule["cost"]-initial["cost"]))

    def assess(cost,hit,read,wins,switch,total):
        return dict(cheaper=cost<bound,hits=hit>=hits,reads=read<=reads,
                    wins=wins>=6,switch=switch>=2,benefit=total<0)

    money,accuracy,paid = (sum(r["applied"]["inherited"][key] for r in test) for key in FIELDS)
    changes = sum(x["changed"]>0 for x in points)
    wins = sum(x["initial_delta"]<0 for x in points)
    delta = sum(x["next_use_delta"] for x in points)
    main = assess(money,accuracy,paid,wins,changes,delta)
    counters = Counter()
    best = {}
    def note(name,cost,route):
        counters[name] += 1
        if name not in best or cost<best[name]["cost"]:
            best[name] = dict(cost=cost,path=route)
    def walk(k,old,path,cost,hit,read,wins,switch,total):
        if k<len(test):
            rules = test[k]["learners"]
            for choice in range(8):
                if (old^choice).bit_count()>1:
                    continue
                new = rules[choice]
                walk(k+1,choice,path+[choice],cost+new["cost"],hit+new["hits"],
                     read+new["reads"],wins+int(new["cost"]<rules[0]["cost"]),
                     switch+int(new["actions"]!=rules[old]["actions"]),
                     total+new["cost"]-rules[old]["cost"])
            return
        note("all",cost,path)
        tests = assess(cost,hit,read,wins,switch,total)
        for key,ok in tests.items():
            if ok:
                note(key,cost,path)
        if tests["cheaper"] and tests["hits"] and tests["reads"]:
            note("joint_resource",cost,path)
        if all(tests.values()):
            note("all_pass",cost,path)
    walk(0,0,[0],0,0,0,0,0,0)
    check(counters["all"]==4**9,"all paths")
    for k in list(main)+["joint_resource","all_pass"]:
        counters[k] += 0
    def spending(record):
        b = json.loads((HERE/f"meter_b{record['g']}.json").read_bytes())
        return b["budget"]["reads"],record["budget"]["reads"]
    b,c = zip(*(spending(r) for r in all_records),strict=True)
    return dict(path=path,transitions=points,cost=money,hits=accuracy,reads=paid,
                wins=wins,real_switches=changes,switch_effect=delta,
                best_controls=leaders,excess=money-bound,tests=main,passed=all(main.values()),
                controls=controls,oracle_counts=dict(counters),witness=best,
                total_paid=dict(B=sum(b),C=sum(c)),all_queries=37*224*10)


if __name__=="__main__":
    print(json.dumps(compare(read()),sort_keys=True,indent=2))
