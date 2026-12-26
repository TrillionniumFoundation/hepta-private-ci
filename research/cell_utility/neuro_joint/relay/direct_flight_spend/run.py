from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_uniform.run import save
from ..direct_flight_uniform.solve import mix
from ..direct_flight_fsm.run import compact,payoff
from ..direct_flight_jointfloor.game import rates
from ..direct_flight_tailgame.run import HERE as BASIS,UNIFORM,lock as prior_lock,charge
from .solve import solve


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","master.py","priced.py","solve.py","test_price.py",
         "../direct_flight_tailgame/source.json","../direct_flight_tailgame/results.json",
         "../direct_flight_tailgame/run.py","../direct_flight_tailgame/solver.py",
         "../direct_flight_uniform/solve.py","../direct_flight_uniform/tree.py",
         "../direct_flight_uniform/integer.py","../direct_flight_uniform/results.json",
         "../direct_flight_jointfloor/game.py","../direct_flight_obscured/matrix.py",
         "../direct_flight_fsm/run.py","../direct_flight/simulator.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def margins(profiles,codes,weights,blind):
    out = {}
    for name,q in profiles.items():
        regret,income,attempts = mix(q[:4],False,codes,weights)
        x = blind["targets"][name]
        diff = [v-F(w) for v,w in zip(attempts,x["real_attempts"],strict=True)]
        common,ref,_ = rates(q)
        out[name] = dict(minimum=common+min(income),regret=max(regret),
                         joint=min(common+min(income),ref-max(regret)),
                         high=max(diff),low=min(diff),lower_count=sum(v<0 for v in diff),
                         added=sum(v>0 for v in diff),attempts=attempts,net=income)
        for idx in (0,-1):
            slope = F(q[3]*(1+int(idx<0)),2*q[2])-11 if q[2] else 0
            check(income[idx]-F(x["real_net"][idx])==slope*diff[idx],"stationary revenue")
    return out


def constrained(active,profiles,blind,eq):
    result = solve(active,blind,eq)
    codes = tuple(int(x,16) for x in result["codes"])
    bank,received = compact(6,False,codes)
    result["bank"] = bank
    targets = margins(profiles,received,result["weights"],blind)
    result["targets"] = targets
    check(result["lower"]==min(targets[k]["joint"] for k,p in profiles.items() if p in active),
          "full bank")
    for k,v in targets.items():
        check(v["added"]==0 and (not eq or v["lower_count"]==0),"all targets")
    prices = charge(result,16)
    setup = prices["cold"]-blind["charges"]["cold"]
    gain = result["lower"]-F(blind["upper"])
    result.update(charges=prices,extra_cold=setup,gain=gain,span=payoff(setup,gain),
                  price_columns=sum(p!=0 for p in result["price"]))
    return result


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    archive,profiles = [json.loads((d/"results.json").read_bytes()) for d in (BASIS,UNIFORM)]
    check(archive["source"]==prior_lock(),"reference")
    active = tuple(tuple(q) for q in archive["active"])
    targets = {name:tuple(v["terms"]) for name,v in profiles["tables"].items()}
    prior = archive["prices"]
    blind = prior["blind"]
    unconstrained = {}
    for name,entry in prior.items():
        codes = tuple(int(v,16) for v in entry["codes"])
        unconstrained[name] = margins(targets,codes,tuple(map(F,entry["weights"])),blind)
    result = {}
    for eq in ((0,1) if order=="0" else (1,0)):
        result["equal" if eq else "cap"] = constrained(active,targets,blind,bool(eq))
    check(F(blind["lower"])<=result["equal"]["lower"]<=result["cap"]["upper"]
          and result["cap"]["lower"]<=F(prior["adaptive"]["upper"]),"nested")
    return save(dict(source=source,prior=digest(archive),active=active,controls=unconstrained,
                     reference=blind["lower"],games=result))


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
