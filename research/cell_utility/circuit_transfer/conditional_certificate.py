"""Check certificates, then apply frozen mixtures to the held coordinates."""
from fractions import Fraction as F
from pathlib import Path
import json

from conditional_mix import PAIRS,PANELS,COSTS,N,check,extract

HERE = Path(__file__).resolve().parent


def decode(items,valid):
    d = {}
    for key,value in items:
        check(type(key) is int and key in valid and key not in d)
        d[key] = F(value)
        check(d[key]>0)
    return d


def amount(prob,rows,coords):
    points = {}
    for q in coords:
        points[q] = tuple(sum(m*rows[j][q][k] for j,m in prob.items()) for k in range(3))
    return points


def inspect(full,rows,coords,cost,solution):
    valid = {-1,*coords,*(q+24 for q in coords)}
    weights = decode(solution["prob"],range(N+1))
    dual = decode(solution["dual"],valid)
    check(sum(weights.values())==1)
    score = F(0)
    for q,(change,win,loss) in amount(weights,rows,coords).items():
        check(0<=win-loss<=full[q])
        score += win-cost*loss
    cap = dual.get(-1,F(0))
    for item in rows:
        required = sum(item[q][1]-cost*item[q][2] for q in coords)
        charged = cap+sum((dual.get(q,0)-dual.get(q+24,0))*(item[q][1]-item[q][2]) for q in coords)
        check(required<=charged)
    upper = cap+sum(dual.get(q,0)*full[q] for q in coords)
    check(score==upper==F(solution["value"]))
    return weights


def score(full,rows,chosen,fold,cost):
    active = range(6*fold,6*(fold+1))
    totals = [F(0)]*3
    below,above = [],[]
    for pair in PAIRS:
        obs = amount(chosen[pair],rows[pair],active)
        for q,v in obs.items():
            for k,x in enumerate(v):
                totals[k] += x
            net = v[1]-v[2]
            if net<0:
                below.append([pair,q%6+1,str(net)])
            if net>full[q]:
                above.append([pair,q%6+1,str(full[q]-net)])
    c,w,l = totals
    return dict(values=list(map(str,[c,w,l,w-l,w-cost*l])),below=below,above=above,
                edge_losses=2*len(below)+len(above))


def aggregate(records):
    return dict(folds=records,edge_losses=sum(r["edge_losses"] for r in records),
                totals=[str(sum(F(r["values"][k]) for r in records)) for k in range(5)])


def check_all(data):
    ident,full,rows = extract()
    check(ident==data["source"])
    result = {}
    checks = 0
    for cost in COSTS:
        t = data["solutions"][str(cost)]
        chosen = {}
        for fold in ("all",*map(str,PANELS)):
            coords = [q for q in range(24) if str(q//6)!=fold]
            chosen[fold] = {k:inspect(full,rows[k],coords,cost,t[fold][str(k)]) for k in PAIRS}
            checks += 3
        seen = aggregate([score(full,rows,chosen["all"],i,cost) for i in PANELS])
        held = aggregate([score(full,rows,chosen[str(i)],i,cost) for i in PANELS])
        check(seen["edge_losses"]==0)
        check(F(seen["totals"][-1])==sum(F(r["value"]) for r in t["all"].values()))
        result[str(cost)] = dict(all=seen,held=held)
    return dict(source=ident,programs=checks,inequalities=checks*(N+1),costs=result)


if __name__=="__main__":
    proof = json.loads((HERE/"conditional_mix.json").read_bytes())
    print(json.dumps(check_all(proof),sort_keys=True,separators=(",",":")))
