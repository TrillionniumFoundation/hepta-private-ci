"""Freeze every first passage before joining to simulated margins."""
from collections import Counter
from pathlib import Path
import json
import sys

from . import policy as p

x,l,m,q,k,t,check = p.x,p.l,p.m,p.q,p.k,p.t,p.check
HERE = l.HERE
FILES = ("PLAN.md","__init__.py","law.py","bellman.cc","calibrate.py","test_calibrate.py","policy.py",
         "test_policy.py","train.py","evaluate.py","test_evaluate.py",
         "../student_teacher_structure/selection.json","../student_teacher_structure/evaluate.py",
         "../student_teacher_predictable/arms.py","../student_teacher_predictable/certificate.json",
         "../student_teacher_predictable/evaluate.py","../student_teacher_empirical/train.py",
         "../student_teacher_anytime/audit.py","../student_teacher_anytime/certificate.json")


def sources():
    structure = json.loads((q.HERE/"selection.json").read_bytes())
    check(structure["files"]==q.identity())
    archive = json.loads((t.HERE/"selection.json").read_bytes())
    trial,seed = t.seed()
    check(archive["files"]==t.identity() and archive["seed"]==seed)
    return trial,structure,archive


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def select(raw,fn,tables,locked):
    start = x.source.timestamp()
    codes = m.r.project(raw)
    limits,chosen,predictions = p.prefix(fn,codes[:,:m.B])
    for name,key in ((p.SOLO,"independent"),(p.PEER,"fast")):
        check(predictions[name]==locked["variants"][key]["prediction"])
    elapsed = dict(prefix=p.interval(start))
    rows = {}
    for form in p.FORMS:
        start = x.source.timestamp()
        result = p.apply(tables[form],limits,chosen,codes)
        elapsed[form] = p.interval(start)
        for label,record in result.items():
            rows[f"{form}_{label}"] = record
    check(tuple(rows)==p.METHODS)
    return rows,elapsed


def run():
    files = identity()
    start = x.source.timestamp()
    trial,structure,archive = sources()
    verification,lookup = x.source.cert.build()
    check(json.loads(json.dumps(verification))==json.loads((x.source.HERE/"certificate.json").read_bytes()))
    audit = l.verify(lookup)
    costs = dict(source=p.interval(start))
    noted = x.source.timestamp()
    panels = {}
    clocks = {}
    with p.c.library() as (dll,cc), k.library() as (fn,prior_cc):
        check(prior_cc==structure["compiler"])
        costs["build"] = p.interval(noted)
        tables,report,costs["precompute"] = p.prepare(dll)
        for category in t.CONDITIONS:
            records = []
            for j,(session,posted) in enumerate(zip(archive["panels"][category],structure["panels"][category],strict=True)):
                raw,binding = q.source(trial,category,j,lookup)
                check(binding==session["binding"] and x.digest(raw)==session["selected"]["input"])
                data,elapsed = select(raw,fn,tables,posted)
                for phase,timer in elapsed.items():
                    clocks.setdefault(phase,Counter()).update(timer)
                records.append(data)
            check(len(records)==t.PANELS)
            panels[category] = records
    costs["phases"] = clocks
    check(files==identity())
    costs["all"] = p.interval(start)
    return dict(files=files,compiler=cc,previous_compiler=prior_cc,laws=audit,methods=report,panels=panels,
                shape_unit=l.VALUE,risk_unit=l.RISK,grid=l.GRID),costs


if __name__=="__main__":
    result,clock = run()
    with Path(sys.argv[1]).open("x") as fd:
        print(json.dumps(clock,indent=2,sort_keys=True),file=fd)
    print(json.dumps(result,indent=2,sort_keys=True))
