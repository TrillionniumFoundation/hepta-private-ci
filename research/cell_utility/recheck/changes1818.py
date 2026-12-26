"""Reconcile paired public prices, private choices and local learner rosters on the 18:18 delta."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import sys
from .changes1115 import changes,need,git

HERE=Path(__file__).resolve().parent
ARMS=("direct","bp","cg")


def speed(bounds,cost,runs,paired):
    need(len(bounds)==16 and len({(b["feature"],b["reg"]) for b in bounds})==16)
    passed=dict.fromkeys(ARMS,0)
    wins=[0]*4
    for b in bounds:
        label,reg=b["feature"],b["reg"]
        rows=runs[label]
        need(sorted(tuple(row["order"]) for row in rows)==sorted(permutations(ARMS)))
        info,=[r["arms"] for r in cost[label] if r["reg"]==reg]
        for name,m in b["arms"].items():
            ok=F(m["worst"])<=F(1,10000)
            need(F(m["best"])<=F(m["worst"]) and info[name]["passed"]==ok)
            if not ok:
                need(F(m["best"])>F(1,10000))
            passed[name]+=ok
            times=[]
            for row in rows:
                x,=[t["ns"][name] for t in row["data"] if t["reg"]==reg]
                times.append([x[i]+j*row["common"][i] for i in (0,1) for j in (0,1)])
            need(list(map(median,zip(*times)))==m["time_medians"])
        for i in range(4):
            wins[i]+=b["arms"]["direct"]["time_medians"][i]<b["arms"]["cg"]["time_medians"][i]
    rows=paired["0"]+paired["1"]
    need(len(rows)==16 and all(not any(row["actions"]) for row in rows))
    return dict(passed=passed,direct_beats_cg=wins,
                changed_weights=sum(row["different"] for row in rows),
                changed_heads=sum(row["different"]>0 for row in rows),
                cpu_ns={k:sum(row["models"][k]["cpu_ns"] for row in rows)
                        for k in ("original","pivot")})


def meter(a,batches):
    need([x["g"] for x in batches]==list(range(10)))
    official=batches[1:]
    path=a["path"]
    need(len(path)==10)
    for i,x in enumerate(official,1):
        actual=x["applied"]["inherited"]
        need(x["source"]==path[i] and actual==x["learners"][path[i]])
        need(x["applied"]["follow"]==actual and sum(actual["week"])==actual["cost"])
        prior=x["learners"][path[i-1]]
        need(actual["cost"]-prior["cost"]==a["transitions"][i-1]["next_use_delta"])
    for k,w in a["controls"].items():
        def choose(x):
            if k in ("last","follow"):
                return x["applied"][k]
            g,j=k.split("_")
            return x[g][int(j)]
        need(w=={field:sum(choose(x)[field] for x in official) for field in w})
    now=a["controls"]["follow"]
    need(now=={k:a[k] for k in now})
    nearest=min(a["controls"],key=lambda k:a["controls"][k]["cost"])
    regret=now["cost"]-a["controls"][nearest]["cost"]
    need(regret==a["excess"])
    return dict(path=path,best=nearest,excess=regret,
                effect=sum(x["next_use_delta"] for x in a["transitions"]),
                control_gaps={k:now["cost"]-w["cost"] for k,w in a["controls"].items()})


def compare(raw,public,fitted,summary):
    unit={k:{} for k in ("logged","self")}
    for full,row in raw["results"].items():
        method,key=full.rsplit("/",1)
        loss=[row["fp"],row["fn"],row["wrong"],row["groups"]-row["perfect"]]
        need(row["fp"]+row["fn"]+row["wrong"]+row["correct"]==row["n"]==42297)
        need(row["groups"]==4201 and loss==public["losses"][key][method])
        unit[key][method]=sum(loss)+row["wrong"]
    for k,d in unit.items():
        need(len(d)==18)
        d["never"]=13239+4201
    best={k:min(d,key=d.get) for k,d in unit.items()}
    gap=unit["self"][best["logged"]]-unit["self"][best["self"]]
    need(summary["clean"]+summary["dirty"]==4201)
    verified={}
    for k,d in summary["methods"].items():
        e=fitted["methods"][k]
        h=d["clean_histogram"]
        need(sum(h)==summary["clean"] and h[0]==e["perfect"])
        need(sum(i*x for i,x in enumerate(h))==d["clean_wrong"])
        need(d["clean_wrong"]+d["dirty_wrong"]==e["wrong"])
        need(e["fp"]==3478 and e["fn"]==1701 and e["groups"]==4201)
        verified[k]=[e["wrong"],4201-e["perfect"]]
    frontier={k:v for k,v in verified.items()
              if not any(u!=v and u[0]<=v[0] and u[1]<=v[1] for u in verified.values())}
    need(set(frontier)=={"newton","bp"})
    w,d=frontier["newton"]
    x,y=frontier["bp"]
    return dict(best=best,regret=gap,choice=verified,frontier=frontier,
                price_of_failure=str(F(x-w,d-y)))


def ledger(metrics):
    out={}
    for k,record in metrics.items():
        value=F(record["average_gain"])
        need(sum(map(F,record["aligned"]))==6*value)
        for rule,rows in record["contributions"].items():
            need(len(rows)==4)
            need(sum(map(F,rows))==(F(record["withdrawal_sum"]) if rule=="withdraw" else value))
        out[k]=dict(gain=str(value),withdrawal_minus_gain=str(F(record["withdrawal_sum"])-value))
    return out


def source(h,item):
    group=item["commit"]
    sizes=[]
    for name,row in item["files"].items():
        data=git(h,"show",group+":"+name)
        need(git(h,"rev-parse",group+":"+name).strip().decode()==row["git"])
        need(sha256(data).hexdigest()==row["sha256"])
        sizes.append(len(data))
    return dict(commit=group,files=len(sizes),bytes=sum(sizes))


def missing(h,tag):
    base="research/ndu_completion_20261219/pen_dynamic_portfolio_20261222/"
    out=[]
    for f in ("native14_source_v1/source/ANCHOR48_OVERLAY.json",
              "saved_training_v1/training_v1/actual/diagnostic_v1/independent_analysis/DIAGNOSTIC_RESULT.json"):
        raw=git(h,"show",tag+":"+base+f)
        try:
            json.loads(raw)
        except json.JSONDecodeError as err:
            need(err.pos==len(raw))
            out.append(dict(name=base+f,line=err.lineno,bytes=len(raw),sha256=sha256(raw).hexdigest()))
        else:
            raise ValueError("new content")
    return out


def derive(docs):
    def take(tag,end):
        item,=[v for (k,name),v in docs.items() if k==tag and name.endswith("/"+end+".json")]
        return item
    def choice(f):
        return take("c6ffc3ce",f)
    for stem in ("method_eval","choice_eval"):
        first,second=(choice(stem+n) for n in ("1","2"))
        need({k:v for k,v in first.items() if k!="ns"}=={k:v for k,v in second.items() if k!="ns"})
    return dict(cost=speed(*(take("2f1cccd4",k) for k in
                           ("anchor_bounds","anchor_cost","anchor_cost_ns","slot_compare"))),
                learning=meter(take("24582936","meter_paths"),
                               [take("24582936","meter_c"+str(i)) for i in range(10)]),
                choices=compare(choice("method_eval1"),take("b3c33ce2","method_value"),
                                choice("choice_eval1"),choice("choice_compare")),
                shares=ledger(take("b3c33ce2","path_value")["metrics"]))


def run(h,c):
    refs=json.loads((HERE/"changes1818_refs.json").read_bytes())
    left,docs=changes(h,refs["hepta"],"f07e1298")
    right,more=changes(c,refs["chain"],"af35758d")
    docs.update(more)
    rust,=[v for (k,p),v in docs.items() if k=="3ed79578" and p.endswith("/rust_v1.json")]
    return dict(hepta=left,chain=right,**derive(docs),coordinator=source(h,rust),
                invalid=missing(h,refs["hepta"]["f07563e1"][1]))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
