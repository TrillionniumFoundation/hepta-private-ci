from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_obscured.run import HERE as BASIS,lock as prior_lock,DATA,receipt_lock,reduce_rows,save
from ..direct_flight_obscured.tree import alternatives
from ..direct_flight_margin.codec import width,pack,receive,confirm
from .tree import setup
from .solve import solve,mix,installed,size,baseline


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","tree.py","integer.py","solve.py","test_uniform.py",
         "../direct_flight_availability/source.json","../direct_flight_availability/results.json",
         "../direct_flight_availability/run.py","../direct_flight_obscured/source.json",
         "../direct_flight_obscured/results.json","../direct_flight_obscured/run.py",
         "../direct_flight_obscured/tree.py","../direct_flight_obscured/matrix.py",
         "../direct_flight_renew/policy.py","../direct_flight_margin/codec.py",
         "../direct_flight_coupled/run.py","../direct_flight/simulator.py")
KEYS = ("matched","gate","local")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def strict(cold,improvement,expense=0):
    gap = improvement-expense
    return 1+cold//gap if gap>0 else None


def budget(profile,paid,solution,n,delta):
    p = setup(profile,paid)[0]
    frames = solution["support"]
    count = len(frames)
    wire = {len(bytes.fromhex(line))+1 for line in frames}
    check(len(wire)==1,"uniform frames")
    one = wire.pop()
    full = count*one
    separate = full+16*count
    selector = 2*int(count>1)
    own = 18*int(count>1)
    # Existing two-message opening carries one spending flag.
    nodes = size(p,paid)
    states = count*(nodes+1)
    for b in (0,1):
        for q in (count,states):
            for index in (0,q-1):
                tx = pack(index,b,q)
                a,flag = receive(tx,q)
                confirm(tx,pack(a,flag,q))
                check((a,flag)==(index,b),"transfer")
    bundled = 2*(width(count)-1)
    moving = bundled+2*(n-1)*(width(states)-1)
    changing_cold = n*one+2*(n-1)*(width(nodes+1)-1)
    return dict(cold_chosen=one,cold_bank=full,separate_bank=separate,standalone_chosen=one+16,
                bundled=bundled,changing=moving,changing_cold=changing_cold,
                selector=selector,separate_selector=own,states=states,state_width=width(states),
                uses=dict(bundled=strict(full,delta,bundled),selector=strict(full,delta,selector),
                          separate=strict(separate,delta,own),changing=strict(full,delta,moving),
                          reload_chosen=strict(0,delta,one)))


def evaluate(source,mode,solution,targets):
    paid = mode=="paid"
    bits = installed(source,paid,solution)
    weights = tuple(map(F,solution["weights"]))
    rows = {}
    for name,(n,m,k,total,gross) in targets.items():
        goal = (n,m,k,total)
        regret,income,asks = mix(goal,paid,bits,weights)
        if goal==source and mode!="prior":
            check((regret,income,asks)==tuple(solution[a] for a in ("regrets","increment","attempts")),
                  "on-profile")
        worst = max(regret)
        ref = min(baseline(goal).values())
        delta = ref-worst
        common = F(gross,2)-11*m-2*n
        check(min(regret)>=0 and min(income)<=0<=max(income),"payoff signs")
        check(not max(asks) or min(income)<0,"iid must lose if any purchase")
        costs = budget(source,paid,solution,n,delta)
        rows[name] = dict(worst=worst,best_control=ref,delta=delta,common=common,
                          min_increment=min(income),max_increment=max(income),
                          min_full=min(income)+common,max_full=max(income)+common,
                          below_stop=sum(x<0 for x in income),above_stop=sum(x>0 for x in income),
                          ties=sum(x==0 for x in income),min_asks=min(asks),max_asks=max(asks),
                          costs=costs,regrets=regret,increment=income,attempts=asks)
    return dict(targets=rows,beats_controls=all(r["delta"]>=0 for r in rows.values()),
                beats_stop=all(r["min_increment"]>=0 for r in rows.values()),
                nonnegative=all(r["min_full"]>=0 for r in rows.values()))


def panels(archive,old,reverse):
    ids,targets,prior = {},{},{}
    def visit(xs):
        return xs[::-1] if reverse else xs
    for role in visit(("exchanged","original")):
        samples = archive[role]["observed"]["panels"]
        for name,tapes in visit((("old",samples[:1]),("fresh",samples[1:]))):
            for key in visit(KEYS):
                jobs = [reduce_rows(t["methods"][key]["rows"]) for t in tapes]
                x = tuple(t[0][1] for t in jobs if t)
                y = tuple(t[1][1] for t in jobs if len(t)>1)
                check(all(21<=v<=30 for v in x) and all(12<=v<=15 for v in y),"price ranges")
                value = (len(jobs),len(x),len(y),sum(y),sum(x))
                token = ",".join(map(str,value))
                ids["/".join((role,name,key))] = token
                targets[token] = value
                old_data = old["tables"][old[role][name][key]]
                check(tuple(old_data["issued"])==y,"previous ordered support")
                check(prior.setdefault(token,old_data["hidden"])==old_data["hidden"],"unique prior")
    return ids,targets,prior


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    archive,old = [json.loads((d/"results.json").read_bytes()) for d in (DATA,BASIS)]
    check(archive["source"]==receipt_lock() and old["source"]==prior_lock(),"archive")
    indices,targets,prior = panels(archive,old,order=="1")
    out = dict(source=source,prior=digest(old),index=indices,tables={})
    for key,values in targets.items():
        profile = values[:4]
        controls = baseline(profile)
        hidden,paid = (solve(profile,c) for c in (False,True))
        check(paid["lower"]<=hidden["upper"] and hidden["lower"]<=min(controls.values()),"bounds")
        fixed = dict(support=prior[key]["policies"],weights=prior[key]["weights"])
        cross = {name:evaluate(profile,name,solution,targets)
                 for name,solution in (("prior",fixed),("hidden",hidden),("paid",paid))}
        out["tables"][key] = save(dict(terms=values,laws=alternatives(profile[0]),controls=controls,
                                       hidden=hidden,paid=paid,transfer=cross))
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
