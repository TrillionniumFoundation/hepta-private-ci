"""Freeze the individual choices before consulting any hidden profile in evaluation."""
from collections import Counter
import json
from pathlib import Path
from random import Random
import sys

from . import protocol as p

m,x,check = p.m,p.x,p.check
t,HERE = m.t,m.HERE
ONE,HIDDEN,INDEPENDENT,SIZES = CONDITIONS = ("one","hidden","independent","sizes")
PANELS = 16
FILES = ("audit.json","protocol.py","test_protocol.py","train.py","test_train.py","evaluate.py","test_evaluate.py",
         "../student_teacher_predictable/train.py","../student_teacher_predictable/evaluate.py",
         "../student_teacher_guard/law.py","../student_teacher_guard/panel.py")


def identity():
    check(json.loads((HERE/"audit.json").read_bytes())==json.loads(json.dumps(p.prior.audit())))
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def seed():
    raw = (HERE/"seed.txt").read_bytes()
    parsed = x.source.b.d.t.parse(raw)
    for directory in ("student_teacher_predictable","student_teacher_anytime","student_teacher_guard",
                      "student_teacher_feedback","student_teacher_fresh"):
        check(raw!=(HERE.parent/directory/"seed.txt").read_bytes())
    return parsed,x.digest(raw)


def rng(trial,condition,index,role,slot=None):
    check(condition in CONDITIONS and 0<=index<PANELS)
    return Random(f"label-free-peer-v1/{trial}/{condition}/{index}/{role}/{slot}")


def setup(trial,condition,index):
    order = list(range(m.P))
    rng(trial,condition,index,"tickets").shuffle(order)
    latent = rng(trial,condition,index,"profiles")
    def draw():
        return latent.randrange(*latent.choice(t.INTERVALS))
    if condition==ONE:
        profiles = [(draw(),1)]*m.P
    elif condition==HIDDEN:
        members = [latent.randrange(a,b) for a,b in t.INTERVALS]
        profiles = [(rate,1) for rate in members for _ in range(m.P//3)]
        latent.shuffle(profiles)
    else:
        profiles = [(draw(),latent.randrange(1,4) if condition==SIZES else 1) for _ in range(m.P)]
    check(len(profiles)==m.P and all(0<=rate<96 and 1<=size<=3 for rate,size in profiles))
    return profiles,order


def digest(profiles,order):
    return x.digest(bytes(z for pair in profiles for z in pair)+bytes(order))


def simulate(trial,condition,index,table):
    profiles,order = setup(trial,condition,index)
    data = bytearray()
    cost = Counter()
    teachers = [0]*x.b.N
    for slot,(rate,size) in enumerate(profiles):
        fresh = rng(trial,condition,index,"events",slot)
        actor = rng(trial,condition,index,"teacher",slot).randrange(x.b.N)
        for _ in range(m.N):
            world = t.panel.draw(fresh,rate,size)
            code,_,ok,reads,color,joint = table[world][actor]
            teachers[actor] += 1
            actor = (actor+1+code)%x.b.N
            cost.update(correct=ok,reads=reads,color=color,joint=joint)
            data.append(code)
    check(sum(teachers)==len(data)==m.P*m.N)
    start = x.source.timestamp()
    selected = p.simulate(bytes(data),order)
    clock = x.source.interval(start,x.source.timestamp())
    return dict(binding=digest(profiles,order),teachers=teachers,cost=cost,selected=selected),clock


def run():
    files = identity()
    trial,commit = seed()
    start = x.source.timestamp()
    verification,table = x.source.cert.build()
    check(json.loads(json.dumps(verification))==json.loads((x.source.HERE/"certificate.json").read_bytes()))
    reports = {}
    times = dict(source=x.source.interval(start,x.source.timestamp()))
    for condition in CONDITIONS:
        begin = x.source.timestamp()
        rows = []
        costs = Counter()
        for j in range(PANELS):
            record,meter = simulate(trial,condition,j,table)
            rows.append(record)
            costs.update(meter)
        reports[condition] = rows
        times[condition] = dict(selection=costs,all=x.source.interval(begin,x.source.timestamp()))
    check(files==identity() and seed()[1]==commit)
    times["all"] = x.source.interval(start,x.source.timestamp())
    return dict(files=files,seed=commit,panels=reports),times


if __name__=="__main__":
    result,clock = run()
    with Path(sys.argv[1]).open("x") as handle:
        print(json.dumps(clock,indent=2,sort_keys=True),file=handle)
    print(json.dumps(result,indent=2,sort_keys=True))
