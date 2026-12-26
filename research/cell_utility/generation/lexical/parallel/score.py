"""Independent predictions and paired outcomes for the already-exposed two panels."""
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

import numpy as np

from ...data import require
from ..telecom import corpus
from . import schema,model
from .fit import HERE,emit,prepare

COMPARISONS = (
    ("mini","all","reuse","single",0.),
    ("mini","parallel","reuse","single",0.),
    ("o4","all","reuse","single",-.005),
    ("mini","parallel","reuse","repeat",0.),
    ("mini","parallel","reuse","slots",0.),
    ("mini","all","shape","single",0.),
    ("mini","parallel","shape","single",0.),
    ("o4","all","shape","single",0.))


def limits(rows,student,output):
    schema_def = student.schema
    labels = [r.target for r in rows]
    names = [all(m in schema_def.names for m in t) for t in labels]
    legal = [schema_def.valid(t) for t in labels]
    first = [a==b[:1] for a,b in zip(output["single"],labels,strict=True)]
    repeat = [ok and len(set(t))<=1 for t,ok in zip(labels,legal,strict=True)]
    reuse = [ok and (len(t)<=1 or t in student.support) for t,ok in zip(labels,legal,strict=True)]
    support = dict(registered=names,legal=legal,repeat_possible=repeat,reuse_possible=reuse)
    for key,allowed in (("legal",legal),("repeat",repeat),("reuse",reuse)):
        support[key+"_given_first"] = np.logical_and(first,allowed)
    return {k:schema.upper(rows,v) for k,v in support.items()}


def outcome(rows,predictions):
    targets = [r.target for r in rows]
    first = predictions["single"]
    lengths = np.array(list(map(len,targets)))
    parallel = lengths>1
    masks = dict(all=np.ones(len(rows),bool),parallel=parallel)
    task = np.array([r.task for r in rows])
    counts = {k:np.bincount(task[m],minlength=task.max()+1) for k,m in masks.items()}
    reference = np.array([a==b for a,b in zip(first,targets,strict=True)])
    summary,rates = {},{}
    for key,proposal in predictions.items():
        hit = np.array([a==b for a,b in zip(proposal,targets,strict=True)])
        lead = np.array([a[:1]==b[:1] for a,b in zip(proposal,targets,strict=True)])
        n = np.array(list(map(len,proposal)))
        expanded = n>1
        matched = lengths==n
        rates[key] = {}
        for name,mask in masks.items():
            correct = np.bincount(task[mask],weights=hit[mask],minlength=len(counts[name]))
            ok = counts[name]>0
            rates[key][name] = correct[ok]/counts[name][ok]
        profile = schema.upper(rows,hit)
        profile.update(macro=float(rates[key]["all"].mean()),
                       parallel_macro=float(rates[key]["parallel"].mean()) if parallel.any() else None,
                       calls=int(hit[lengths>0].sum()),first=int(lead.sum()),length=int(matched.sum()),
                       parallel_first=int(lead[parallel].sum()),parallel_length=int(matched[parallel].sum()),
                       parallel_first_length=int((lead[parallel]&matched[parallel]).sum()),
                       proposed_parallel=int(expanded.sum()),
                       proposed_on_parallel=int(expanded[parallel].sum()),
                       harmful_extension=int((expanded&reference).sum()),
                       total_delta=int(hit.sum()-reference.sum()),
                       slots=[dict(
                          support=int((lengths>j).sum()),offered=int((n>j).sum()),
                          correct=sum(len(a)>j and len(b)>j and a[j]==b[j]
                                      for a,b in zip(proposal,targets,strict=True)))
                              for j in range(schema.LIMIT)])
        if key!="base":
            require(all(a[:1]==b for a,b in zip(proposal,first,strict=True)),"first head drift")
            require(profile["total_delta"]==profile["parallel"]-profile["harmful_extension"],
                    "gain is exact multi minus lost singleton")
        summary[key] = profile
    return summary,rates


def estimate(rates):
    output = []
    for subset,seed in (("all",24122970),("parallel",24122971)):
        keys = [item for item in COMPARISONS if item[1]==subset]
        values = np.column_stack([rates[teacher][a][subset]-rates[teacher][b][subset]
                                  for teacher,_,a,b,_ in keys])
        n = len(values)
        require(n>0,"no tasks in registered comparison")
        rng = np.random.default_rng(seed)
        boot = np.empty((20000,len(keys)))
        for i in range(0,len(boot),200):
            boot[i:i+200] = values[rng.integers(n,size=(200,n))].mean(axis=1)
        lo,hi = np.quantile(boot,[.025/8,1-.025/8],axis=0)
        for j,key in enumerate(keys):
            teacher,_,a,b,margin = key
            d = values[:,j]
            output.append(dict(source=teacher,scope=subset,model=a,reference=b,
                               improvement=float(d.mean()),interval=[float(lo[j]),float(hi[j])],
                               tasks=n,margin=margin,primary=key in COMPARISONS[:3],
                               wins=int((d>0).sum()),ties=int((d==0).sum()),losses=int((d<0).sum()),
                               passed=bool(lo[j]>margin)))
    return output,all(v["passed"] for v in output if v["primary"])


def evaluate(repo,teacher,frozen):
    start = clock()
    student,roster,mapping,known = frozen
    items,_,_ = corpus.stage(repo,"held",roster,teacher)
    rows = schema.records(items,mapping,student.schema,with_hints=True)
    require(all(r.owner<0 for r in rows) and len(items)==152,"held trials")
    timing = dict(input_ns=clock()-start)
    start = clock()
    predictions = model.predict(student,rows)
    timing["predict_ns"] = clock()-start
    stat = schema.summary(rows,student.schema,known)
    reference = json.loads((HERE.parent/"telecom/results.json").read_text())["panels"][teacher]["sample"]
    require(stat["steps"]==reference["actions"] and stat["parallel"]==reference["parallel"] and
            stat["calls"]==reference["tools"],"held action coverage")
    upper = limits(rows,student,predictions)
    measured,rates = outcome(rows,predictions)
    for key,metrics in measured.items():
        ceiling = upper["legal" if key=="base" else "legal_given_first"]
        require(all(metrics[q]<=ceiling[q] for q in ("steps","parallel","trials","tasks")),"upper bound")
    return dict(population=stat,upper=upper,metrics=measured),rates,timing


def study(repo):
    manifest,timing,frozen = prepare(repo)
    require(manifest==json.loads((HERE/"lock.json").read_text()),"training mismatch")
    panels,rates = {},{}
    for teacher in ("o4","mini"):
        panels[teacher],rates[teacher],timing[teacher] = evaluate(repo,teacher,frozen)
    tests,passed = estimate(rates)
    return dict(panels=panels,tests=tests,passed=passed),timing


if __name__=="__main__":
    result,timing = study(Path(sys.argv[1]))
    print(json.dumps(timing,sort_keys=True),file=sys.stderr)
    emit(result)
