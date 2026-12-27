"""Three 8-label shards, one teacher per shard. No information from the held-out side."""
from fractions import Fraction as F
from itertools import product

from ..student_teacher_crossturn import cell

TEACHERS = cell.NAMES
ARM = tuple("".join(map(str,index)) for index in product(range(3),repeat=3))
SINGLE = ("000","111","222")
CYCLE = ("012","120","201")
GROUPS = {name:(key,) for name,key in zip(TEACHERS,SINGLE,strict=True)}
GROUPS.update({label:tuple(k for k in ARM if len(set(k))==n)
               for n,label in enumerate(("one","two","three"),1)})
GROUPS.update(cycle=CYCLE,reply=("reply",),rule=("rule",),uniform=("uniform",))
BASELINES = tuple(list(GROUPS)[-3:])
RATES = (1,4,9)
VERSIONS = ("raw","balanced")
check = cell.require


def parts(lessons):
    check(len(lessons)==24)
    out = []
    for i in range(3):
        shards = lessons[i::3]
        out.append([cell.WIRE.pack(*cell.cell(row[t] for row in shards)).hex() for t in range(3)])
    pools = rebuild(out)
    for k,aggregate in pools.items():
        central = cell.cell(v[int(k[n%3])] for n,v in enumerate(lessons))
        check(central==aggregate)
    return out


def rebuild(packets):
    shards = [[cell.WIRE.unpack(bytes.fromhex(p)) for p in worker] for worker in packets]
    check(len(shards)==3 and all(len(row)==3 and all(sum(x)==8 for x in row) for row in shards))
    return {k:cell.merge([shards[i][int(t)] for i,t in enumerate(k)]) for k in ARM}


def correct(p,prior):
    ratios = [x/y for x,y in zip(p,prior,strict=True)]
    return tuple(z/sum(ratios) for z in ratios)


def choices(table,x):
    old = cell.predict(table,x)
    return old,correct(old,cell.predict(table,x,True))


def rules(x):
    return {"reply":cell.rule(0),"rule":cell.rule(int(x<12)),"uniform":(F(1,3),)*3}


def decide(prob):
    # The alert is for review only. No service action is issued.
    check(sum(prob)==1 and min(prob)>0)
    label = prob.index(max(prob))
    warnings = tuple(int(prob[2]*(1+r)>=1) for r in RATES)
    return label,warnings


def matrix(payload):
    tables = rebuild(payload)
    cards = []
    for x in range(30):
        values = {key:choices(table,x) for key,table in tables.items()}
        values.update({k:(p,p) for k,p in rules(x).items()})
        cards.append({k:tuple((p,*decide(p)) for p in variants) for k,variants in values.items()})
    return cards


def cohorts():
    return {"airline":["retail-%02d"%i for i in range(13)],"retail":["airline-00"]}
