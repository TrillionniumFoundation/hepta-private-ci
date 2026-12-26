"""At fixed continuation, expose the sharp upper bound under mandatory completion."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import json
import sys
from ..study import (HERE, FILES, digest, frozen, read, observed, reach, need, confirm, score)

LAW = ("learned", "independent")
ARMS = ("e6", "belief", "own", "agree", "ceiling")


def direction(p, old):
    need(0 <= p <= 1 and old in (4, 5))
    return old if 2*p == 1 else 5 if 2*p > 1 else 4


def regret(rows, acts):
    need(len(rows)==len(acts) and set(acts)<={4,5})
    return sum(m*2*abs(2*p-1) for (m,c,p),a in zip(rows,acts,strict=True)
               if direction(p,a)!=a)


def online(actor, world, chosen):
    items = {k:bytearray(chosen) for k in ARMS[:-1]}
    for j, (i,_) in enumerate(world["augmented"]["keys"]):
        a = chosen[j]
        if a not in (4,5):
            continue
        p = F(float(actor.sigmoid(world["out"][i,3])))
        x = items["belief"][j] = direction(p,a)
        y = items["own"][j] = direction(world["posterior"][i],a)
        items["agree"][j] = x if x==y else a
    return {k:bytes(v) for k,v in items.items()}


def stats(dist, calls):
    mean = sum(m*r for r,m in dist.items())
    j = score(dist,calls)
    return dict(mean=mean, J=j, pooled_CVaR95=4*(mean-j-calls/100))


def compare(opt, test, gap):
    need(opt["mean"]-test["mean"]==gap>=0)
    need(opt["pooled_CVaR95"]<=test["pooled_CVaR95"])
    need(gap<=opt["J"]-test["J"]<=6*gap)


def summarize(w, outputs, t, ref):
    total = {}
    for arm in ARMS:
        results = [record[arm][0] for record in outputs]
        pooled = w.pool(results,t)
        mean_gap, changed = [sum(r[arm][i] for r in outputs)/len(outputs) for i in (1,2)]
        have = sum(r[arm][3] for r in outputs)
        cap = w.pool([r["ceiling"][0] for r in outputs],t)
        compare(cap,pooled,mean_gap)
        old = w.pool([r["e6"][0] for r in outputs],t)
        vals = ("J","mean","pooled_CVaR95","calls")
        need(all(ref[k]["display"]==float(old[k]) for k in vals))
        differences = {k:float(pooled[k]-old[k]) for k in vals}
        paired = [r[arm][4]["J"]-r["e6"][4]["J"] for r in outputs]
        total[arm] = dict(positive_changes=have,changed_mass=float(changed),
                          scores={k:float(pooled[k]) for k in vals},delta=differences,
                          better=sum(x>0 for x in paired),worse=sum(x<0 for x in paired),
                          ceiling_mean_gap=float(mean_gap),ceiling_J_gap=float(cap["J"]-pooled["J"]),
                          passes=bool(pooled["J"]>old["J"] and pooled["mean"]>=old["mean"]
                                    and pooled["pooled_CVaR95"]<=old["pooled_CVaR95"]))
    return total

def run(src, model_path):
    lock = read(HERE, "selection.json")
    draw = read(HERE, "draw.json")
    saved = read(HERE, "panel.json")
    need(draw["seed"]==saved["seed"] and draw["lock"]==saved["lock"]==digest((HERE/"selection.json").read_bytes()))
    need(lock["pins"]=={k:digest((HERE/k).read_bytes()) for k in FILES})
    impl, model, assets, independent = frozen(src,model_path,True)
    ctx,actor,_,enum = assets
    w = impl.w
    t = F(lock["threshold"])
    data = dict(after_evaluation=True, production=False, seed=draw["seed"],
                panel=digest((HERE/"panel.json").read_bytes()))
    for split,publics in [("reused",read(src/"results","TEST_PUBLICS.json")),
                          ("fresh",w.sample(int(draw["seed"]),128,"terminal-after-lock"))]:
        records = {k:[] for k in LAW}
        positive = Counter()
        signature = []
        for pub in publics:
            world = w.prepare(*assets,pub,model,F(1),Counter(),teacher=False)
            before,_ = observed(w,actor,world,t)
            signature.append({k:digest(b) for k,b in before.items()})
            chosen = before["e6"]
            fixed = online(actor,world,chosen)
            _,other,prob,_ = w.graph(ctx,actor,independent,enum,pub,model,world["states"])
            for law,graph,post in [("learned",world["law"],world["posterior"]),("independent",other,prob)]:
                ev = None if law=="learned" else (graph,post)
                rows,ids,calls = reach(world,chosen,graph,post)
                positive[law] += len(ids)
                best = bytearray(chosen)
                for j,(_,_,p) in zip(ids,rows,strict=True):
                    best[j] = direction(p,chosen[j])
                rec = {}
                for arm,policy in {**fixed,"ceiling":bytes(best)}.items():
                    need(all(a==b or {a,b}=={4,5} for a,b in zip(policy,chosen,strict=True)))
                    result = confirm(w,world,policy,ev,rows,ids,calls)
                    need(result["completion"]==1)
                    gap = regret(rows,[policy[j] for j in ids])
                    flipped = [m for j,(m,c,p) in zip(ids,rows,strict=True) if policy[j]!=chosen[j]]
                    rec[arm] = result,gap,sum(flipped,F()),len(flipped),stats(result["payoff"],calls)
                for arm in rec:
                    compare(rec["ceiling"][4],rec[arm][4],rec[arm][1])
                records[law].append(rec)
        need(digest(json.dumps(signature,sort_keys=True).encode())==saved[split]["choices"])
        data[split] = dict(worlds=len(publics),positive=dict(positive),completion=1)
        for k in LAW:
            data[split][k] = summarize(w,records[k],t,saved[split][k]["arms"]["e6"])
    return data


if __name__=="__main__":
    print(json.dumps(run(*[Path(p).resolve() for p in sys.argv[1:]]),sort_keys=True,indent=2))
