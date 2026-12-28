"""Diagnose unsupported inputs and fit one specialist per visible-user cohort."""
import json
from pathlib import Path
import sys

import numpy as np
from prefix import DOMAINS,root,split,task_root
from ..freeze import project,empty_audit,matrix
from ..visibility import agent_view
from ..score import readout
from .fit import require,controls
from .integer import exact,path
from .panels import HERE,others,FILES,WORKFLOW,read_target,metrics,effect,evidence,collect
from .support import experts,apply


def cohort(folder,held):
    rows,ok = [],[]
    tasks,successful = set(),set()
    audit = {}
    for mode,pins in {"default":WORKFLOW,**FILES}.items():
        for teacher in ("o4","gpt"):
            ep,_ = read_target(folder,teacher,pins,"_telecom-workflow_"+mode+"_")
            ids = sorted({task_root("telecom",e["task_id"]) for e in ep})
            train,test = split(ids)
            require(len(train)==76 and set(test)==held,"held-out identities")
            seen = set()
            for e in agent_view(ep):
                key = task_root("telecom",e["task_id"])
                if key not in train:
                    continue
                tasks.add(key)
                batch = list(project(e,empty_audit()))
                rows.extend(batch)
                if e["reward_info"]["reward"]==1 and batch:
                    successful.add(key)
                    seen.add(key)
                    ok.extend(batch)
            audit[teacher+"-"+mode] = len(train)-len(seen)
    require(len(tasks)==76 and not tasks&held,"training overlap")
    def design(items):
        if not items:
            return np.empty((0,65),dtype=np.int64),np.empty((0,2),dtype=np.int64)
        return matrix(items)
    return design(ok),design(rows),dict(empty_by_panel=audit,empty=len(tasks-successful),
        tasks=len(tasks),roster=root(sorted(tasks)))


def register(dataset,anchor,p0):
    x,y = dataset
    arms = experts(x,y,anchor,p0)
    return arms,[dict(n=a.count,tools=int(y[x[:,23]==i,1].sum()),
        free=a.null.shape[1],anchored=root(a.anchored.tolist()),plain=root(a.plain.tolist()))
        for i,a in enumerate(arms)]


def run(archive,folder,binary,repo):
    raw,p0,chunks,early,_ = collect(archive,folder)
    baseline = json.loads((HERE/"shift.json").read_bytes())
    success,all_rows,audit = cohort(folder,set(early["o4"][2]))
    trained,audit["success"] = register(success,raw,p0)
    all_models,audit["all"] = register(all_rows,raw,p0)
    anchor = raw.astype(np.int64)
    source,_ = exact(anchor)
    xnew = np.vstack([x for x,y in chunks]).astype(np.int64)
    destination,_ = exact(xnew)
    known = {r.tobytes() for r in xnew}
    model,_ = controls(raw,p0,chunks)
    adapted = model["soft"][-1]
    integer = path(anchor,p0,chunks,source,anchor[:1])[0][-1]
    require(root([p0.tolist(),adapted.tolist(),integer.tolist(),source.tolist()])==baseline["registered"],
            "models changed")
    audit.update(anchor_no_user=int((anchor[:,23]==0).sum()),
                 new_no_user=int((xnew[:,23]==0).sum()),destination_free=destination.shape[1])
    values = {name:(name if name in DOMAINS else "telecom",p) for name,p in early.items()}
    shifted = others(repo,folder)
    values.update(shifted)
    rng = np.random.default_rng(24122674)
    draws,panels = {},{}
    for name,(domain,(x,y,ids)) in values.items():
        past = baseline["panels" if name in shifted else "previous"][name]
        require(root(sorted(set(ids)))==past["roster"],"roster changed")
        if domain not in draws:
            draws[domain] = rng.integers(0,past["tasks"],(12000,past["tasks"]))
        s_bad,d_bad = x@source!=0,x@destination!=0
        missing = x[:,23]==0
        arms = apply(x,p0,source,destination,adapted,known,trained,all_models)
        ref = metrics(arms["source"][0],y,ids)
        scores = {}
        for k,(z,mask) in arms.items():
            r = metrics(z,y,ids)
            b,h = [effect(diff,draws[domain]) for diff in (r-ref)[:,:2].T]
            def passed(key):
                return ((b[key][1]<=.005 and h["mean"]>=-.005) if domain in DOMAINS else
                         (b[key][1]<0 and h["mean"]>=0))
            if k in ("source","span"):
                old = past["scores"][k]
                require(evidence(r)["hit"]==old["hit"] and b==old["brier_delta"],"old result")
            scores[k] = dict(evidence(r),routed=int(mask.sum()),delta=b,hit_delta=h,
                             passed=passed("ci"),adjusted=passed("adjusted"))
        panels[name] = dict(domain=domain,rows=len(y),missing_user=int(missing.sum()),
            missing_preserved=int((missing&~s_bad.any(axis=1)).sum()),
            bad_source=s_bad.sum(axis=0).tolist(),bad_target=d_bad.sum(axis=0).tolist(),
            bad_both=int((s_bad.any(axis=1)&d_bad.any(axis=1)).sum()),scores=scores)
    probes = np.unique(np.vstack([p[0] for _,p in values.values()]),axis=0)
    for w in trained+all_models:
        for head in (w.anchored,w.plain):
            require(np.array_equal(readout(binary,[head.T.tolist()],probes),probes@head),"native")
    counts = {k:{group:{metric:sum(int(panels[n]["scores"][k][metric]) for n in roster)
                for metric in ("passed","adjusted")} for group,roster in
                (("previous",early),("shifted",shifted))} for k in scores}
    return dict(audit=audit,panels=panels,counts=counts,native_unique=len(probes),
        primary=counts["success"]["previous"]["passed"]==5 and
                counts["success"]["shifted"]["passed"]==11)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
