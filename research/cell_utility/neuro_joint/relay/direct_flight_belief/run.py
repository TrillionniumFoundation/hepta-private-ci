"""Offline exact policy audit over previously released receipt rows."""
from hashlib import sha256
from pathlib import Path
from fractions import Fraction as F
import json
import sys
from ..direct_flight.simulator import check,digest,encode
from ..direct_flight_availability.run import HERE as DATA,lock as receipt_lock
from ..direct_flight_availability.agent import proof
from .tree import LAWS,FIELDS,UNIT,assess

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","tree.py","test_tree.py",
         "../direct_flight_availability/source.json","../direct_flight_availability/results.json",
         "../direct_flight_availability/agent.py","../direct_flight_availability/run.py",
         "../direct_flight_desk/wire.py","../direct_flight/simulator.py")
CONDITIONS = tuple((v,v) for v in LAWS)+(("persistent","load"),("load","persistent"))
SPLITS = ("fit","held","old")
ROLES = ("original","exchanged")
KEYS = ("matched","local","gate")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def pack(trials):
    out = {}
    for key in trials[0]:
        values = [F(sum(col),UNIT) for col in zip(*(x[key] for x in trials),strict=True)]
        out[key] = [int(v) if v.denominator==1 else str(v) for v in values]
    return out


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data = json.loads((DATA/"results.json").read_bytes())
    check(data["source"]==receipt_lock(),"receipts")
    result = dict(source=source,input=digest(data),fields=FIELDS,
                  controls=["oracle","double","double_asks"])
    for role in ROLES:
        panels = data[role]["observed"]["panels"]
        check(len(panels)==17,"placements")
        for key in KEYS:
            lines = [p["methods"][key] for p in panels]
            for item in lines:
                check(item["proof"]==proof(item["rows"]),"receipt check")
            old = [lines[0]["rows"]]
            rows = [x["rows"] for x in lines[1:]]
            if order=="1":
                rows.reverse()
            for clock,label in ((False,"sizes"),(True,"clock")):
                dest = result.setdefault(role,{}).setdefault(key,{})[label] = {}
                for law,truth in CONDITIONS:
                    fitted = [assess(rows,rows,law,truth,clock,law==truth)]
                    reference = [assess(rows,old,law,truth,clock)]
                    held = [assess(rows[:j]+rows[j+1:],[target],law,truth,clock)
                            for j,target in enumerate(rows)]
                    dest[law+"/"+truth] = dict(fit=pack(fitted),held=pack(held),old=pack(reference))
    return result


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
