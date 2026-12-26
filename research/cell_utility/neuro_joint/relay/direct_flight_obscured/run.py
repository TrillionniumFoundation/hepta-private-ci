from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_renew.run import HERE as BASIS,lock as prior_lock,DATA,receipt_lock,reduce_rows,save
from .tree import alternatives
from .game import solve,transfer


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","tree.py","game.py","matrix.py","test_game.py",
         "../direct_flight_availability/source.json","../direct_flight_availability/results.json",
         "../direct_flight_availability/run.py","../direct_flight_renew/source.json",
         "../direct_flight_renew/results.json","../direct_flight_renew/run.py",
         "../direct_flight_coupled/loss.py","../direct_flight/simulator.py")
KEYS = ("matched","gate","local")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def reference(prior,token):
    return {k:F(r["maximum"]) for k,r in prior["tables"][token]["methods"].items()}


def compare(prices,prior,controls,reverse):
    rows = {}
    for key in (KEYS[::-1] if reverse else KEYS):
        y = prices[key]
        check(len(y)<=6 and all(12<=v<=15 for v in y),"ordered savings")
        top,low = [solve(y,clock) for clock in (False,True)]
        same,back = [reference(prior,t) for t in controls[key]]
        check(top["lower"]<=min(same.values()) and low["lower"]<=top["upper"],"envelope")
        transferred = {}
        for other in KEYS:
            q = prices[other]
            for flip in (False,True):
                bill = transfer(top,len(y),q[::-1] if flip else q)
                bound = reference(prior,controls[other][int(flip)])
                if key==other and not flip:
                    check(bill==top["reference"],"original decision replay")
                transferred[other+("_reverse" if flip else "")] = dict(
                    worst=bill["worst"],best_control=min(bound.values()),vs_latch=bound["latch"]-bill["worst"])
        rows[key] = save(dict(slots=len(y),issued=prices[key],hidden=top,revealed=low,
                              laws=alternatives(len(y)),controls=same,back=back,transfer=transferred))
    return rows


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    archive,old = [json.loads((d/"results.json").read_bytes()) for d in (DATA,BASIS)]
    check(archive["source"]==receipt_lock() and old["source"]==prior_lock(),"archive")
    out = dict(source=source,prior=digest(old),tables={})
    rev = order=="1"
    for role in (("exchanged","original") if rev else ("original","exchanged")):
        index = out[role] = {}
        panels = archive[role]["observed"]["panels"]
        for name,tapes in (("old",panels[:1]),("fresh",panels[1:])):
            controls = {}
            prices = {}
            for key in KEYS:
                controls[key] = old[role][key][name]["1"]
                paid = [reduce_rows(p["methods"][key]["rows"]) for p in tapes]
                prices[key] = tuple(t[1][1] for t in paid if len(t)>1)
            records = compare(prices,old,controls,rev)
            index[name] = {}
            for key,value in records.items():
                token = digest(value)
                out["tables"][token] = value
                index[name][key] = token
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
