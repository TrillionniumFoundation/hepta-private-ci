"""Pinned E6, mutable terminal decisions only. Keep each held-out law out of the action builder."""
from pathlib import Path
import json
import sys
from fractions import Fraction as F
from collections import Counter
from .study import (HERE,FILES,need,frozen,reach,observed,optimum,confirm,read,digest,score)


def aggregate(w,marginal,parts,t):
    decision = {}
    oracle,best,cap = optimum(parts)
    for k,pmfs in marginal.items():
        pooled = w.pool(pmfs,t)
        need(pooled["J"]<=best)
        diffs = [score(x["payoff"],x["calls"])-score(y["payoff"],y["calls"])
                 for x,y in zip(pmfs,marginal["e6"],strict=True)]
        complete = sum(x["completion"] for x in pmfs)/len(pmfs)
        row = dict(w.summary.display(pooled),completion=w.summary.scalar(complete),
                   better=sum(v>0 for v in diffs),worse=sum(v<0 for v in diffs),
                   tied=sum(v==0 for v in diffs),min=float(min(diffs)),max=float(max(diffs)),
                   cap_gap=float(best-pooled["J"]))
        base = marginal["e6"]
        old = w.pool(base,t)
        old_complete = sum(x["completion"] for x in base)/len(base)
        row["delta"] = {f:float(pooled[f]-old[f]) for f in ("mean","J","pooled_CVaR95","calls")}
        row["delta"]["completion"] = float(complete-old_complete)
        row["passes"] = bool(pooled["J"]>old["J"] and pooled["mean"]>=old["mean"] and
                             pooled["pooled_CVaR95"]<=old["pooled_CVaR95"] and complete>=old_complete)
        decision[k] = row
    return dict(arms=decision,retrospective=cap)


def panel(impl,model,assets,independent,publics,t):
    w = impl.w
    counts,operations = Counter(),Counter()
    records = []
    kinds = ("learned","independent")
    runs = {k:{m:[] for m in ("e6","belief","one","stop","own")} for k in kinds}
    parts = {k:[] for k in kinds}
    for item,pub in enumerate(publics):
        world = w.prepare(*assets,pub,model,F(1),counts,teacher=False)
        choices,c = observed(w,assets[1],world,t)
        operations.update(c)
        records.append({k:digest(raw) for k,raw in choices.items()})
        ctx,actor,_,enum = assets
        _,other,prob,_ = w.graph(ctx,actor,independent,enum,pub,model,world["states"])
        for key,law,post in [("learned",world["law"],world["posterior"]),("independent",other,prob)]:
            rows,ids,calls = reach(world,choices["e6"],law,post)
            parts[key].append((rows,calls))
            ev = None if key=="learned" else (law,post)
            for k,pred in choices.items():
                result = confirm(w,world,pred,ev,rows,ids,calls)
                runs[key][k].append(result)
        if item%16==15:
            print("worlds",item+1,len(publics),file=sys.stderr,flush=True)
    data = {k:aggregate(w,runs[k],parts[k],t) for k in kinds}
    data["operation_counts"] = dict(operations)
    data["counts"] = dict(counts)
    data["worlds"] = len(publics)
    data["choices"] = digest(json.dumps(records,sort_keys=True).encode())
    return data


def run(src,checkpoint,seed):
    lock = json.loads((HERE/"selection.json").read_bytes())
    need(lock["pins"]=={k:digest((HERE/k).read_bytes()) for k in FILES})
    need(lock["checkpoint"]==digest(checkpoint.read_bytes()) and 0<=seed<2**128)
    impl,model,assets,independent = frozen(src,checkpoint,True)
    t = F(lock["threshold"])
    prior = read(src/"results","TEST_PUBLICS.json")
    new = impl.w.sample(seed,128,"terminal-after-lock")
    without_id = lambda p: json.dumps({k:v for k,v in p.items() if k!="id"},sort_keys=True)
    old = [*prior,*read(src/"results","SELECTION_PUBLICS.json"),*read(src/"results","TRAIN_PUBLICS.json")]
    need(len(prior)==64 and len(set(map(without_id,new)))==128)
    need(not set(map(without_id,old)).intersection(map(without_id,new)))
    result = dict(seed=str(seed),lock=digest((HERE/"selection.json").read_bytes()),production=False,
                  model_fits=0,threshold=str(t))
    for key,publics in [("reused",prior),("fresh",new)]:
        report = result[key] = panel(impl,model,assets,independent,publics,t)
        if key=="reused":
            prior_scores = read(src/"results","RESULT.public.json")["test_metrics"]
            for law in ("learned","independent"):
                for field in ["J","calls","pooled_CVaR95","mean"]:
                    saved = prior_scores[law]["e6"][field]
                    need({k:report[law]["arms"]["e6"][field][k] for k in saved}==saved,
                         "published metric mismatch: "+law+"/"+field)
    return result


if __name__=="__main__":
    src,checkpoint,seed = sys.argv[1:]
    print(json.dumps(run(Path(src).resolve(),Path(checkpoint).resolve(),int(seed)),sort_keys=True,indent=2))
