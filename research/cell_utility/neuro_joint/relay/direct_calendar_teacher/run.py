from fractions import Fraction as F
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json,sys
import numpy as np
from prefix import DOMAINS,encoded,root
from ..direct_repeated.run import HERE as BASIS,lock as prior_lock
from ..direct_repeated.study import data,check,prior,serialize,freeze,decisions,ranking,single,bit,TEACHERS
from ..direct_repeated.scoring import per_task,summarize,bootstrap
from .observed import before,plan,chronology


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","observed.py","test_calendar.py",
         "../direct_repeated/source.json","../direct_repeated/results.json",
         "../direct_repeated/training.json","../direct_repeated/decisions.json",
         "../direct_repeated/run.py","../direct_repeated/study.py","../direct_repeated/scoring.py",
         "../../../inputs.json","../../../prefix.py")
NAMES = ("fixed","nominal","early")
INTERVALS = dict(primary="fixed",greedy="trial",ignore="early",placebo="nominal",
                 mixture="early_prior",unkeyed="early_leader")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def selection(train,tasks,trained,record):
    rate = tuple(map(F,trained["rate"]))
    check(trained==serialize(prior(train)),"fit")
    clock = dict(train=chronology(train),held=chronology(tasks))
    history = before(train)
    plans,coverage = {},{}
    for key,panel in tasks.items():
        plans[key],coverage[key] = plan(panel,rate,history)
    # Waiting for all feedback is a frozen comparison, isolated from deadline choices.
    all_runs = decisions(tasks,rate)
    check(serialize(freeze(tasks,all_runs,rate))==record,"trial-order replication")
    routes = {}
    for key,settings in plans.items():
        rows = routes[key] = {k:all_runs[key][k] for k in ("leader",*TEACHERS)}
        rows["trial"] = all_runs[key]["primary"]
        for name in NAMES:
            choice = settings[name]
            rows[name] = single(choice["selected"])
            rows[name+"_prior"] = single(choice["ignore"])
            rows[name+"_leader"] = single((choice["leader"],)*4)
    chosen = freeze(tasks,routes,rate)
    chosen.update(clock=clock,plans=root(serialize([plans[k] for k in sorted(plans)])),
                  counts=root(serialize([coverage[k] for k in sorted(coverage)])))
    return routes,plans,coverage,serialize(chosen)


def diagnostics(tasks,plans,coverage,total):
    out = dict(tasks=len(tasks))
    for key in ("starts_out_of_order","inverted"):
        out[key] = sum(x[key] for x in coverage.values())
    for stage in ("early","initial","fourth"):
        panel = list(zip(*(x[stage] for x in coverage.values()),strict=True))
        out[stage] = {teacher:dict(min=min(v),max=max(v),count=sum(v),
                                   none=v.count(0),complete=v.count(total))
                      for teacher,v in zip(TEACHERS,panel,strict=True)}
    for name in NAMES:
        counts = Counter()
        for key,panel in tasks.items():
            row = plans[key][name]
            selected = row["selected"][-1]
            reward = [bit(seq[3]) for seq in panel]
            n = sum(row["known"])
            counts["known_"+str(n)] += 1
            counts["visible"] += n
            counts["issued"] += 3
            counts["pending"] += row["busy"]
            counts["future"] += row["future"]
            counts["same_teacher"] += row["same_teacher"]
            counts["all_sequential"] += row["sequential"]
            counts["complete_at_selected"] += row["incomplete_by_selected"]==0
            counts["min_late"] += min(reward[i] for i in row["late"])
            counts["max_late"] += max(reward[i] for i in row["late"])
            counts["late_fixed"] += len(row["late"])==1
            counts["guaranteed_change"] += selected not in row["late"]
            counts["possible_change"] += any(i!=selected for i in row["late"])
            counts["dropped_changed"] += sum(i!=selected for i in row["drop"])
            counts["dropped_gain"] += sum(reward[i]-reward[selected] for i in row["drop"])
            counts["dropped_positive"] += sum(reward[i]>reward[selected] for i in row["drop"])
            counts["dropped_negative"] += sum(reward[i]<reward[selected] for i in row["drop"])
        out[name] = dict(counts)
    return out


def collect(groups,rng):
    flat = [row for rows in groups for row in rows]
    out = summarize(flat)
    # Same numerics as the prior task bootstrap, with explicit arm relabeling.
    packed = []
    for rows in groups:
        packed.append([dict(leader=row["leader"],**{target:row[actual] for target,actual in INTERVALS.items()})
                       for row in rows])
    intervals = bootstrap(packed,rng)
    out["intervals"] = {actual+"_"+scope:intervals[proxy+"_"+scope]
                        for proxy,actual in INTERVALS.items() for scope in ("all","fourth")}
    return out


def run(stage,archive,order):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"lock")
    check(stage in ("select","score") and order in ("0","1"),"stage")
    trained,record,reference = [json.loads((BASIS/k).read_bytes())
                                for k in ("training.json","decisions.json","results.json")]
    check(trained["source"]==prior_lock() and record["prior"]==root(trained) and
          reference["prior"]==root(record),"previous archive")
    domains = DOMAINS[::-1] if order=="1" else DOMAINS
    decisions = dict(source=source,prior=root(reference),roster={})
    work = {}
    for name in domains:
        train,tasks = (data(archive,name,mode) for mode in (True,False))
        routes,plans,coverage,summary = selection(train,tasks,trained["teachers"][name],record["roster"][name])
        decisions["roster"][name] = summary
        work[name] = (tasks,routes,plans,coverage)
    if stage=="select":
        return decisions
    check(decisions==json.loads((HERE/"decisions.json").read_bytes()),"selected routes")
    out = dict(source=source,prior=root(decisions),cases={},excluding_inversions={},time={})
    all_rows,valid = {},{}
    for name,(tasks,routes,plans,coverage) in work.items():
        leader = trained["teachers"][name]["order"][0]
        rows = all_rows[name] = per_task(tasks,routes,leader)
        valid[name] = [v for v,k in zip(rows,sorted(tasks),strict=True) if not coverage[k]["starts_out_of_order"]]
        out["time"][name] = diagnostics(tasks,plans,coverage,trained["teachers"][name]["rows"])
    rng = np.random.default_rng(91307)
    for table,all_values in (("cases",all_rows),("excluding_inversions",valid)):
        for d in (*DOMAINS,"pooled"):
            groups = [all_values[k] for k in DOMAINS] if d=="pooled" else [all_values[d]]
            result = out[table][d] = collect(groups,rng)
            if table=="cases":
                check(serialize(result["policy"]["trial"])==reference["cases"][d]["policy"]["primary"],
                      "unchanged prior scores")
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
