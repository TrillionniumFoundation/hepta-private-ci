"""Apply unchanged B choices, attach the saved tables after reopening, and score the factorial."""
import json
from pathlib import Path
import sys

from gepa_judge import BASELINES,Machine,read,trace,summary,valid,pair,total
from project_cases import FROZEN,verify
from project_fit import MODES,SEEDS
from sense_prepare import HERE,check,digest,dump,pin


def inputs(phase):
    codes = ["project_A.json","project_input_A.json","project_input_B.json","project_cases.py",
             "project_judge.py","project_fit.py","gepa_judge.py","gepa_kernel.json","JOINT_PLAN.md"]
    if phase=="C":
        codes.extend(["project_B.json","project_input_C.json"])
    return {name:digest(HERE/name) for name in codes}


def read_stages(path,phase):
    rows,notes = verify(path,phase)
    fit = read("project_A.json")
    check(fit["plan"]==FROZEN,"design")
    for name,expected in fit["code"].items():
        check(digest(HERE/name)==expected,"frozen proposals")
    a = read("project_input_A.json")["meta"]
    for name,value in notes.items():
        check(value["vocabulary"]==a[name]["vocabulary"],"same dimensions")
    return rows,notes,fit["groups"]


def judge_b(path,machine):
    tasks,meta,proposals = read_stages(path,"B")
    out = {}
    for name,rows in tasks.items():
        if not meta[name]["assessable"] or proposals[name] is None:
            out[name] = None
            continue
        initial = bytes([8])*meta[name]["width"]
        parent = summary(trace(rows,initial.hex()))
        methods = {}
        for mode in MODES:
            entries = []
            for seed in SEEDS:
                rule = proposals[name][mode][seed]["rule"]
                observed = summary(trace(rows,rule))
                yes = valid(machine,parent,observed)
                entries.append(dict(adopt=yes,score=observed,installed=rule if yes else initial.hex()))
            methods[mode] = entries
        out[name] = dict(parent=parent,initial=initial.hex(),decisions=methods)
    return dict(phase="B",code=inputs("B"),groups=out)


def judge_c(path,machine):
    tasks,meta,fit = read_stages(path,"C")
    prev = read("project_B.json")
    check(prev["phase"]=="B" and prev["code"]==inputs("B"),"prior stage")
    out = {}
    for name,rows in tasks.items():
        old = prev["groups"][name]
        if not meta[name]["assessable"] or old is None:
            out[name] = None
            continue
        data = {k:[trace(rows,k) for _ in SEEDS] for k in BASELINES}
        admission = {}
        for method in MODES:
            taken,possible = [],[]
            yes = []
            for j,entry in enumerate(old["decisions"][method]):
                candidate = fit[name][method][j]["rule"]
                good = valid(machine,old["parent"],entry["score"])
                check(entry["adopt"]==good,"B adoption")
                check(entry["installed"]==(candidate if good else old["initial"]),"selection")
                used = trace(rows,entry["installed"])
                offered = trace(rows,candidate)
                check(used==(offered if good else data["initial"][j]),"usage")
                taken.append(used)
                possible.append(offered)
                yes.append(good)
            data[method] = taken
            parent = summary(data["initial"][0])["sum"]
            deltas = [summary(v)["sum"]-parent for v in possible]
            admission[method] = dict(adopted=sum(yes),retained=len(SEEDS)-sum(yes),
                lost=sum(a and x<0 for a,x in zip(yes,deltas,strict=True)),
                helped=sum(a and x>0 for a,x in zip(yes,deltas,strict=True)),
                missed=sum(not a and x>0 for a,x in zip(yes,deltas,strict=True)),
                avoided=sum(not a and x<0 for a,x in zip(yes,deltas,strict=True)),
                offered=total(possible))
        comparisons = {k:pair(data["JE"],v) for k,v in data.items() if k!="JE"}
        scores = {k:total(v) for k,v in data.items()}
        interaction = {k:scores["JE"][k]-scores["E"][k]-scores["J"][k]+scores["S"][k]
                       for k in ("sum","exact","extra","miss")}
        distinguishable = all(
            min(read(f"project_input_{p}.json")["meta"][name][k] for k in ("distinct_input","distinct_goal"))>1
            for p in ("A","B","C"))
        out[name] = dict(used=scores,admission=admission,results=comparisons,interaction=interaction,
                         informative=distinguishable,transcript=pin(dump(data)),
                         passed=distinguishable and all(g["passed"] for g in comparisons.values()))
    return dict(phase="C",groups=out,code=inputs("C"),
                passed=all(g is not None and g["passed"] for g in out.values()))


if __name__=="__main__":
    stage = sys.argv[1]
    check(stage in ("B","C"),"stage")
    machine = Machine(Path(sys.argv[3]))
    try:
        print(json.dumps((judge_b if stage=="B" else judge_c)(Path(sys.argv[2]),machine),sort_keys=True,indent=2))
    finally:
        machine.close()
