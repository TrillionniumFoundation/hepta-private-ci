"""Evaluate immutable A choices on B, then reopen the installed decisions on C."""
from pathlib import Path
import json
import sys
from gepa_judge import BASELINES,Machine,pair,read,summary,total,trace,valid
from gepa_search import SEEDS,utility
from repair_search import ALTS,HERE,PLAN,check,digest,dump,pin,read_tasks,sources

MODEL = "e5810d61c6fdbe8561c4cc6e890d72a54cde21f14f27c0809fd820e271e6e58a"
PRIMARY = "preserve"


def source(phase):
    keys = ["gepa_input_B.json","repair_input_B.json","repair_A.json","repair_review.json",
            "gepa_judge.py","repair_judge.py"]
    if phase=="C":
        keys.extend(["gepa_input_C.json","repair_input_C.json","repair_B.json"])
    return {k:digest(HERE/k) for k in keys}


def candidate(m,parent,proposal,initial,rule):
    adopt = valid(m,parent,proposal)
    check(adopt==(proposal["sum"]>=parent["sum"]+100*parent["n"] and
                  proposal["exact"]>=parent["exact"]),"strict external gate")
    return dict(rule=rule,b=proposal,adopt=adopt,installed=rule if adopt else initial)


def assess_b(m,rows,methods):
    initial = bytes([8]*len(rows[0][0])).hex()
    parent = summary(trace(rows,initial))
    units = {}
    for key in ALTS:
        records = []
        for entry in methods[key]:
            rule = entry["rule"]
            proposal = summary(trace(rows,rule))
            records.append(candidate(m,parent,proposal,initial,rule))
        check(len(records)==len(SEEDS),"B trial count")
        units[key] = records
    return dict(initial=initial,parent=parent,methods=units)


def baseline(rows,name):
    if name in BASELINES:
        return trace(rows,name)
    values = []
    for votes,target,_ in rows:
        count = sum(x>=0 for x in votes)
        check(1<=count<=4 and all(v>=0 for v in votes[:count]),"positions")
        size = {"top":1,"all":count,"count1":int(count>1),"count2":2*int(count>1)}[name]
        pred = (1<<size)-1
        values.append([utility(pred,target),int(pred==target),size,(pred&~target).bit_count(),
                       (target&~pred).bit_count()])
    return values


def detail(records,keep):
    check(keep,"empty group")
    selected = {k:[[trial[i] for i in keep] for trial in attempts] for k,attempts in records.items()}
    pairs = {}
    for k,x in selected.items():
        if k==PRIMARY:
            continue
        report = pair(selected[PRIMARY],x)
        report["per_task"] = pin(dump(report["per_task"]))
        pairs[k] = report
    controls = [k for k in pairs if k not in ("count1","count2")]
    return dict(n=len(keep),totals={k:total(v) for k,v in selected.items()},pairs=pairs,
                passed=all(pairs[k]["passed"] for k in controls),digest=pin(dump(selected)))


def assess_c(m,rows,labels,methods,old):
    fixed = list(BASELINES)
    if labels is not None:
        fixed += ["top","all","count1","count2"]
    initial = bytes([8]*len(rows[0][0])).hex()
    check(old["initial"]==initial,"width")
    current = {k:[baseline(rows,k) for _ in SEEDS] for k in fixed}
    parent = summary(current["initial"][0])
    decisions = {}
    for k in ALTS:
        ledger,actual,offered = [],[],[]
        for item,proposal in zip(old["methods"][k],methods[k],strict=True):
            rule = proposal["rule"]
            check(item==candidate(m,old["parent"],item["b"],initial,rule),"B reload")
            used = trace(rows,item["installed"])
            diagnostic = trace(rows,rule)
            check(used==(diagnostic if item["adopt"] else current["initial"][0]),"actual use")
            actual.append(used)
            offered.append(diagnostic)
            compare = summary(diagnostic)
            ledger.append((item["adopt"],compare["sum"]-parent["sum"],compare["exact"]-parent["exact"]))
        current[k] = actual
        decisions[k] = dict(adopted=sum(a for a,x,h in ledger),reloaded=len(ledger),
            wrong=sum(a and x<0 for a,x,h in ledger),missed=sum(not a and x>0 for a,x,h in ledger),
            tie=sum(a and x==0 for a,x,h in ledger),wins=sum(a and x>0 for a,x,h in ledger),
            offered=total(offered),ledger=ledger)
    full = detail(current,list(range(len(rows))))
    result = dict(full=full,decisions=decisions,passed=full["passed"])
    if labels is not None:
        tags = ("multiple","parallel_multiple","irrelevance")
        check(set(labels)==set(tags) and len(labels)==len(rows),"source labels")
        strata = {tag:detail(current,[i for i,g in enumerate(labels) if g==tag]) for tag in tags}
        multi = detail(current,[i for i,(v,_,_) in enumerate(rows) if v[1]>=0])
        ok = []
        for sub in strata.values():
            diff = sub["pairs"]["current_best"]
            ok.append(diff["delta"]>=0 and diff["hits"]>=0)
        result.update(passed=full["passed"] and all(ok),strata=strata,multi=multi)
    return result


def evaluate(phase,image,old,bench):
    check(phase in ("B","C") and digest(HERE/"repair_A.json")==MODEL,"model identity")
    model = read("repair_A.json")
    check(model["code"]==sources() and model["plan"]==PLAN and read("repair_review.json")["model"]==MODEL,"inputs")
    rows = read_tasks(old,bench,phase)
    for p in ("B",phase):
        book = read("repair_input_"+p+".json")
        original = read("repair_input_A.json")
        check(all(book[k]==original[k] for k in ("plan","note","ids","components","objects","code")),"split")
    m = Machine(image)
    try:
        out = {}
        if phase=="B":
            for name,tasks in rows.items():
                out[name] = assess_b(m,tasks,model["results"][name])
        else:
            prev = read("repair_B.json")
            check(prev["code"]==source("B") and prev["phase"]=="B","previous choices")
            labels = json.loads(bench.read_bytes())["classes"]
            for name,tasks in rows.items():
                out[name] = assess_c(m,tasks,labels if name=="bfcl" else None,
                                     model["results"][name],prev["groups"][name])
        return dict(phase=phase,groups=out,code=source(phase))
    finally:
        m.close()


if __name__=="__main__":
    print(json.dumps(evaluate(sys.argv[1],*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
