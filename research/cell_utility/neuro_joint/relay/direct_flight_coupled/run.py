from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_availability.run import HERE as DATA,lock as receipt_lock
from ..direct_flight_duplex.run import HERE as LINK,lock as wire_lock
from .loss import (reduce_rows,counterfactual,portfolio,shapes,
                   subtract,value,LAWS,POLICIES,FIELDS,POINTS)

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","loss.py","test_loss.py",
         "../direct_flight_availability/source.json","../direct_flight_availability/results.json",
         "../direct_flight_availability/run.py","../direct_flight_duplex/source.json",
         "../direct_flight_duplex/run.py","../direct_flight_duplex/stream.py",
         "../direct_flight/simulator.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def solve(tapes,reverse):
    out = {}
    for law in LAWS:
        baseline = {}
        cases = out[law] = {}
        for mode in POLICIES:
            for follow in (False,True):
                label = mode+("_continue" if follow else "_stop")
                raw = counterfactual(tapes,law,mode,follow,reverse)
                net,saved,spent,asks,fails,denied,repeated = raw
                check(all(x==a-b-2*len(tapes)*c for x,a,b,c in
                          zip(net,saved,spent,[1,4,6,4,1],strict=True)),"bill")
                if mode=="single":
                    baseline[follow] = net
                entry = dict(coeff=raw,sign=shapes(net),compare=shapes(subtract(net,baseline[follow])),
                             stop=shapes(subtract(net,baseline[False])),
                             grid=[str(value(net,p)) for p in POINTS])
                if law=="session":
                    test = portfolio(tapes,mode,follow)
                    check(all(value(net,p)==value(test["common"],p) for p in POINTS),"distribution")
                    entry["risk"] = test
                cases[label] = entry
                if follow:
                    entry["continuation"] = shapes(subtract(net,cases[mode+"_stop"]["coeff"][0]))
    used = [t for t in tapes if t]
    first = sum(t[0][1] for t in used)
    second = sum(t[1][1] for t in used if len(t)>1)
    h = sum(len(t)>1 for t in used)
    premium = str(F(10*len(used),first)) if first else None
    return dict(summary=[len(tapes),len(used),h,first,second],marginal=premium,laws=out)


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data = json.loads((DATA/"results.json").read_bytes())
    check(data["source"]==receipt_lock() and wire_lock()==json.loads((LINK/"source.json").read_bytes()),"sources")
    out = dict(fields=FIELDS,source=source,archive=digest(data),points=[str(x) for x in POINTS])
    reverse = order=="1"
    for role in (("exchanged","original") if reverse else ("original","exchanged")):
        for key in ("matched","local","gate"):
            old,*fresh = [reduce_rows(p["methods"][key]["rows"]) for p in data[role]["observed"]["panels"]]
            check(len(fresh)==16,"same placements")
            out.setdefault(role,{})[key] = dict(
                old=solve([old],reverse),shuffled=solve(fresh[::-1] if reverse else fresh,reverse))
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
