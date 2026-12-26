from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_setupcost.run import HERE as BASIS,BASIS as FSM,PRIOR as UNIFORM,lock as prior_lock
from ..direct_flight_setupcost.prefix import expected,risk,cutoff,value,GRID
from ..direct_flight_setupcost.opening import trial
from ..direct_flight_uniform.run import strict,save
from ..direct_flight_uniform.solve import mix
from .game import BOUND,WEIGHTS,design,rates
from .policy import open_loop


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","game.py","policy.py","test_margin.py",
         "../direct_flight_setupcost/source.json","../direct_flight_setupcost/results.json",
         "../direct_flight_setupcost/run.py","../direct_flight_setupcost/prefix.py",
         "../direct_flight_setupcost/opening.py","../direct_flight_fsm/results.json",
         "../direct_flight_uniform/results.json","../direct_flight_uniform/solve.py",
         "../direct_flight_uniform/run.py","../direct_flight_obscured/tree.py",
         "../direct_flight/simulator.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def menus(wire,reverse):
    base = wire["measured"]["plain-1"]["wire"]
    counts = {}
    with ThreadPoolExecutor(max_workers=1) as pool:
        for d in ((4,3,2) if reverse else (2,3,4)):
            for index in range(d):
                for balance in (10,30):
                    sent,choice,_,_ = trial(pool,71,"public",d,index,balance)
                    check(sent==base and choice==(index,int(balance>=11)),"public choice")
            counts[d] = 2*d
    return dict(choices=counts,wire=base)


def prior(archive,core,banks,active):
    comparison = {}
    for origin,entries in archive["tables"].items():
        row = comparison[origin] = {}
        for key,goals in entries.items():
            net,reg = [],[]
            for token,profile in active.items():
                net.append(F(goals[token]["warm"]["minimum"]))
                match = core["tables"][origin]["transfer"][key]["targets"][token]
                reg.append(F(match["delta"]))
            floor = min(net+reg)
            cold = banks["tables"][origin][key]["bank"]["cold"]
            row[key] = dict(full=min(net),regret_gain=min(reg),joint=floor,cold=cold,
                            amortized=strict(cold,floor))
    return comparison


def tariff(g,cold,n):
    out = {}
    # Public choices, explicit selector, explicit per-deployment fields.
    for name,extra in (("approved",0),("two_names",2),("field",2*n),("amount",4*n+2),
                       ("amount_every",6*n)):
        slope = g-extra
        out[name] = dict(warm=slope,cold=slope-cold,uses=strict(cold,slope),
                         writes=strict(cold+16,slope),rotate=strict(n*cold,slope),
                         rotate_writes=strict(n*(cold+16),slope))
    return out


def assess(q,codes,cold,sunk):
    n = q[0]
    common,ref,offset = rates(q)
    regret,gains,asks = mix(q[:4],False,codes,WEIGHTS)
    prefix = expected(q,False,codes,WEIGHTS)
    net = tuple(z[-1] for z in prefix)
    check(net==tuple(common+v for v in gains),"wealth")
    joint = tuple(min(a,ref-r) for a,r in zip(net,regret,strict=True))
    shifted = [tuple(v+penalty-common for v in row) for penalty,row in zip(offset,prefix,strict=True)]
    check(joint==tuple(row[-1] for row in shifted),"shift")
    finance = risk(prefix,sunk)
    shared = min(row[-1]/(row[-1]+sunk-row[0]) if row[-1]>0 else F(0) for row in shifted)
    risk_joint = dict(shared=shared,independent=min(cutoff(row,sunk) for row in shifted),
                      grid={str(u):min(value(row,sunk,u) for row in shifted) for u in GRID})
    objectives = dict(full=min(net),regret_gain=ref-max(regret),joint=min(joint))
    return dict(common=common,fixed=ref,regrets=regret,full=net,asks=asks,joint=joint,goals=objectives,
                finance=finance,joint_risk=risk_joint,
                charges={name:tariff(g,cold,n) for name,g in objectives.items()})


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    archive,banks,core = [json.loads((d/"results.json").read_bytes()) for d in (BASIS,FSM,UNIFORM)]
    check(archive["source"]==prior_lock() and archive["prior"]==digest(banks)
          and banks["prior"]==digest(core),"archive")
    reverse = order=="1"
    profiles = {k:tuple(v["terms"]) for k,v in core["tables"].items()}
    active = {k:q for k,q in profiles.items() if q[2]}
    check(len(active)==4 and (1,1,1,15,24) in active.values(),"four targets")
    search,codes = design(tuple(sorted(active.values(),reverse=reverse)),reverse)
    rows = {k:assess(profiles[k],codes,search["cold"],archive["wire"]["sunk"])
            for k in sorted(profiles,reverse=reverse)}
    goal = min(rows[t]["goals"]["joint"] for t in active)
    check(goal==search["margin"]<=BOUND,"upper")
    controls = prior(archive,core,banks,active)
    check(max(item["joint"] for group in controls.values() for item in group.values())<=BOUND,
          "source ceiling")
    full = min(rows[t]["goals"]["full"] for t in active)
    return save(dict(source=source,prior=digest(archive),index=archive["index"],design=search,
                     menus=menus(archive["wire"],reverse),ignores_feedback=open_loop(search["chosen"]),
                     upper=BOUND,targets=rows,controls=controls,common_margin=goal,common_full=full))


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
