from hashlib import sha256
from fractions import Fraction as F
from pathlib import Path
import json
import sys
from ..direct_flight.simulator import check,digest,encode
from ..direct_flight_regret.run import HERE as SOURCE,lock as source_lock,DATA,receipt_lock,ROLES,KEYS
from ..direct_flight_regret.game import LAWS,scenarios,dot
from ..direct_flight_regret.eval import save,evaluate
from ..direct_flight_regret.wire import receive,confirm
from .phase import analyze

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","phase.py","test_phase.py",
         "../direct_flight_availability/results.json","../direct_flight_regret/results.json",
         "../direct_flight_regret/source.json","../direct_flight_regret/eval.py",
         "../direct_flight_regret/game.py","../direct_flight_regret/wire.py",
         "../direct_flight_regret/run.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def process(rows,clock,cut,prior,where):
    support = prior["certificate"]["support"]
    p = F(support[0]["probability"])
    check(0<p<=1 and len(support)==1+(p!=1),"two routes at most")
    tables,cost = [],[]
    for i,item in enumerate(support):
        payload = bytes.fromhex(item["route"])
        route,receipt = receive(payload,clock,i+1)
        confirm(i+1,receipt)
        cost.append(len(payload)+len(receipt))
        tables.append(set(route))
    count = len(tables)
    if count==1:
        tables.append(tables[0])
    paths = []
    for tape in rows:
        worlds = list(scenarios(tape,cut))
        paths.append([evaluate(worlds,r,clock)[0] for r in tables])
    reference = prior[where]["double"][0]
    details = []
    for i,law in enumerate(LAWS):
        outcome = analyze([(x[i],y[i]) for x,y in paths],p,F(reference[i]))
        expected = outcome["measures"][0][0]
        check(expected==F(prior[where]["robust"][0][i]),"prior expected")
        details.append(outcome)
    n = len(rows)
    notice = 2*(count>1)
    selected = dot(cost,[F(t["probability"]) for t in support])
    # A selected-only transfer identifies its own route and needs no extra index.
    accounting = dict(rows=n,notice=[n*notice,notice,notice,0],
                      dedicated=[9*n*notice,9*notice,9*notice,0],
                      resync=sum(cost)+notice,reset_echo=2*n,selected=selected,bank=sum(cost))
    return save(dict(laws=details,ref=reference,cost=accounting))


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data,prior = [json.loads((d/"results.json").read_bytes()) for d in (DATA,SOURCE)]
    check(data["source"]==receipt_lock() and prior["source"]==source_lock(),"archives")
    out = dict(source=source,prior=digest(prior),laws=LAWS,
               modes=["private","common","phase","zero"],
               moments=["mean","variance","min","max","less_than_filter"])
    for role in (ROLES if order=="0" else ROLES[::-1]):
        for key in (KEYS if order=="0" else KEYS[::-1]):
            old,*fresh = [p["methods"][key]["rows"] for p in data[role]["observed"]["panels"]]
            check(len(fresh)==16,"same tested order")
            for clock,view in ((False,"sizes"),(True,"clock")):
                dest = out.setdefault(role,{}).setdefault(key,{})[view] = {}
                for cut in (12,15):
                    previous = prior[role][key][view][str(cut)]
                    dest[str(cut)] = {part:process(rows,clock,cut,previous,part)
                                      for rows,part in ((fresh,"fit"),([old],"old"))}
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
