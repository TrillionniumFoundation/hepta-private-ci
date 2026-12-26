from hashlib import sha256
from pathlib import Path
import json
import sys
from ..direct_flight.simulator import check,digest,encode
from ..direct_flight_solvent.run import HERE as CASH,lock as cash_lock,DATA,SOURCE,PHASE,source_lock,receipt_lock,phase_lock,ROLES,KEYS,METHODS
from .circuit import evaluate,FIELDS

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","receipt.py","circuit.py","test_permit.py",
         "../direct_flight_availability/results.json","../direct_flight_phasebank/source.json",
         "../direct_flight_phasebank/results.json","../direct_flight_regret/results.json",
         "../direct_flight_solvent/funding.py","../direct_flight_solvent/wire.py","../direct_flight_solvent/run.py",
         "../direct_flight_solvent/source.json","../direct_flight_solvent/results.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data,prior,phase,cash = [json.loads((d/"results.json").read_bytes()) for d in (DATA,SOURCE,PHASE,CASH)]
    check(data["source"]==receipt_lock() and prior["source"]==source_lock()
          and phase["source"]==phase_lock() and phase["prior"]==digest(prior)
          and cash["source"]==cash_lock() and cash["phase"]==digest(phase),"archives")
    out = dict(source=source,previous=digest(cash),fields=FIELDS)
    for role in (ROLES if order=="0" else ROLES[::-1]):
        for key in (KEYS if order=="0" else KEYS[::-1]):
            old,*fresh = [p["methods"][key]["rows"] for p in data[role]["observed"]["panels"]]
            check(len(fresh)==16,"same assignments")
            for clock,view in ((False,"sizes"),(True,"clock")):
                ref = prior[role][key][view]["15"]
                observed = cash[role][key][view]
                out.setdefault(role,{}).setdefault(key,{})[view] = {
                    method:evaluate(fresh,old,ref,observed,clock,method) for method in METHODS}
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
