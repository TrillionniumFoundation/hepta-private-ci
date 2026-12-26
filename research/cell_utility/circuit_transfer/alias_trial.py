"""Diagnostic state ceilings and training-only prefix reuse on the matched telecom panels."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import bridge as br
from alias_states import collect,fit,identities,lookups,oracle,ORDER
from grow_trial import average,dump
from teachers import HERE,require
from tele_data import partition,TOPICS
from workflow_check import workflow,LOCK
from workflow_eval import measure,SCOPE
from workflow_fit import act,train,AMOUNTS,PILOTS,TARGETS

PLAN="9b94cdbb8d9cf29575b84776a2a047ce4acd4e0c7641c1a27ac543adc0aa2159"
PREVIOUS="9bd197f40838d9f99d4a60b7966e772e8a0d72233107cd2ef1887dab8098a392"
METHODS=(*ORDER,"transcript_only","flat","reply")
CONTROL=("flat","shared","local","reply")


def public(tau,tele,other):
    require(sha256((HERE/"ALIAS_PLAN.md").read_bytes()).hexdigest()==PLAN,"plan")
    student,raw,studies=train(tau,tele)
    require(sha256(raw).hexdigest()==LOCK,"student")
    extra=workflow(other)
    ref=studies[TOPICS[0]]
    require(sum(len(r) for n in TARGETS for r in ref.data[n].values())==15855,"original")
    require(sha256((HERE/"workflow_scope.json").read_bytes()).hexdigest()==SCOPE,"cohort")
    raw=(HERE/"workflow_score.json").read_bytes()
    require(sha256(raw).hexdigest()==PREVIOUS,"scores")
    previous=json.loads(raw)
    regular=collect(tele,"ordinary")
    bank=collect(other,"workflow")
    require(len(regular)==37166 and len(bank)==13653,"rows")
    tests={k:partition(extra,k) for k in TOPICS}
    require(all(studies[k].blocks==tests[k].blocks and studies[k].cluster==tests[k].cluster
                for k in TOPICS),"alignment")
    return student,studies,tests,regular,bank,previous


def prepare(study,bank,n):
    source={}
    counts={}
    for p in PILOTS:
        examples=study.collect(p,0,True)
        seq=examples[:128] if n=="128" else examples
        require(all(r.success and r.teacher==p for r in seq),"training")
        observed=identities(seq,bank)
        source[p],counts[p]=fit(observed,[r.y for r in seq])
    return source,counts


def compare(means):
    flags={k:means["short"]["full"]>means[k]["full"] for k in CONTROL}
    flags["tools"]=means["short"]["tools"]>=means["flat"]["tools"]
    flags["joint"]=all(flags.values())
    return flags


def evaluate(study,student,models,extra,name,previous):
    rows=study.collect(name,2)
    p=br.panel(study,name,2)
    require(all(r.teacher==name for r in rows) and tuple(r.sample for r in rows)==p.sample and
            len(rows)==previous["n"],"evaluation rows")
    labels=[r.y for r in rows]
    bank=identities(rows,extra)
    upper=oracle(bank,labels,p.group["full"])
    y=np.array(labels,np.int64)
    scores={}
    coverage={}
    for pilot in PILOTS:
        original=act(p.x,p.raw,student[pilot])
        votes=models[pilot]
        preds,coverage[pilot]=lookups(votes,bank,original["flat"])
        scores[pilot]={}
        for k,d in dict(preds,flat=original["flat"],reply=original["reply"]).items():
            m=measure(y,d,p.group)
            if k in ("flat","reply"):
                require(dump(m)==dump(previous["by_pilot"][pilot][k]),"fixed control")
            # The 24-bit method also consults the 65-bit classifier for unseen keys.
            level=k if k in ("short","transcript") else ("transcript" if k=="transcript_only" else "local")
            u=upper[level]
            require(m["hits"]<=u["hits"] and m["full"]<=u["full"] and
                    m["binary_hits"]<=u["gates"] and m["binary"]<=u["binary"],"ceiling")
            scores[pilot][k]={j:m[j] for j in ("full","tools","reply","binary","hits")}
    means={k:average([scores[p][k] for p in PILOTS]) for k in METHODS}
    return dict(n=len(rows),oracle=upper,coverage=coverage,means=means,flags=compare(means))


def aggregate(items):
    require(len(items)==6,"folds")
    n=sum(v["n"] for v in items)
    means={k:average([v["means"][k] for v in items]) for k in METHODS}
    upper={}
    for k in ORDER:
        values=[v["oracle"][k] for v in items]
        counts={j:sum(v[j] for v in values) for j in ("keys","single","opposed","ambiguous","hits","gates")}
        upper[k]=dict(**counts,full=sum(v["full"] for v in values)/6,
                      binary=sum(v["binary"] for v in values)/6,
                      coverage=F(sum(row["coverage"][p][k] for row in items for p in PILOTS),2*n))
    wins={q:sum(v["flags"][q] for v in items) for q in (*CONTROL,"tools","joint")}
    return dict(n=n,means=means,wins=wins,upper=upper)


def run(tau,tele,other,out):
    student,ordinary,tests,regular,bank,prev=public(tau,tele,other)
    prepared={}
    summary={}
    payload={}
    for topic in TOPICS:
        for size in AMOUNTS:
            models,prepared[topic+"_"+size]=prepare(ordinary[topic],regular,size)
            selected={p:student[topic,p][size] for p in PILOTS}
            for teacher in TARGETS:
                k=topic+"_"+teacher
                child="workflow_"+k+".json"
                raw=(HERE/child).read_bytes()
                require(sha256(raw).hexdigest()==prev["files"][child],"fold")
                report=json.loads(raw)
                for label,study,extra in (("ordinary",ordinary[topic],regular),("workflow",tests[topic],bank)):
                    setting=label+"_"+size
                    fold=evaluate(study,selected,models,extra,teacher,report[setting])
                    summary.setdefault(setting,[]).append(fold)
                    payload.setdefault("alias_"+k+".json",{})[setting]=fold
    totals={k:aggregate(items) for k,items in summary.items()}
    for group in ("ordinary","workflow"):
        a,b=[totals[group+"_"+n] for n in AMOUNTS]
        require(all(a["upper"][k]["full"]==b["upper"][k]["full"] for k in ORDER),"test stability")
    files={k:dump(v) for k,v in payload.items()}
    files["alias_training.json"]=dump(prepared)
    pins={k:sha256(v).hexdigest() for k,v in files.items()}
    files["alias_score.json"]=dump(dict(panels=totals,files=pins,plan=PLAN,previous=PREVIOUS,
            passed=totals["workflow_128"]["wins"]["joint"]==6))
    out.mkdir(exist_ok=True,parents=True)
    for name,data in files.items():
        with (out/name).open("xb") as f:
            f.write(data)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
