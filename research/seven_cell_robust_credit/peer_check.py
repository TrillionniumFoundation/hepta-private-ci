"""Audit published aggregates, without replaying private user actions or training any peer model."""
from fractions import Fraction as Q
from pathlib import Path
import json
import sys

from peer_mixture import check,fetch,sha


def allocation(data):
    sizes = data["sizes"]
    check(len(sizes)==144)
    base,full = (sum(item[i] for item in sizes) for i in (2,3))
    report = {}
    for view,table in data["views"].items():
        states = varying = positive = 0
        total,complete = base,full
        for copies,actions in table["effects"]:
            states += copies
            varying += copies*(len(actions)>1)
            def aggregate(col):
                return [sum(t[col] for t in action) for action in actions]
            hit,other = aggregate(1),aggregate(2)
            x,y = max(hit),max(other)
            check(any(h==x and f==y and all(dx>=0 and dy>=0 for _,dx,dy in a)
                      for a,h,f in zip(actions,hit,other,strict=True)))
            positive += copies*int(x>0 or y>0)
            total += copies*x
            complete += copies*y
        stats = table["stats"]
        check([states,varying,total,complete]==[stats[f] for f in ("states","active","instance","instance_full")])
        report[view] = dict(states=states,varying=varying,positive=positive,hit=total,full=complete)
    return dict(base=base,full=full,groups=len(sizes),views=report)


def teachers(data,quorum):
    rows = data["panels"]
    check(len(rows)==4)
    counts = {}
    for key in data["passes"]:
        hit = full = calls = passes = 0
        combined = [Q(0)]*36
        for context,row in sorted(rows.items()):
            rule = row["results"]["rule"]
            x = row["results"][key]
            delta = list(map(Q,x["delta"]))
            check(len(delta)==36 and sum(delta)==Q(x["hit"])-Q(rule["hit"]))
            check(sum(v<0 for v in delta)==x["losers"] and sum(v>0 for v in delta)==x["winners"])
            combined = [a+b for a,b in zip(combined,delta,strict=True)]
            condition = (Q(x["hit"])>Q(rule["hit"]) and Q(x["full"])>=Q(rule["full"])
                         and min(delta)>=0 and x["work"]<=row["cap"])
            check(condition==x["passed"])
            hit += Q(x["hit"])
            full += Q(x["full"])
            calls += x["work"]
            passes += int(condition)
        check(data["passes"][key]==passes)
        counts[key] = dict(hit=hit,full=full,calls=calls,passes=passes,losses=sum(v<0 for v in combined),
                           worst=min(combined))
    ceiling = {}
    for k,x in rows.items():
        base = Q(x["results"]["rule"]["hit"])
        ceiling[k] = max(Q(y["hit"])-base for y in x["results"].values())
    for k,v in [("rule","rule"),("combined","k0"),("k3","k3"),("k12","k12")]:
        observed = rows["o4"]["results"][k]
        reference = quorum["results"][v]
        check(observed["delta"]==reference["by_owner"])
        check(all(observed[m]==reference[m] for m in ("hit","full","work","passed")))
    return dict(methods=counts,maximum_gain_by_source=ceiling)


def rotate(data):
    rows = data["results"]
    base = rows["rule"]["hit"]["total"]
    times = data["draws"]
    for x in rows.values():
        for quantity in ("hit","full","work","called"):
            record = x[quantity]
            check(sum(record["draws"])==record["total"]==Q(record["average"])*times)
            check(len(record["draws"])==times and min(record["draws"])==record["minimum"] and
                  max(record["draws"])==record["maximum"])
        check(sum(x["account_delta"])==x["hit"]["total"]-base)
    row = rows["combined"]
    harmed = [k for k,v in enumerate(row["account_delta"]) if v<0]
    check(len(harmed)==1)
    h = harmed[0]
    no_loss = [label for label,plan in rows.items() if plan["account_delta"][h]>=0]
    check(no_loss==["rule"])
    return dict(draws=times,mean_gain=Q(row["hit"]["total"]-base,times),
                harmed_mean=Q(row["account_delta"][h],times),reported_passes=row["pass_draws"],
                nonnegative=no_loss)


def precision(data):
    rows = sum(data["boundary"].values(),[])
    mistakes = {k:sum(row[k]!=row["expected"] for row in rows) for k in ["c32","c64","python"]}
    runs = list(data["held"].values())
    return dict(errors=mistakes,boundary=len(rows),rows=sum(row["rows"] for row in runs),
                matches=sum(row["correct"] for row in runs),changed=sum(row["different"] for row in runs))


def prefill(data):
    cases = data["generic_runs"]
    check(all(r["all_generated_ids_equal"] and len(r["runs"])==5 for r in cases))
    for case in cases:
        check(all(r["generated_ids"]==case["runs"][0]["generated_ids"] for r in case["runs"]))
    runs = [r for c in cases for r in c["runs"]]
    check(all(r["logits_vs_old"]["bitwise_equal"] for r in runs))
    check(data["Hepta_Actor_calls"]==data["training_runs"]==data["native_runtime_calls"]==0)
    return dict(generic_cases=len(cases),logit_records=len(runs),task_checks=sum(r["task_check"] is not None
                for r in runs),actor=0,training=0,native=0)


def run(repo):
    get = lambda k:fetch(repo,k+".json")
    return dict(allocation=allocation(get("observation_effects")),
                teachers=teachers(get("teachers_results"),get("quorum_results")),
                rotations=rotate(get("rotate_results")),precision=precision(get("face_precision")),
                prefill=prefill(get("RESULT.public")),source=sha(__file__))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),default=str,sort_keys=True,indent=2))
