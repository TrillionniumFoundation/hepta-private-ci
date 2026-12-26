"""Independent future conditions after the history-only decisions have been sealed."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
from time import perf_counter_ns
import sys
from ..trace import seed_at,derive,read,frozen,dump,check,digest_keys,key
from ..evaluate import policies,assess,locked_params
from ...full.diagnostic import stats
from .stream import LOC,GROUP,REPS,TASKS,programs
from .evidence import RULES


def evaluate(impl,model,assets,other,weights,publics):
    w=impl.w
    ctx,actor,_,enum=assets
    arms={k:weights["d61_n16384_"+k] for k in ("direct","bp")}
    rows={k:[] for k in GROUP}
    for i,pub in enumerate(publics):
        world=w.prepare(*assets,pub,model,F(1),Counter(),teacher=False)
        plans=policies(w,world,arms)
        _,law,prob,_=w.graph(ctx,actor,other,enum,pub,model,world["states"])
        a=assess(w,world,plans,world["law"],world["posterior"],None)
        b=assess(w,world,plans,law,prob,(law,prob))
        for k,pair in zip(GROUP,(a,b),strict=True):
            rows[k].append(pair[0])
        if i%64==63:
            print(i+1,flush=True)
    return rows


def mix(rows,rate,arm="direct"):
    check(0<=rate<=1 and type(rate) is F)
    outputs=defaultdict(F)
    calls=F(0)
    for rec in rows:
        a,b=rec["e6"],rec[arm]
        check(a["calls"]==b["calls"] and a["completion"]==b["completion"]==1)
        calls+=a["calls"]/len(rows)
        for r,fraction in ((a,1-rate),(b,rate)):
            if fraction:
                for value,p in r["payoff"].items():
                    outputs[value]+=p*fraction/len(rows)
    return dict(stats(outputs,calls),calls=calls,completion=F(1))


def summary(rows,rates):
    base=mix(rows,F(0))
    def report(p,arm="direct"):
        result=mix(rows,p,arm)
        change={k:x-base[k] for k,x in result.items()}
        return dict(rate=str(p),delta={k:float(x) for k,x in change.items()},
                    improves=change["J"]>0 and change["mean"]>=0 and change["pooled_CVaR95"]<=0)
    return dict(baseline={k:float(x) for k,x in base.items()},
                always=report(F(1)),always_bp=report(F(1),"bp"),
                thousandth=report(F(1,1000)),
                rules={k:report(F(v,REPS)) for k,v in rates.items()})


def run(src,path,folder):
    before=read(LOC,"history.json")
    old=seed_at(LOC/"history.txt")
    fresh=seed_at(LOC/"future.txt")
    check(before["seed"]==old and before["pins"]==programs())
    fit,weights=locked_params(folder)
    check(fresh not in (old,fit["seed"],seed_at(LOC.parent/"test.txt")))
    impl,model,assets,other=frozen(src,path,True)
    publics=impl.w.sample(derive(fresh,"future"),256,"future")
    keys=set(map(key,publics))
    check(len(keys)==256)
    for k in GROUP:
        for i in range(REPS):
            tag=f"{k}/{i}"
            prior=impl.w.sample(derive(old,tag),TASKS,tag)
            check(not keys.intersection(map(key,prior)))
    rows=evaluate(impl,model,assets,other,weights,publics)
    result=dict(seed=fresh,worlds=len(publics),publics=digest_keys(publics),
                fit=False,production=False,primary="pooled")
    for k in GROUP:
        rates=before[k]["switches"]
        check(rates=={r:sum(t>0 for t in before[k]["positions"][r]) for r in RULES})
        result[k]={test:summary(rows[test],rates) for test in GROUP}
    result["passes"]=(before["reference"]["switches"]["pooled"]==0
                      and before["alternative"]["switches"]["pooled"]>=96
                      and result["alternative"]["alternative"]["rules"]["pooled"]["improves"])
    return result


if __name__=="__main__":
    src,path,out,weights=map(Path,sys.argv[1:])
    t=perf_counter_ns()
    dump(out/"future.json",run(src,path,weights))
    print("test wall ns",perf_counter_ns()-t)
