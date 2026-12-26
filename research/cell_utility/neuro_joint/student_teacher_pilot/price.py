"""Scenario costs using the earlier, measured width-one 48-process exchange and selection baseline."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json

HERE=Path(__file__).parent
FILES=("selection.json","drift.json","price.py","../student_teacher_decide/runtime.json",
       "../student_teacher_decide/results.json","../student_teacher_alphabet/transport_runtime.json",
       "../student_teacher_confirm/runtime.json","../student_teacher_confirm/results.json")


def check(condition):
    if not condition:
        raise ArithmeticError("pilot billing mismatch")


def run():
    digest={f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES}
    raw,pressure,gate,setup,network,phases,historical=[
        json.loads((HERE/f).read_bytes()) for f in FILES if f.endswith(".json")]
    check(pressure["files"]["selection.json"]==digest["selection.json"])
    q=raw["scale"]
    count=setup["devices"]
    record=network["4"]
    trial=record["batches"]["1"]
    decision=gate["lookup"]["5_hidden"]
    lookup=Q(decision["cpu"],10**9*count)
    send=Q(trial["children"]+trial["cpu"]+record["encode"]["cpu"],10**9*count)
    check(count==7168*48 and historical["runtime"]==digest["../student_teacher_confirm/runtime.json"])
    active=phases["phases"]
    choice=Q(active["four"]["cpu"]-active["local"]["cpu"],10**9*6144*48)
    check(min(send,lookup,choice)>0)
    results={}
    for policy,method in (("adaptive",raw["adaptive"]["selected"]),("fixed",raw["fixed"]["best"])):
        ledger={}
        for name,values in method["states"].items():
            def per(label):
                return Q(values[label][1],q*64)
            amount=per("sent")*send+per("pilot")*lookup+per("active")*choice
            wire=per("sent")*Q(145,48)
            entry=dict(cpu=str(amount),wire=str(wire))
            if name=="hidden":
                score=Q(pressure["stress"][policy]["scaled_existing_lower"])
                entry.update(crossing_wire=str(score/wire),crossing_cpu=str(score/amount))
            ledger[name]=entry
        results[policy]=ledger
    return dict(files=digest,tree=str(send),decision=str(lookup),extra_choice=str(choice),ledger=results)


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
