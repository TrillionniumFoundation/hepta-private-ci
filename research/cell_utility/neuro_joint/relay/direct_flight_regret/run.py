from hashlib import sha256
from pathlib import Path
import json
import sys
from ..direct_flight.simulator import check,digest,encode
from ..direct_flight_belief.run import HERE as BASE,DATA,ROLES,KEYS,lock as prior_lock,receipt_lock
from .game import LAWS
from .eval import audit,combine,save,FIELDS,SYNC


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","game.py","wire.py","test_game.py","eval.py",
         "../direct_flight_availability/results.json","../direct_flight_belief/source.json",
         "../direct_flight_belief/results.json","../direct_flight_belief/run.py",
         "../direct_flight_belief/tree.py","../direct_flight/simulator.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data,prior = [json.loads((d/"results.json").read_bytes()) for d in (DATA,BASE)]
    check(data["source"]==receipt_lock() and prior["source"]==prior_lock()
          and prior["input"]==digest(data),"inputs")
    out = dict(source=source,prior=digest(prior),fields=FIELDS,sync=SYNC,laws=LAWS)
    for role in ROLES:
        panels = data[role]["observed"]["panels"]
        for key in KEYS:
            old,*fresh = [p["methods"][key]["rows"] for p in panels]
            if order=="1":
                fresh.reverse()
            for clock,view in ((False,"sizes"),(True,"clock")):
                dest = out.setdefault(role,{}).setdefault(key,{})[view] = {}
                for cut in (12,15):
                    full,certificate = audit(fresh,fresh,clock,cut,0,True)
                    if cut==12:
                        for i,name in enumerate(LAWS):
                            reference = prior[role][key][view][name+"/"+name]["fit"]["best"][0]
                            check(str(certificate["opt"][i])==str(reference),"previous optimum")
                    reference = audit(fresh,[old],clock,cut,1)
                    held = [audit(fresh[:j]+fresh[j+1:],[x],clock,cut,j+2)
                            for j,x in enumerate(fresh)]
                    dest[str(cut)] = save(dict(certificate=certificate,fit=full,
                                                old=reference,held=combine(held)))
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
