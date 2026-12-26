"""Freeze a rational ceiling over all candidate positions alongside feasible witnesses."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from ..student_order_pooled import freeze as before
from . import solver as s

check, m = s.check, s.m
HERE = Path(__file__).parent
FILES = ("PLAN.md","solver.py","train.py","../student_order_pooled/lock.json",
         "../student_order_pooled/seed.txt","../student_order_pooled/replay.py",
         "../student_order_pooled/results.json","../student_order_trees/frontier.py",
         "../student_order_pooled/witness.py","../student_leaf/solver.py")


def build(saved=None):
    labels = m.inventory()[1]
    bank = {} if saved is None else saved["bank"]
    table = s.quotes(labels,bank,saved is None)
    prior = json.loads((before.HERE/"lock.json").read_bytes())["proof"]
    certs,groups = {}, {}
    for key,counts,cue in s.contexts():
        certs[key] = item = s.bind(table,counts,cue)
        unique = sum(counts)==1
        old = prior["clear"][key] if unique else prior["policies"][s.old.MAIN][key]
        gain = F(item["lower"])-F(old["lower"])
        groups.setdefault("single" if unique else "multiple",[]).append(gain)
    comparison = {k:dict(count=len(v),strict=sum(x>0 for x in v),losses=sum(x<0 for x in v),
                          min=str(min(v)),max=str(max(v))) for k,v in groups.items()}
    row = table[s.identifier(0,1,True,s.TOP)]
    t,u = [m.b.private.decode(row[k],3,labels[0]) for k in ("policy","default")]
    x = F(row["x"])
    shown = s.old.w.construct({t:x,u:1-x},F(1))
    check(F(shown["achieved"])>s.LIMIT)
    check(len(certs)==170 and len(table)==150)
    result = dict(certificates=certs,quotes=table,bank=bank,comparison=comparison,
                  revealed=shown,sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    check(saved is None or saved==result)
    return result


if __name__ == "__main__":
    print(json.dumps(build(),sort_keys=True,separators=(",",":")))
