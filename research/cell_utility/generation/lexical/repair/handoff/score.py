"""No further teaching or updates on either abroad panel."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

import numpy as np

from prefix import task_root
from ....data import require
from .. import fit,simulator as sim
from ..context import adapt
from ..context.score import first_candidate,audit,tally
from .train import HERE,prepare


def extra_panel(repo,old):
    primary,metadata = adapt.panels(repo,old)
    previous,_ = sim.inventory(repo,old)
    base = {adapt.signature(item.initial) for item in previous["train"]}
    seen = {adapt.signature(t.initial) for t in primary["mms"]}
    extra,signatures = [],set()
    for t in json.loads(sim.blob(repo,"tasks.json")):
        if task_root("telecom",t["id"]) in old:
            continue
        goals = t["evaluation_criteria"]
        tests = goals["env_assertions"] or []
        if goals["reward_basis"]!=["ENV_ASSERTION"] or len(tests)!=1:
            continue
        test = tests[0]
        if test["func_name"]!=sim.GOAL:
            continue
        state = t["initial_state"]
        calls = state["initialization_actions"]
        if [v["func_name"] for v in calls if v["env_type"]=="assistant"]!=["enable_roaming"]:
            continue
        initial = tuple((a["func_name"],a["arguments"]) for a in calls)
        signature = adapt.signature(initial)
        if len(signature)>=4:
            continue
        require(not state["initialization_data"] and not state["message_history"]
                and all(name in adapt.INIT|{"enable_roaming"} for name,_ in initial),
                "extra initial types")
        require(test["arguments"]=={"expected_status":True} and test["assert_value"] is True
                and test["env_type"]=="user","same goal")
        require(signature not in signatures|seen,"duplicate base")
        signatures.add(signature)
        extra.append(adapt.Recipe(initial,False,((sim.GOAL,test["arguments"],test["assert_value"]),)))
    require(len(extra)==82 and len(seen)==160,"two panels")
    return dict(large=primary["mms"],small=extra),dict(large_training_overlap=metadata["training_overlap"],
            large_seen_overlap=metadata["larger_overlap"],small_training_overlap=len(base&signatures))


def evaluate(users,models):
    views = [u.copy().ask() for u in users]
    require(all(v.abroad and not v.speed for v in views),"target context")
    d = fit.dictionary(np.array([u.bits for u in views],bool))
    proposals = {k:(first_candidate(d,mask),) for k,mask in models.items()}
    controls,info,cost = audit(users,views,proposals,{})
    groups = {}
    for (_,name),(plan,) in proposals.items():
        groups.setdefault(name,[]).append(cost(plan))
    summary = {}
    for key,items in groups.items():
        row = tally(items,len(users))
        row.pop("first")
        row.update(runs=len(items),perfect=sum(item["passed"]==len(users) for item in items))
        summary[key] = row
    return dict(n=len(users),controls=controls,audit=info,models=summary)


def study(repo):
    report,times,models = prepare(repo)
    require(report==json.loads((HERE/"lock.json").read_text()),"teaching lock")
    start = wall()
    old,_ = fit.sources(repo)
    panels,overlap = extra_panel(repo,old)
    lib = adapt.extended(repo)
    times["target_input_ns"] = wall()-start
    result = {}
    for name,group in panels.items():
        start = wall()
        result[name] = evaluate([adapt.Scenario(lib,r) for r in group],models)
        times[name+"_ns"] = wall()-start
    prior = json.loads((HERE.parent/"context"/"results.json").read_text())["panels"]["mms"]
    require(prior["controls"]==result["large"]["controls"],"matching reference")
    comparison = {k:prior["methods"][k]["passed"]["low"] for k in ("AUU24","CC24")}
    require(all(value==160 for value in comparison.values()),"previous full service")
    accepted = all(x["passed"]["low"]==160 for k,x in result["large"]["models"].items()
                   if k in report["runs"])
    equal = all(row["teacher_requests"]+row["student_requests"]==report["normal"]["requests"]
                and row["drift"]["high"]==0 and row["passed"]["low"]==82
                for row in report["runs"].values())
    return dict(panels=result,overlap=overlap,prior_minimum=comparison,
                normal_matching=equal,no_extra_interventions=accepted and equal),times


if __name__=="__main__":
    result,times = study(Path(sys.argv[1]))
    print(json.dumps(times,indent=2,sort_keys=True),file=sys.stderr)
    fit.emit(result)
