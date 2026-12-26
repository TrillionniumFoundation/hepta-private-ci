"""Held incidents under fixed call decisions. Unknown true actions stay in the denominator."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import mode_scope as modes
import workflow_check as wf
from source_tele_fit import bind,td,require
from source_effect import average,t,NAMES,clean
from rename_tools import names,score


CONTRASTS = {"full":("own/tool/role","all/tool/role"),
             "equal":("match","rotation"),"mean":("singles","rotation"),
             "multiplicity":("match4","joint"),
             "local":("own/any/plain","own/tool/role")}
METRICS = ("balanced","tools","hits","corrected","lost","switched","wrong_tool")


def decisions(rows,head):
    # This routine never indexes the training action table by a test outcome.
    x = np.asarray([(*r.x,1) for r in rows],np.int64)
    require(np.array_equal(head[0],head[1]) and x.shape[1]==65,"base")
    return (x@head[0]).argmax(1)


def one(study,topic,bank,target):
    rows = study.collect(target,2)
    base = decisions(rows,bank[target+"/any/plain"])
    y = np.array([r.y for r in rows])
    require(len(rows)>0 and np.any(y>0) and y.min()>=0 and y.max()<=len(td.ACTIONS),"support")
    def use(code):
        pred = np.where(base>0,names(rows,bank[code]),0)
        require(np.array_equal(pred>0,base>0) and pred.max()<len(td.ACTIONS),"invariant")
        m = score(study,rows,base,pred)
        require(m["hits"]+int(np.sum(y==len(td.ACTIONS)))<=len(rows),"unknown")
        return {key:m[key] for key in METRICS}
    data = {}
    for label,pool in (("own",target),("all","all")):
        for sample in ("any","tool"):
            for role in ("plain","role"):
                suffix = "/"+sample+"/"+role
                data[label+suffix] = use(pool+suffix)
    for control in ("repeated","match","match4"):
        data[control] = use(target+"/"+control)
    for j in range(4):
        data["mix"+str(j)] = use("mix"+str(j))
    data["rotation"] = average([data["mix"+str(j)] for j in range(4)])
    data["singles"] = average([use(n+"/match") for n in NAMES])
    data["joint"] = use("joint")
    require(data["own/any/plain"]["switched"]==0,"reference")
    counts = dict(rows=len(rows),tools=int(np.sum(y>0)),outside=int(np.sum(y==len(td.ACTIONS))),
                  supported=len({s.source for s in rows}),possible=len(study.blocks[2]),
                  false=int(((base>0)&(y==0)).sum()),miss=int(((base==0)&(y>0)).sum()))
    return dict(topic=topic,target=target,counts=counts,quality=data)


def collapse(folds):
    weights = {}
    for code in folds[0]["quality"]:
        seq = [r["quality"][code] for r in folds]
        totals = average(seq)
        weights[code] = {k:(v if k in ("balanced","tools") else v*len(seq)) for k,v in totals.items()}
    gaps = {}
    for name,(a,b) in CONTRASTS.items():
        gaps[name] = {}
        for field in ("balanced","tools"):
            diffs = [f["quality"][b][field]-f["quality"][a][field] for f in folds]
            gaps[name][field] = dict(mean=sum(diffs,F())/len(folds),wins=sum(d>0 for d in diffs),
                                     ties=sum(d==0 for d in diffs))
    support = sum((Counter(r["counts"]) for r in folds),Counter())
    return dict(n=len(folds),support={k:support[k] for k in folds[0]["counts"]},scores=weights,
                gaps=gaps,passed=all(gaps[x][k]["mean"]>0 for x in ("full","equal")
                                     for k in ("balanced","tools")))


def compact(f):
    # Retain every prediction count and score, suppress repeated metric names.
    return [f["topic"],f["target"],f["counts"],
            {code:[s[k] for k in METRICS] for code,s in f["quality"].items()}]


def panels(folder,workflow,other):
    lock,core,banks = bind(folder)
    require(lock==json.loads(Path(__file__).with_name("source_tele_lock.json").read_bytes()),"lock")
    ordinary = {topic:td.partition(core,topic) for topic in td.TOPICS}
    def evaluate(studies,teachers):
        for topic in td.TOPICS:
            u,v = studies[topic],ordinary[topic]
            require(u.blocks==v.blocks and u.cluster==v.cluster,"split")
        return [one(studies[topic],topic,banks[topic],target)
                for topic in td.TOPICS for target in teachers]
    full = evaluate(ordinary,NAMES)
    yield "core",full
    yield "ordinary_default",[v for v in full if v["target"] in modes.TARGETS]
    shifted = wf.workflow(workflow)
    wf.check(core,shifted)
    yield "workflow_default",evaluate({k:td.partition(shifted,k) for k in td.TOPICS},modes.TARGETS)
    catalog,refs = modes.sources(),modes.original(folder,workflow)
    scope = json.loads((modes.HERE/"mode_scope.json").read_bytes())["reports"]
    for domain in modes.DOMAINS:
        for mode in modes.MODES:
            name = domain+"_"+mode
            ss,extra,report = modes.load_mode(catalog,refs,other,domain,mode)
            require(report==scope[name],"registered cohort")
            yield name,evaluate(ss,modes.TARGETS)
            del ss,extra,report


def run(*folders):
    details = {}
    summary = {}
    for label,folds in panels(*folders):
        details[label] = [compact(f) for f in folds]
        report = collapse(folds)
        summary[label] = report
        if label=="core":
            report["topics"] = {topic:collapse([r for r in folds if r["topic"]==topic])
                                for topic in td.TOPICS}
        print(label,report["support"]["rows"],file=sys.stderr,flush=True)
    require(len(summary)==9,"panel count")
    return clean(dict(summary=summary,production=False)),clean(dict(columns=list(METRICS),data=details))


def encode(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"))+"\n").encode()


if __name__=="__main__":
    summary,details = run(*map(Path,sys.argv[1:4]))
    extra = encode(details)
    summary["details"] = sha256(extra).hexdigest()
    if len(sys.argv)==5:
        with Path(sys.argv[4]).open("xb") as f:
            f.write(extra)
    sys.stdout.buffer.write(encode(summary))
