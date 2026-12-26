"""Keep the original path law and terminal labels for both costs. No authority from this diagnostic."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import sys
from ..causal.tree import END,observe
from ..dominance.replay import models
from ..dominance.score import evaluations
from ..reproduce import require,read
from ..shared.train import parse,save
from .schedule import profiles
from .study import HERE,exposed,fresh,compile_one,measure


def lookup(history,leaves):
    found = [v for path,v in leaves if all(history.get(k)==x for k,x in path)]
    require(len(found)==1,"not a coarsening")
    return found[0]


def pair(ctx,pub,oracle,old,new):
    alternatives = profiles(ctx,pub,new)
    mass = [Counter(),Counter()]
    calls,fees = [F(),F()],[F(),F()]
    complete = F()
    def visit(s,node,path,paid,p):
        nonlocal complete
        a,children = node
        if a in END:
            b,n,_,due,_ = lookup(path,alternatives)
            count = 1+s["tick"]
            require(a==b and n<=count and due<=paid,"coupled loss")
            if a:
                f = F(oracle.posterior(s))
                hit = f if a==5 else 1-f
                complete += p
            for i,(cost,num) in enumerate(((paid,count),(due,n))):
                fees[i] += cost*p
                calls[i] += num*p
                if a:
                    mass[i][1-cost] += p*hit
                    mass[i][-1-cost] += p*(1-hit)
                else:
                    mass[i][-cost] += p
            return
        due,states = observe(ctx,pub,s,a)
        if due is None:
            weights = [F(1)]
        else:
            q = oracle.belief(s)@oracle.transitions[s["tick"]]@oracle.emissions[due-1]
            f = pub["failure_probability"]
            weights = [F(float(f)),*(F(float((1-f)*x)) for x in q)]
        den = sum(weights)
        for i,(child,t,v) in enumerate(zip(children,states,weights,strict=True)):
            h = {**path,due-1:i} if due is not None else path
            visit(t,child,h,paid+F(float(t["charges"]-s["charges"])),p*v/den)
    visit(ctx.initial(pub),old,{},F(0),F(1))
    rows = [dict(payoff={k:q for k,q in m.items() if q},mean=sum(k*q for k,q in m.items()),calls=calls[i],
                 fees=fees[i],completion=complete) for i,m in enumerate(mass)]
    require(rows[1]["mean"]-rows[0]["mean"]==fees[0]-fees[1]>=0 and calls[0]>=calls[1],"gain identity")
    return rows


def assess(ctx,pub,law,model,z):
    separate = evaluations(ctx,pub,law,model,{k:z[k] for k in ("swap","proposed")})
    ref,new = separate["swap"],separate["proposed"]
    if z["swap"]==z["proposed"]:
        return separate,separate
    old,candidate = pair(ctx,pub,ctx.Oracle(pub,law,model["confusion"]),z["swap"],z["proposed"])
    require(old==ref,"separate baseline")
    return separate,dict(swap=ref,proposed=candidate)


def describe(items,summary):
    a,b = zip(*items,strict=True)
    result = measure(b,summary,False)
    errors = {}
    for key in ("calls","mean","fees"):
        d = [u["proposed"][key]-v["proposed"][key] for u,v in items]
        errors[key] = dict(positive=sum(x>0 for x in d),negative=sum(x<0 for x in d),
                          max_abs=float(max(map(abs,d))),average=float(sum(d)/len(d)))
        if key=="calls":
            errors[key]["sum_exact"] = str(sum(d))
    delta = [v["proposed"]["mean"]-v["swap"]["mean"] for v in b]
    result.update(separate_minus_coupled=errors,extrema=[float(min(delta)),float(max(delta))])
    require(min(delta)>=0,"per world")
    return result


if __name__=="__main__":
    prior = "--prior" in sys.argv
    if prior:
        sys.argv.remove("--prior")
    a = parse()
    with models(a) as (assets,_):
        ctx,actor,own,_,model,extra,_,impl,_ = assets
        worlds,metadata = (exposed if prior else fresh)(impl,a)
        counts = {k:Counter() for k in ("parent","parent_cut","swap","used")}
        trees = [compile_one(ctx,actor,p,counts,Counter(),False) for p in worlds]
        digest = sha256()
        for p,z in zip(worlds,trees,strict=True):
            digest.update(ctx.canonical([p,z]).encode())
        trace = digest.hexdigest()
        source = read(HERE,"exposed.json" if prior else "results.json")
        require(trace==source["trace"] and counts==source["counts"],"same interventions")
        results = {}
        for mode in ("learned","independent"):
            law = own if mode=="learned" else impl.context.load_independent(extra,model["n_grid"])
            rows = [assess(ctx,p,law,model,z) for p,z in zip(worlds,trees,strict=True)]
            r = describe(rows,impl.w.summary)
            results[mode] = r
            print(mode,r["checks"],r["separate_minus_coupled"]["calls"]["max_abs"],flush=True)
        save(a.out,"coupled.json",dict(metadata,prior=prior,trace=trace,law=results))
