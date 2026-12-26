"""A posteriori attribution. Do not override the preregistered decision."""
from fractions import Fraction as F
from ...dominance.bounds import DEN,floor_word
from .run import HERE,parse,models,choose,require,read,evaluations,save


def evidence(records,base,candidate):
    n = len(records)
    delta = {}
    affected = {}
    for i,r in enumerate(records):
        x,y = r[base],r[candidate]
        if x==y:
            continue
        changes = {k:y[k]-x[k] for k in ("calls","mean","fees","completion")}
        d = {}
        for t in x["payoff"].keys()|y["payoff"].keys():
            q = y["payoff"].get(t,0)-x["payoff"].get(t,0)
            if q:
                d[t] = q
                delta[t] = delta.get(t,F())+q
        require(sum(d.values())==0 and sum(t*q for t,q in d.items())==changes["mean"],"pmf")
        affected[i] = dict(changes,atoms=len(d))
    edge = min(t for t,q in delta.items() if q)
    # A common strict lower bound on probability below the first differing return.
    counted = sum(floor_word(q) for r in records for t,q in r[base]["payoff"].items() if t<edge)
    floor = F(counted,n*DEN)
    require(floor>=F(1,20),"insufficient common lower tail")
    avg = {k:sum(r[k] for r in affected.values())/n for k in ("calls","mean","fees","completion")}
    gain = avg["mean"]-avg["calls"]/100
    require(gain>0,"point difference")
    return dict(distinct_rows={str(i):{k:str(v) for k,v in row.items()} for i,row in affected.items()},
                first_changed_return=str(edge),common_lower_mass_at_least=str(floor),risk_difference=0,
                exact={k:str(v) for k,v in dict(avg,J=gain).items()},
                omission_probability_lower=float(F(n-len(affected),n)**n))


if __name__=="__main__":
    a = parse()
    with models(a) as (assets,_):
        ctx,_,own,_,model,extra,_,impl,_ = assets
        lock,worlds,choices,_ = choose(a,assets)
        require(lock==read(HERE,"choices.json"),"frozen choices")
        out = {}
        for law in ("learned","independent"):
            params = own if law=="learned" else impl.context.load_independent(extra,model["n_grid"])
            trees = [{k:z[k+"_cut"] for k in ("parent","primary")} for z in choices]
            records = [evaluations(ctx,p,params,model,z) for p,z in zip(worlds,trees,strict=True)]
            out[law] = evidence(records,"parent","primary")
            print(law,len(out[law]["distinct_rows"]),out[law]["exact"],flush=True)
        save(a.out,"residual.json",out)
