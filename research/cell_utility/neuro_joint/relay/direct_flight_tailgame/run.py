from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_jointfloor.run import HERE as BASIS,UNIFORM,lock as prior_lock
from ..direct_flight_uniform.run import strict,save
from ..direct_flight_uniform.solve import mix
from ..direct_flight_fsm.run import compact,payoff
from ..direct_flight_uniform.tree import make
from ..direct_flight_margin.codec import width
from ..direct_flight_obscured.matrix import dot
from .solver import OFFSET,cost,best,solve
from .feedback import blind_equivalent,diagnostics


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","solver.py","feedback.py","test_value.py",
         "../direct_flight_jointfloor/source.json","../direct_flight_jointfloor/results.json",
         "../direct_flight_jointfloor/run.py","../direct_flight_jointfloor/game.py",
         "../direct_flight_jointfloor/policy.py","../direct_flight_uniform/results.json",
         "../direct_flight_uniform/solve.py","../direct_flight_uniform/tree.py",
         "../direct_flight_uniform/integer.py","../direct_flight_fsm/run.py",
         "../direct_flight_fsm/wire.py","../direct_flight_fsm/automaton.py",
         "../direct_flight_margin/codec.py","../direct_flight_obscured/matrix.py",
         "../direct_flight_obscured/tree.py","../direct_flight/simulator.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def charge(entry,n):
    bank = entry["bank"]
    b,s = len(bank["roots"]),bank["states"]
    check(b<=255,"selector")
    initial = 2*(width(b)-1)
    move = initial+2*(n-1)*(width(s)-1)
    cold = bank["cold"]
    gain = entry["lower"]
    return dict(cold=cold,standalone=cold+16,initial_choices=2*b,rotating_choices=2*s,
                extra=initial,moving=move,selector=2,own_selector=18,
                uses=strict(cold,gain,initial),uses_selector=strict(cold,gain,2),
                uses_moving=strict(cold,gain,move))


def report(active,all_targets,adaptive):
    item = solve(active,adaptive)
    h = max(q[2] for q in active)
    policies = tuple(int(x,16) for x in item["codes"])
    bank,bits = compact(h,False,policies)
    weights = item["weights"]
    q,substitute,shares = blind_equivalent(bits,weights,h)
    detail = {}
    for name,profile in all_targets.items():
        arg = profile[:4]
        actual = mix(arg,False,bits,weights)
        check(actual==mix(arg,False,policies,weights),"bank replay")
        fake = mix(arg,False,substitute,shares)
        if not adaptive:
            check(actual==fake,"fixed schedules ignore replies")
        detail[name] = diagnostics(profile,actual,fake,q)
    present = [detail[k] for k,p in all_targets.items() if p in active]
    check(min(a["real_joint"] for a in present)==item["lower"],"realization")
    item.update(bank=bank,targets=detail,substitute=q,
                fake_floor=min(a["synthetic_joint"] for a in present))
    item["charges"] = charge(item,max(p[0] for p in active))
    return item


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    previous,archive = [json.loads((d/"results.json").read_bytes()) for d in (BASIS,UNIFORM)]
    check(previous["source"]==prior_lock(),"reference")
    targets = {key:tuple(row["terms"]) for key,row in archive["tables"].items()}
    active = tuple(sorted(q for q in targets.values() if q[2] in (5,6)))
    check(len(active)==2,"long profiles")
    items = {}
    for name in (("adaptive","blind") if order=="1" else ("blind","adaptive")):
        items[name] = report(active,targets,name=="adaptive")
    a,b = items["adaptive"],items["blind"]
    check(a["upper"]>=b["lower"] and a["fake_floor"]<=b["upper"],"nested information")
    old = min(F(previous["targets"][key]["goals"]["joint"]) for key,q in targets.items() if q in active)
    dual = b["law"]
    oracle = best(active,[make(q[:4],False) for q in active],dual)
    at_blind_prior = OFFSET-dot(cost(active,oracle),dual)
    check(at_blind_prior>=a["lower"],"response bound")
    increase = a["lower"]-b["upper"]
    setup = a["charges"]["cold"]-b["charges"]["cold"]
    return save(dict(source=source,prior=digest(previous),index=archive["index"],active=active,
                     prices=items,old=old,dual_response=at_blind_prior,
                     increase=increase,ceiling=a["upper"]-b["lower"],cost=setup,
                     strict_reuse=payoff(setup,increase),
                     rotate=payoff(setup,increase-a["charges"]["moving"]+b["charges"]["moving"])))


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
