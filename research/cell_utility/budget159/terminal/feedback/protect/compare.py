"""Two-law retention frontier on the exposed panel, with reachable-state accounting."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import sys
from .frontier import couple,decisions
from ..evaluate import panel,locked_params,policies
from ..trace import HERE,frozen,seed_at,check,read,digest_keys,dump
from ...study import reach,confirm
from ...full.diagnostic import stats,direction,LAW


def guarded(world,plans):
    base=plans["e6"]
    result={}
    for k,policy in plans.items():
        if k=="e6":
            continue
        candidate=bytearray(base)
        for j,(i,c) in enumerate(world["augmented"]["keys"]):
            if policy[j]!=base[j]:
                check({base[j],policy[j]}=={4,5})
                if direction(world["posterior"][i],policy[j])==policy[j]:
                    candidate[j]=policy[j]
        result["guard_"+k]=bytes(candidate)
    return {**plans,**result}


def distributions(rows,policy,base):
    out=defaultdict(F)
    for j,(m,c,p) in rows.items():
        q=p if base[j]==5 else 1-p
        hit=q+policy.get(j,0)*(1-2*q)
        out[1-c]+=m*hit
        out[-1-c]+=m*(1-hit)
    return {r:x for r,x in out.items() if x}


def rollout(w,world,plans,law,post,ev):
    base=plans["e6"]
    reached,ids,calls=reach(world,base,law,post)
    rows=dict(zip(ids,reached,strict=True))
    for k,policy in plans.items():
        result=confirm(w,world,policy,ev,reached,ids,calls)
        flips={j:int(policy[j]!=base[j]) for j in ids}
        check(distributions(rows,flips,base)==result["payoff"])
    return rows,calls


def data(impl,assets,model,other,publics,params):
    w=impl.w
    ctx,actor,_,enum=assets
    gains={}
    groups=[]
    available=defaultdict(dict)
    prices=[]
    for n,pub in enumerate(publics):
        world=w.prepare(*assets,pub,model,F(1),Counter(),teacher=False)
        plans=guarded(world,policies(w,world,params))
        base=plans["e6"]
        old=rollout(w,world,plans,world["law"],world["posterior"],None)
        _,law,prob,_=w.graph(ctx,actor,other,enum,pub,model,world["states"])
        new=rollout(w,world,plans,law,prob,(law,prob))
        groups.append((base,old,new))
        subset=couple(n,base,old[0],new[0])
        local,price=decisions(subset)
        prices.append(price)
        for k,policy in plans.items():
            available[k].update({(i,j):int(policy[j]!=base[j]) for i,j in subset})
        for k,p in local.items():
            available["per_world_"+k].update(p)
        gains.update(subset)
        if n%64==63:
            print(n+1,flush=True)
    pooled,price=decisions(gains)
    check(available.pop("per_world_point")==pooled["point"])
    return groups,gains,{**available,**pooled},price


def summary(groups,gains,plans,law_id):
    rows={}
    pooled={}
    n=len(groups)
    for name,policy in plans.items():
        check(policy.keys()==gains.keys())
        hist=defaultdict(F)
        calls=F()
        score=[]
        for i,item in enumerate(groups):
            table,c=item[1+law_id]
            dist=distributions(table,{j:policy[i,j] for j in table},item[0])
            for r,m in dist.items():
                hist[r]+=m/n
            calls+=c/n
            score.append(stats(dist,c))
        pooled[name]=stats(hist,calls)
        rows[name]=score
    pairs={}
    for name,v in pooled.items():
        change = {k:v[k]-pooled["e6"][k] for k in v}
        check(change["mean"]==sum(g[law_id]*plans[name][ij] for ij,g in gains.items())/n)
        bad = [s["J"]<base["J"] for s,base in zip(rows[name],rows["e6"],strict=True)]
        down = sum(s["mean"]<base["mean"] for s,base in zip(rows[name],rows["e6"],strict=True))
        if name=="point" or (name.startswith("guard") and not law_id):
            check(not any(bad) and down==0 and change["pooled_CVaR95"]<=0)
        if name.startswith("per_world"):
            check(down==0)
        pairs[name]=dict(delta={k:float(g) for k,g in change.items()},lower_mean=down,
                         lower_J=sum(bad),joint_nonloss=bool(change["J"]>=0 and change["mean"]>=0
                                                           and change["pooled_CVaR95"]<=0))
    return pairs


def run(src,k,folder):
    fitted,all_params = locked_params(folder)
    params = {k:v for k,v in all_params.items() if "_n16384_" in k and not k.endswith("average")}
    impl,model,assets,other = frozen(src,k,True)
    sample = panel(src,impl.w,fitted,seed_at(HERE/"test.txt"))
    before = read(HERE,"result.json")
    check(digest_keys(sample)==before["publics"])
    groups,gains,plans,price = data(impl,assets,model,other,sample,params)
    counts = Counter(("+" if a>0 else "-" if a<0 else "0")+
                     ("+" if b>0 else "-" if b<0 else "0") for a,b in gains.values())
    report = dict(worlds=len(groups),states=len(gains),signs=dict(counts),dual=float(price),
                  fractionals={k:sum(0<x<1 for x in v.values()) for k,v in plans.items()},
                  prior_panel=True,production=False)
    for i,x in enumerate(LAW):
        report[x]=summary(groups,gains,plans,i)
        for k in params:
            original=before["panel"][x][k]["vs_e6"]["delta"]
            check(all(original[f]==v for f,v in report[x][k]["delta"].items()))
    return report


if __name__=="__main__":
    src,k,folder = map(Path,sys.argv[1:])
    dump(folder/"frontier.json",run(src,k,folder))
