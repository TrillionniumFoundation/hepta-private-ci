from bisect import bisect_left
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_inherit.run import HERE as BASIS,lock as prior_lock,DATA,receipt_lock,reduce_rows,save
from ..direct_flight_margin.run import HERE as MARGIN,lock as margin_lock
from .policy import RULES,PERIODS,charges,lower,upper,chosen,metric,advance

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","policy.py","test_policy.py",
         "../direct_flight_availability/source.json","../direct_flight_availability/results.json",
         "../direct_flight_inherit/run.py","../direct_flight_inherit/source.json",
         "../direct_flight_inherit/results.json","../direct_flight_coupled/loss.py",
         "../direct_flight_margin/codec.py","../direct_flight_margin/source.json",
         "../direct_flight_margin/results.json","../direct_flight_margin/run.py","../direct_flight/simulator.py")
METRICS = ("purchases","increment","missed_persistent","regret","known_law_increment")
DELAY = ("hit","no_gate","opportunities_without_hit","deployments","candidates","eligible")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def turns(prices,indices,n,rule,reverse):
    points = {}
    iterator = range(n,-1,-1) if reverse else range(n+1)
    for boundary in iterator:
        cut = bisect_left(indices,boundary)
        a,waiting = metric(prices,rule,cut,False)
        b,_ = metric(prices,rule,cut,True)
        c = advance(waiting,indices[cut:],boundary)
        if rule in PERIODS and c[-1] is not None:
            check(1<=c[-1]<=rule,"reopening deadline")
        points[boundary] = a,b,c
    def worst(field):
        at = min(points,key=lambda i:(-points[i][field][3],i))
        return [at,*points[at][field]]
    rows = [points[i] for i in range(n+1)]
    # Uniform interior boundaries. Pool lag numerators and divide by
    # total hit probability, so no unobserved success becomes delay zero.
    inside = [row[2] for row in rows[1:-1]]
    recovery = None
    if inside:
        hit = sum(row[0] for row in inside)
        mass = [sum(row[j] for row in inside)/len(inside) for j in range(3)]
        lags = [sum(row[j]*row[0] for row in inside if row[0])/hit if hit else None
                for j in range(3,6)]
        recovery = mass+lags
    worst_up,worst_down = worst(0),worst(1)
    return dict(iid=rows[-1][0],persistent=rows[0][0],
                up=worst_up,down=worst_down,maximum=max(worst_up[4],worst_down[4]),
                recovery=recovery,all=digest(save(rows))),rows


def profile(panels,repeat,backward,reverse,base,detail):
    n = len(panels)*repeat
    path = (panels[::-1] if backward else panels)*repeat
    indices = tuple(j for j,tape in enumerate(path) if len(tape)==2)
    prices = tuple(t[1][1] for t in path if len(t)==2)
    check(len(prices)==base["eligible"] and all(12<=y<=15 for y in prices),"same input")
    bound = lower(len(prices))
    d = chosen(n)
    outcomes = {}
    full = {}
    for rule in (RULES[::-1] if reverse else RULES):
        summary,rows = turns(prices,indices,n,rule,reverse)
        check(summary["maximum"]>=bound[0],"common lower bound")
        outcomes[str(rule)] = summary
        if detail and rule in ("latch","edit",d,1):
            full[str(rule)] = rows
        if rule in ("latch","edit",1,"none"):
            reference = base["strategies"][{1:"always","none":"stop"}.get(rule,rule)]
            for law in ("iid","persistent"):
                check(summary[law][1]==F(reference[law]["net"][int(backward)]),"unchanged reference")
    best = min(PERIODS,key=lambda m:(outcomes[str(m)]["maximum"],m))
    return save(dict(deployments=n,eligible=len(indices),common=F(base["gate_net"])-2*n,
                     lower=bound,preset=d,upper=upper(n,d),best_hindsight=best,
                     methods=outcomes,detail=full))


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    base,archive,limits = [json.loads((x/"results.json").read_bytes()) for x in (BASIS,DATA,MARGIN)]
    check(base["source"]==prior_lock() and archive["source"]==receipt_lock() and
          limits["source"]==margin_lock() and limits["prior"]==digest(base),"fixed observations")
    out = dict(source=source,baseline=digest(base),limits=digest(limits),metrics=METRICS,delay=DELAY,
               bytes={str(d):charges(d) for d in PERIODS},tables={})
    reverse = order=="1"
    for role in (("exchanged","original") if reverse else ("original","exchanged")):
        for key in ("matched","local","gate"):
            old,*fresh = [reduce_rows(p["methods"][key]["rows"]) for p in archive[role]["observed"]["panels"]]
            group = out.setdefault(role,{})[key] = {}
            for name,panels in (("fresh",fresh),("old",[old])):
                index = group[name] = {}
                for copies in ((8,4,2,1) if reverse else (1,2,4,8)):
                    record = base["tables"][base[role][key][name][str(copies)]]
                    pair = []
                    for backward in (False,True):
                        detail = key=="matched" and role=="exchanged" and name=="fresh" and copies==1
                        item = profile(panels,copies,backward,reverse,record,detail)
                        token = digest(item)
                        out["tables"][token] = item
                        pair.append(token)
                    index[str(copies)] = pair
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
