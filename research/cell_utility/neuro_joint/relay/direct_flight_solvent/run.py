from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys
from ..direct_flight.simulator import check,digest,encode
from ..direct_flight_phasebank.run import HERE as PHASE,lock as phase_lock,SOURCE,DATA,source_lock,receipt_lock,ROLES,KEYS
from ..direct_flight_phasebank.phase import picks
from ..direct_flight_regret.wire import receive
from .funding import table,boundary,exercise,FIELDS
from .wire import WIDTH

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","funding.py","wire.py","test_cash.py",
         "../direct_flight_availability/results.json","../direct_flight_phasebank/run.py",
         "../direct_flight_phasebank/phase.py","../direct_flight_phasebank/source.json",
         "../direct_flight_phasebank/results.json","../direct_flight_regret/results.json",
         "../direct_flight_regret/source.json","../direct_flight_regret/game.py","../direct_flight_regret/wire.py")
LIMITS = (0,10,11,22,44,88,176)
METHODS = ("double","continue","phase")
EVENTS = ("failure","success","alternate")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def masks(rows,order,mode):
    count = 0
    out = []
    for i in order:
        value = 0
        for j in range(len(rows[i])):
            digit = count%2 if mode=="alternate" else int(mode=="success")
            value += digit<<j
            count += 1
        out.append(value)
    return out


def replay(rows,contract,clock,bank,layouts,detail):
    full = table(rows,clock,bank,contract)
    records = []
    subsidies = []
    for h,layout in enumerate(layouts):
        steady = boundary(full,rows,clock,bank,layout,contract,False)
        sharp = boundary(full,rows,clock,bank,layout,contract,True)
        check(steady[0]<=sharp[0],"relaxation")
        schedule = [bank[i] for i in layout]
        arms = {}
        for reverse in (0,1):
            order = list(range(len(rows)))
            if reverse:
                order.reverse()
            for mode in EVENTS:
                stream = masks(rows,order,mode)
                def act(credit):
                    return exercise(rows,order,stream,clock,schedule,contract,credit)
                financed = act(sharp[0])
                check(financed[2]==0,"funded")
                policy = []
                for capital in (*LIMITS,sharp[0]):
                    result = act(capital)
                    check(capital>=result[7]>=0,"floor")
                    check(capital>=11 or result[1]==0,"minimum")
                    if capital>=sharp[0]:
                        check(result[0]==financed[0] and not result[2],"complete")
                    policy.append([*result,result[0]-financed[0]])
                    subsidies.append(result[0]-financed[0])
                arms[mode+str(reverse)] = policy
        records.append(dict(fixed=steady,worst=sharp,arms=arms))
    summary = dict(proof=digest(records),count=len(records),
                   fixed=[item["fixed"][0] for item in records],
                   worst=[item["worst"][0] for item in records],
                   gap=[min(subsidies),max(subsidies)])
    if detail:
        summary["zero"] = records[0]["arms"]
        h = max(range(len(records)),key=lambda j:summary["worst"][j])
        summary["witness"] = [h,*records[h]["worst"]]
    return summary


def audit(fresh,old,ref,previous,clock,detail):
    support = ref["certificate"]["support"]
    p = F(support[0]["probability"])
    selected = [set(receive(bytes.fromhex(t["route"]),clock,i+1)[0]) for i,t in enumerate(support)]
    if len(selected)==1:
        selected.append(selected[0])
    check(len(selected)==2,"at most two policies")
    out = {}
    for policy in METHODS:
        bank = selected if policy=="phase" else [policy]*2
        cost = previous["fit"]["cost"]
        init = (cost["notice"][2],cost["dedicated"][2],cost["bank"]) if policy=="phase" else (0,0,0)
        out[policy] = dest = dict(initial=init)
        for contract in WIDTH:
            branch = {}
            for rows,label in ((fresh,"fit"),([old],"old")):
                options = tuple(picks(p if policy=="phase" else F(1),len(rows)))
                branch[label] = replay(rows,contract,clock,bank,options,detail and label=="fit")
            dest[contract] = branch
    return out


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data,prior,phase = [json.loads((d/"results.json").read_bytes()) for d in (DATA,SOURCE,PHASE)]
    check(data["source"]==receipt_lock() and prior["source"]==source_lock()
          and phase["source"]==phase_lock() and phase["prior"]==digest(prior),"archives")
    out = dict(source=source,phase=digest(phase),fields=FIELDS,limits=LIMITS)
    for role in (ROLES if order=="0" else ROLES[::-1]):
        for key in (KEYS if order=="0" else KEYS[::-1]):
            old,*fresh = [p["methods"][key]["rows"] for p in data[role]["observed"]["panels"]]
            check(len(fresh)==16,"same reset order")
            for clock,view in ((False,"sizes"),(True,"clock")):
                ref = prior[role][key][view]["15"]
                previous = phase[role][key][view]["15"]
                out.setdefault(role,{}).setdefault(key,{})[view] = audit(
                    fresh,old,ref,previous,clock,key=="matched" and clock)
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
