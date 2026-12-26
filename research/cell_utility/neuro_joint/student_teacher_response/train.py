"""Prepare the full response table, select without observing suffixes and replay frozen tapes."""
from collections import Counter
import json
from pathlib import Path
import sys

from . import policy as b

a,p,t,x,k,q,m,check = b.a,b.p,b.t,b.x,b.k,b.q,b.m,b.check
l,tr,HERE = b.l,b.prev.tr,b.a.HERE
FILES = ("PLAN.md","__init__.py","curve.py","response.cc","test_curve.py","policy.py",
         "train.py","test_policy.py","evaluate.py","test_evaluate.py",
         "../student_teacher_stopping/train.py","../student_teacher_stopping/policy.py",
         "../student_teacher_stopping/evaluate.py","../student_teacher_stopping/selection.json",
         "../student_teacher_stopping/results.json","../student_teacher_structure/kernel.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def sources():
    selected = json.loads((l.HERE/"selection.json").read_bytes())
    scores = json.loads((l.HERE/"results.json").read_bytes())
    check(selected["files"]==tr.identity() and scores["selection"]==x.digest((l.HERE/"selection.json").read_bytes()))
    return selected,scores,tr.sources()


def run():
    files = identity()
    start = x.source.timestamp()
    selected,_,(trial,structure,archive) = sources()
    certificate,lookup = x.source.cert.build()
    check(json.loads(json.dumps(certificate))==json.loads((x.source.HERE/"certificate.json").read_bytes()))
    clocks = dict(source=p.interval(start))
    noted = x.source.timestamp()
    panels = {}
    elapsed = {}
    with a.library() as (response,cc), b.c.library() as (dll,risk_cc), k.library() as (fn,prior_cc):
        check(risk_cc==selected["compiler"] and prior_cc==structure["compiler"])
        clocks["build"] = p.interval(noted)
        table,report,clocks["prepare"] = b.prepare(dll,response,selected)
        for category in t.CONDITIONS:
            sessions = []
            for j,old in enumerate(selected["panels"][category]):
                raw,binding = q.source(trial,category,j,lookup)
                session = archive["panels"][category][j]
                check(session["binding"]==binding and session["selected"]["input"]==x.digest(raw))
                result,cost = b.replay(table,fn,m.r.project(raw),old)
                sessions.append(result)
                for phase,values in cost.items():
                    elapsed.setdefault(phase,Counter()).update(values)
            check(len(sessions)==t.PANELS)
            panels[category] = sessions
    clocks["phases"] = elapsed
    check(identity()==files)
    clocks["all"] = p.interval(start)
    return dict(files=files,compiler=cc,profiles=report,panels=panels,
                unit=a.VALUES,denominator=a.PRICE,radius=b.RADIUS),clocks


if __name__=="__main__":
    report,clock = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,indent=2,sort_keys=True),file=f)
    print(json.dumps(report,indent=2,sort_keys=True))
