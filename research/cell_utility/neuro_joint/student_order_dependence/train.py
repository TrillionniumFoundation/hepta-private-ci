"""Recompute finite certificates with unrestricted selection and terminal dependence."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from ..student_order_trees import train as previous
from . import coupling as c

s, m, check = c.s, c.m, c.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","coupling.py","train.py","../student_order_trees/solver.py",
         "../student_order_trees/frontier.py","../student_order_trees/train.py",
         "../student_order_trees/lock.json","../student_order_trees/live.py",
         "../student_order_trees/results.json","../student_order_mix/lock.json")
MAIN = "preselection"


def build(saved=None):
    old = json.loads((previous.HERE/"lock.json").read_bytes())
    prior = json.loads((HERE/"../student_order_mix/lock.json").read_bytes())["certificates"]
    menus, info = c.f.frontiers(old["bank"])
    check(info == old["frontiers"])
    converted = c.convert(menus)
    bank = {} if saved is None else saved["bank"]
    full = c.original(bank, saved is None)
    certs, scores, losses = {}, {}, []
    peak = F(-1)
    for counts, cue in m.contexts():
        k = m.code(counts,cue)
        program = s.build(counts,cue,converted)
        certs[k] = s.proof(program,None if saved is None else saved["certificates"][k])
        prev = old["certificates"][k]
        loss = F(prev["lower"])-F(certs[k]["lower"])
        check(loss>=0)
        losses.append(loss)
        rows = {}
        for name,item in (("joint",prev),(MAIN,certs[k])):
            risks = {int(i):c.aggregate(converted,row,cue,int(i)) for i,row in item["mix"].items()}
            value,case = c.worst(counts,risks)
            rows[name] = str(value)
            if name==MAIN:
                check(rows[name]==item["worst"] and value<=m.s.LIMIT)
            elif value>peak:
                peak, at, example = value,k,case
        for arm,x in m.route(counts,cue,prior).items():
            table = {i:tuple(x[i]*u for u in full[i,cue]) for i in range(3)}
            rows[arm] = str(c.worst(counts,table)[0])
        scores[k] = rows
    witness = c.witness(at,example,menus,old,[] if saved is None else saved["witness"]["bank"],saved is None)
    check(F(witness["worst"])==peak and peak>m.s.LIMIT)
    stats = {}
    for arm in (*m.ARMS,"joint",MAIN):
        values = [F(row[arm]) for row in scores.values()]
        stats[arm] = dict(violations=sum(x>m.s.LIMIT for x in values),worst=str(max(values)))
    summary = dict(count=len(scores), comparisons=stats, losses=sum(x>0 for x in losses),
                   max_loss=str(max(losses)), universal=str(m.s.LIMIT/F(stats["full"]["worst"])))
    check(F(summary["universal"])==F(1,2))
    result = dict(summary=summary, certificates=certs, bank=bank, witness=witness,
                  pooled=c.pooled_example(), risks=scores, frontiers=info,
                  sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    check(saved is None or saved==result)
    return result


if __name__ == "__main__":
    print(json.dumps(build(),sort_keys=True,separators=(",",":")))
