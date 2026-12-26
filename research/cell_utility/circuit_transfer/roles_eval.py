"""Locked scores and matched controls. Do not call external tools or agents."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

import bridge as br
from grow_trial import dump,average
from roles_fit import run,predict,MODES
from roles_input import features,matrix,MODULES
from teachers import HERE,require
from tele_data import partition,TOPICS
from workflow_check import workflow,check
from workflow_eval import measure,SCOPE
from workflow_fit import PILOTS,TARGETS,AMOUNTS

PREVIOUS="9bd197f40838d9f99d4a60b7966e772e8a0d72233107cd2ef1887dab8098a392"
COMPARISONS=("flat","reply","typed","uniform","matched")
FIELDS=("full","tools","reply","binary","hits","right_tool","false_tool","miss","wrong_name")
ROUTES=tuple(a+b for a,b in product(MODULES,repeat=2))


def contrast(scores,route):
    require(set(scores)==set(ROUTES) and route in scores,"routes")
    uniform=average(list(scores.values()))
    same=[scores[p] for p in ROUTES if len(set(p))==len(set(route))]
    matched=average(same)
    require(len(same)==(4 if route[0]==route[1] else 12) and matched==uniform and
            matched==average([scores[k+k] for k in MODULES]),"role marginals")
    return dict(typed=scores["UT"],learned=scores[route],uniform=uniform,matched=matched)


def one(x,y,groups,model,ref):
    heads,route=model
    pred={k:predict(x,k,heads[k]) for k in MODES}
    pred["reply"]=np.zeros(len(y),np.int64)
    results={k:measure(y,d,groups) for k,d in pred.items()}
    require(all(dump(results[k])==dump(ref[k]) for k in ("flat","reply")),"controls")
    variants={a+b:measure(y,np.where(x[:,0],pred[b],pred[a]),groups)
              for a,b in product(MODULES,repeat=2)}
    require(all(variants[k+k]==results[k] for k in MODULES),"fixed role")
    results.update(contrast(variants,route))
    return {k:{f:d[f] for f in FIELDS} for k,d in results.items()}


def compare(means):
    sel=means["learned"]
    wins={k:sel["full"]>means[k]["full"] for k in COMPARISONS}
    wins["tools"]=sel["tools"]>=means["flat"]["tools"]
    wins["joint"]=all(wins.values())
    return wins


def evaluate(study,bank,teacher,models,base):
    ex=study.collect(teacher,2)
    p=br.panel(study,teacher,2)
    x=matrix(ex,bank)
    require(tuple(r.sample for r in ex)==p.sample and len(ex)==base["n"] and
            (x[:,:65]==p.raw).all() and set(r.source for r in ex)<=set(study.blocks[2]),"test")
    y=np.array([r.y for r in ex],np.int64)
    by_pilot={name:one(x,y,p.group,models[name],base["by_pilot"][name]) for name in PILOTS}
    means={k:average([v[k] for v in by_pilot.values()]) for k in by_pilot[PILOTS[0]]}
    return dict(n=len(ex),user=int((x[:,0]==0).sum()),tools=int((y>0).sum()),
                by_pilot=by_pilot,means=means,flags=compare(means))


def aggregate(folds):
    require(len(folds)==6,"folds")
    means={k:average([f["means"][k] for f in folds]) for k in folds[0]["means"]}
    hits={k:sum(f["means"][k]["hits"] for f in folds) for k in means}
    wins={k:sum(f["flags"][k] for f in folds) for k in folds[0]["flags"]}
    return dict(n=sum(f["n"] for f in folds),user=sum(f["user"] for f in folds),
                means=means,hits=hits,wins=wins)


def main(tele,wf,out):
    models,original,regular,lock=run(tele)
    require((HERE/"roles_lock.json").read_bytes()==lock,"frozen")
    other=workflow(wf)
    require(sha256(dump(check(original,other))).hexdigest()==SCOPE,"matched inputs")
    extra=features(wf,"workflow")
    previous=(HERE/"workflow_score.json").read_bytes()
    require(sha256(previous).hexdigest()==PREVIOUS,"controls")
    files,panels={},{}
    for topic in TOPICS:
        a,b=partition(original,topic),partition(other,topic)
        for teacher in TARGETS:
            tag=topic+"_"+teacher
            name="workflow_"+tag+".json"
            raw=(HERE/name).read_bytes()
            require(sha256(raw).hexdigest()==json.loads(previous)["files"][name],"fold")
            ref=json.loads(raw)
            fold={}
            for size in AMOUNTS:
                fitted={p:models[topic,p,size] for p in PILOTS}
                for panel,s,bank in (("ordinary",a,regular),("workflow",b,extra)):
                    key=panel+"_"+size
                    fold[key]=evaluate(s,bank,teacher,fitted,ref[key])
                    panels.setdefault(key,[]).append(fold[key])
            files["roles_"+tag+".json"]=dump(fold)
    summary={k:aggregate(v) for k,v in panels.items()}
    files["roles_score.json"]=dump(dict(panels=summary,lock=sha256(lock).hexdigest(),previous=PREVIOUS,
        files={k:sha256(v).hexdigest() for k,v in files.items()},
        passed=summary["workflow_128"]["wins"]["joint"]==6))
    out.mkdir(exist_ok=True,parents=True)
    for name,data in files.items():
        with (out/name).open("xb") as f:
            f.write(data)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
