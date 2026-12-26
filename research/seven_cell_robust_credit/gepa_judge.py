"""B sees only the frozen A proposal and parent for each trial. C reopens the committed table."""
import json
from pathlib import Path
import sys

from gepa_native import Machine,PLAN
from gepa_search import METHODS,SEEDS,call,utility
from sense_prepare import HERE,check,digest,dump,pin

BASELINES = ("initial","nearest","empty")
TRAIN = "gepa_A.json"


def read(name):
    return json.loads((HERE/name).read_bytes())


def book(phase,path):
    receipt = read(f"gepa_input_{phase}.json")
    task = json.loads(path.read_bytes())
    original = read("gepa_input_A.json")
    models = read(TRAIN)
    check(digest(path)==receipt["packet"] and task["phase"]==phase==receipt["phase"],"packet")
    check(models["plan"]==PLAN and models["input"]==digest(HERE/"gepa_input_A.json"),"training")
    check(receipt["source"]==original["source"]==digest(HERE/"gepa_cases.py"),"encoder")
    check(task["meta"]==receipt["meta"] and set(task["groups"])==set(models["results"]),"domains")
    for name,rows in task["groups"].items():
        meta = original["meta"][name]
        check(task["meta"][name]["vocabulary"]==meta["vocabulary"],"A labels")
        check(all(len(x[0])==meta["labels"] for x in rows),"input width")
    return task["groups"],models["results"]


def trace(rows,key):
    values = []
    for votes,target,nearest in rows:
        if key=="nearest":
            out = nearest
        elif key=="empty":
            out = 0
        else:
            rule = bytes.fromhex(key) if key!="initial" else bytes([8])*len(votes)
            out = call(votes,rule)
            check(out==sum(2**i for i,v in enumerate(votes) if rule[i]<=v),"integer output")
        score = utility(out,target)
        difference = (out^target).bit_count()
        size = out.bit_count()+target.bit_count()
        check(score==(10000 if not size else 10000*(size-difference)//size),"score")
        values.append([score,int(out==target),out.bit_count(),(out&~target).bit_count(),
                       (target&~out).bit_count()])
    return values


def summary(values):
    scores,exact,calls,extra,miss = (sum(v) for v in zip(*values,strict=True))
    return dict(sum=scores,exact=exact,tools=calls,extra=extra,miss=miss,n=len(values))


def foundation(phase):
    names = ["gepa_input_A.json",TRAIN,"gepa_input_B.json","GEPA_PLAN.md","gepa_judge.py",
             "gepa_search.py","gepa_native.py","gepa_kernel.json","gepa_cases.py"]
    if phase=="C":
        names += ["gepa_B.json","gepa_input_C.json"]
    return {k:digest(HERE/k) for k in names}


def valid(m,x,y):
    selected = m.accept(x["sum"],y["sum"],x["n"],y["exact"],x["exact"])
    return bool(selected)


def evaluate_b(path,m):
    tasks,models = book("B",path)
    results = {}
    for name,rows in tasks.items():
        initial = bytes([8]*len(rows[0][0])).hex()
        parent = summary(trace(rows,initial))
        detail = {}
        for method in METHODS:
            records = []
            for s in SEEDS:
                key = models[name][method][s]["rule"]
                child = summary(trace(rows,key))
                used = valid(m,parent,child)
                records.append(dict(candidate=key,b=child,adopt=used,installed=key if used else initial))
            detail[method] = records
        results[name] = dict(initial=initial,parent=parent,methods=detail)
    return dict(phase="B",code=foundation("B"),groups=results)


def pair(u,v):
    check(len(u)==len(v)==len(SEEDS),"seeds")
    gaps = [sum(a[0]-b[0] for a,b in zip(x,y,strict=True))
            for x,y in zip(zip(*u,strict=True),zip(*v,strict=True),strict=True)]
    win,lose = sum(g>0 for g in gaps),sum(g<0 for g in gaps)
    exact = sum(t[1] for row in u for t in row)-sum(t[1] for row in v for t in row)
    count = len(gaps)*len(SEEDS)
    return dict(delta=sum(gaps),denominator=count*10000,hits=exact,wins=win,losses=lose,
                ties=len(gaps)-win-lose,per_task=gaps,
                passed=sum(gaps)>100*count and exact>=0 and win>lose)


def total(trials):
    return summary([row for trial in trials for row in trial])


def evaluate_c(path,m):
    tasks,models = book("C",path)
    previous = read("gepa_B.json")
    check(previous["phase"]=="B" and previous["code"]==foundation("B"),"reload")
    groups = {}
    for name,rows in tasks.items():
        old = previous["groups"][name]
        current = {k:[trace(rows,k) for _ in SEEDS] for k in BASELINES}
        parent = summary(current["initial"][0])
        detail = {}
        for method in METHODS:
            actual,offered,ledger = [],[],[]
            for s in SEEDS:
                record = old["methods"][method][s]
                check(record["candidate"]==models[name][method][s]["rule"],"candidate")
                admit = valid(m,old["parent"],record["b"])
                expected = record["candidate"] if admit else old["initial"]
                check(record["installed"]==expected and record["adopt"]==admit,"cold decision")
                actual.append(trace(rows,record["installed"]))
                offered.append(trace(rows,record["candidate"]))
                check(actual[-1]==(offered[-1] if admit else current["initial"][s]),"use")
                alt = summary(offered[-1])
                ledger.append([admit,alt["sum"]-parent["sum"],alt["exact"]-parent["exact"]])
            detail[method] = dict(adopted=sum(a for a,_,_ in ledger),
                    wrong_adopt=sum(a and x<0 for a,x,_ in ledger),
                    missed=sum(not a and x>0 for a,x,_ in ledger),
                    retained_tie=sum(not a and x==0 for a,x,_ in ledger),
                    protected=sum(not a and x<0 for a,x,_ in ledger),
                    adopted_win=sum(a and x>0 for a,x,_ in ledger),
                    adopted_tie=sum(a and x==0 for a,x,_ in ledger),
                    reloaded=len(ledger),offered=total(offered),diagnostic=ledger)
            current[method] = actual
        comparisons = {k:pair(current["hia"],v) for k,v in current.items() if k!="hia"}
        groups[name] = dict(used={k:total(v) for k,v in current.items()},decisions=detail,
                            pairs=comparisons,passed=all(v["passed"] for v in comparisons.values()),
                            transcript=pin(dump(current)),distinct_tasks=len(rows))
    return dict(phase="C",code=foundation("C"),groups=groups,
                passed=all(d["passed"] for d in groups.values()))


if __name__=="__main__":
    phase = sys.argv[1]
    check(phase in ("B","C"),"held-out phase")
    m = Machine(Path(sys.argv[3]))
    try:
        results = (evaluate_b if phase=="B" else evaluate_c)(Path(sys.argv[2]),m)
        print(json.dumps(results,sort_keys=True,indent=2))
    finally:
        m.close()
