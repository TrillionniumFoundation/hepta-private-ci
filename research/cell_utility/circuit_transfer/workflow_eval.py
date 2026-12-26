"""Paired workflow and legacy evaluation of the frozen 14-action students."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import bridge as br
from grow_trial import average, dump
from teachers import HERE, require
from tele_data import archive,partition,TOPICS
from workflow_check import check,workflow,LOCK
from workflow_fit import act,train,TARGETS,PILOTS,AMOUNTS,METHODS

SCOPE = "7a724a821b506e8aef592fdb70200269bf82c0354ed48974002ac23eb2abaa04"
CONTROLS = ("flat","local","raw","reply")


def grouped(weights,hit):
    return sum(Q(int(hit[g].sum()),d) for d,g in weights)


def measure(y,d,groups):
    positive = y>0
    called = d>0
    hit = d==y
    gate = called==positive
    require(len(y)==len(d) and (((y>=0)&(y<=14)) & ((d>=0)&(d<14))).all(),"actions")
    right_tool = int((positive&hit).sum())
    wrong = int((positive&called&~hit).sum())
    require(int(gate.sum())==int(hit.sum())+wrong,"binary decomposition")
    result = dict(full=grouped(groups["full"],hit),tools=grouped(groups["tools"],hit),
                  binary=grouped(groups["full"],gate),reply=grouped(groups["reply"],hit),
                  gate_tools=grouped(groups["tools"],gate),hits=int(hit.sum()),
                  binary_hits=int(gate.sum()),wrong_name=wrong,right_tool=right_tool,
                  false_tool=int((~positive&called).sum()),miss=int((positive&~called).sum()))
    require(result["full"]<=result["binary"] and result["tools"]<=result["gate_tools"],"subset")
    return result


def trial(study,target,students):
    rows = study.collect(target,2)
    obs = br.panel(study,target,2)
    y = np.array([s.y for s in rows])
    values = {}
    for pilot in PILOTS:
        predictions = act(obs.x,obs.raw,students[pilot])
        values[pilot] = {k:measure(y,d,obs.group) for k,d in predictions.items()}
        tool = predictions["tool"]
        for k,d in predictions.items():
            if k not in ("flat","reply"):
                require(((d==0)|(d==tool)).all(),"fixed tool")
        require(values[pilot]["tool"]["hits"]==values[pilot]["tool"]["right_tool"],"tool-only")
    means = {k:average([v[k] for v in values.values()]) for k in METHODS}
    a = means["soft"]
    flags = {k:a["full"]>means[k]["full"] for k in CONTROLS}
    flags["tools"] = a["tools"]>=means["flat"]["tools"]
    flags["joint"] = all(flags.values())
    return dict(n=len(y),tools=int((y>0).sum()),outside=int((y>=14).sum()),
                means=means,flags=flags,by_pilot=values)


def report(folds):
    rows = list(folds.values())
    require(len(rows)==6,"teacher by incident")
    census = {k:sum(r[k] for r in rows) for k in ("n","tools","outside")}
    means = {k:average([r["means"][k] for r in rows]) for k in METHODS}
    wins = {k:sum(r["flags"][k] for r in rows) for k in (*CONTROLS,"tools","joint")}
    transfer = {}
    for k in ("flat","local","raw","frozen","pooled"):
        gaps = [(row["means"]["soft"]["binary"]-row["means"][k]["binary"],
                 row["means"]["soft"]["full"]-row["means"][k]["full"]) for row in rows]
        transfer[k] = dict(gate_up=sum(x>0 for x,y in gaps),both_up=sum(min(x,y)>0 for x,y in gaps),
                           up_but_exact_lower=sum(x>0>y for x,y in gaps))
    return dict(census=census,means=means,wins=wins,transfer=transfer)


def run(tau,tele,wf,out):
    models,training,studies = train(tau,tele)
    require(training==(HERE/"workflow_lock.json").read_bytes() and sha256(training).hexdigest()==LOCK,"lock")
    regular = archive(tele)
    extra = workflow(wf)
    receipt = dump(check(regular,extra))
    require(receipt==(HERE/"workflow_scope.json").read_bytes() and sha256(receipt).hexdigest()==SCOPE,"inputs")
    files,summary = {},{}
    for t in TOPICS:
        a,b = studies[t],partition(extra,t)
        require(a.blocks==b.blocks and a.cluster==b.cluster,"task alignment")
        for k in TARGETS:
            target = t+"_"+k
            rows = {}
            for size in AMOUNTS:
                students = {p:models[t,p][size] for p in PILOTS}
                for s,domain in (("ordinary",a),("workflow",b)):
                    name = s+"_"+size
                    result = trial(domain,k,students)
                    rows[name] = result
                    summary.setdefault(name,{})[target]=result
            files["workflow_"+target+".json"] = dump(rows)
    aggregated = {s:report(v) for s,v in summary.items()}
    for name,r in aggregated.items():
        census = r["census"]
        group = extra if name.startswith("workflow") else regular
        require(census["n"]==sum(group[3][k]["rows"] for k in TARGETS),"census")
    outputs = {k:sha256(v).hexdigest() for k,v in files.items()}
    bindings = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in ("workflow_eval.py","workflow_check.py")}
    files["workflow_score.json"] = dump(dict(panels=aggregated,files=outputs,lock=LOCK,scope=SCOPE,
            code=bindings,passed=aggregated["workflow_128"]["wins"]["joint"]==6))
    out.mkdir(exist_ok=True,parents=True)
    for name,body in files.items():
        with (out/name).open("xb") as f:
            f.write(body)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
