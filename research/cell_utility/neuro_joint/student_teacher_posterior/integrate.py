"""Integrate all frozen policies against the same exact law. No fifth-panel seed or examples."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import certificate as c

p,check = c.p,c.check
old,a = p.old,p.a
f = old.l.f
HERE = Path(__file__).parent
FILES = ("PLAN.md","population.py","certificate.py","integrate.py","test_certificate.py",
         "../student_teacher_fresh/lock.json","../student_teacher_residual/lock.json")


def load(repo):
    previous = HERE.parent/"student_teacher_fresh"
    lock = json.loads((previous/"lock.json").read_bytes())
    for name,digest in lock["files"].items():
        check(sha256((previous/name).read_bytes()).hexdigest()==digest)
    check(lock["arms"]==list(old.ARMS))
    rebuilt,tables,_,models = f.build(repo)
    check(rebuilt==json.loads((f.HERE/"lock.json").read_bytes()))
    return tables,models


def integrate(rows,trained,budget,upper):
    tables,models = trained
    @lru_cache(maxsize=None)
    def predict(name,text,marks,visible):
        take_log = []
        def take(i):
            check(i==len(take_log) and i<budget)
            take_log.append(i)
            stated,pending,delivered,title,full,options = visible[i]
            return p.g.host.Visible(bool(stated),bool(pending),bool(delivered),title,full,options)
        if name in a.CANDIDATES:
            selected = a.run(name,text,marks,budget,take,models)
        elif name in old.l.ARMS:
            selected = old.l.z.execute(tables[budget,name],text,marks,budget,take)
        else:
            selected = old.control(name,text,marks,budget,take)
        check(len(set(selected))==len(selected) and set(selected)<=set(take_log))
        return sum(1<<i for i in selected),len(take_log)
    totals = defaultdict(Counter)
    for world,w in rows.items():
        visible = world.project("base")[1:budget+1]
        # Only the old three flags and the original six fields enter predict().
        for name in old.ARMS:
            decision,calls = predict(name,world.text(),world.mentions,visible)
            totals[name,world.kind].update(hits=w*int(decision==world.truth),reads=calls*w,mass=w)
    table = {}
    for name in old.ARMS:
        groups = {k:c.Stats(**totals[name,k]) for k in p.KINDS}
        overall = c.plus(groups.values())
        check(overall.mass==p.TOTAL and groups["blind"].hits*2<=groups["blind"].mass)
        report = overall.report("base")
        gap = upper-F(report["net"])
        check(gap>=0)
        table[name] = dict(report,gap=str(gap),groups={k:v.report("base") for k,v in groups.items()})
    check(table["fixed"]==table["mention_first"])
    return dict(table=table,evaluations=predict.cache_info().misses)


def measure(repo):
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    training = load(repo)
    probabilities = p.audit()
    worlds = p.build()
    results = {}
    for budget in a.BUDGETS:
        controls = c.evaluate(worlds,budget)
        frozen = integrate(worlds,training,budget,F(controls["base"]["net"]))
        results[str(budget)] = dict(controls=controls,**frozen)
    return dict(files=files,denominator=p.TOTAL,states=len(worlds),
                independent=probabilities,results=results)


if __name__=="__main__":
    print(json.dumps(measure(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
