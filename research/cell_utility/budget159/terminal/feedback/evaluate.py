"""Use held-out laws for scoring only, never to choose a direction."""
from collections import Counter
from pathlib import Path
from fractions import Fraction as F
from time import perf_counter_ns as clock
import sys
from ..study import frozen,digest,read,confirm,reach,score
from ..full.diagnostic import direction,regret,compare,stats,LAW
from .solver import np,choose,check
from .trace import HERE,SIZES,NODES,extra,key,derive,dump,fingerprint,digest_keys,seed_at
from .fit import pins,WIDTHS


def locked_params(folder):
    fitted = read(HERE,"fit.json")
    check(fitted["inputs"]==pins() and fitted["seed"]==seed_at(HERE/"train.txt"),"stale fit")
    params = {}
    with np.load(folder/"weights.npz",allow_pickle=False) as npz:
        for prefix,data in fitted["heads"].items():
            for arm in ("direct","bp","average"):
                k = prefix+"_"+arm
                v = npz[k]
                check(fingerprint(v)==data["objective"][arm]["digest"])
                params[k] = v
    check(len(params)==len(WIDTHS)*len(SIZES)*3)
    return fitted,params


def panel(src,w,fit,seed):
    initial = fit["seed"]
    existing = [p for name in ("TRAIN","SELECTION","TEST") for p in read(src/"results",name+"_PUBLICS.json")]
    earlier = int(read(HERE.parent,"draw.json")["seed"])
    known = {key(v) for v in [*existing,*w.sample(earlier,128,"terminal-after-lock")]}
    for i in range(NODES):
        tag = "node-"+str(i)
        sample = w.sample(derive(initial,tag),SIZES[-1],tag)
        check(digest_keys(sample)==fit["nodes"][i]["keys"],"training stream mismatch")
        known.update(map(key,sample))
    check(seed!=initial)
    fresh = w.sample(derive(seed,"fresh"),256,"terminal-one-bit")
    check(len(set(map(key,fresh)))==len(fresh) and not known.intersection(map(key,fresh)),"panel collision")
    return fresh


def policies(w,world,params):
    base = w.actions(world,None,"e6")
    arms = {k:bytearray(base) for k in params}
    for j,(i,_) in enumerate(world["augmented"]["keys"]):
        if base[j] in (4,5):
            row = np.r_[world["hidden"][i],extra(world["public"],world["states"][i])]
            z = world["out"][i,3]
            for k,v in params.items():
                arms[k][j] = choose(base[j],z,row[:len(v)],v)
    return dict(e6=base,**{k:bytes(v) for k,v in arms.items()})


def assess(w,world,plans,graph,post,ev):
    chosen = plans["e6"]
    rows,ids,calls = reach(world,chosen,graph,post)
    top = bytearray(chosen)
    for (m,c,p),j in zip(rows,ids,strict=True):
        top[j] = direction(p,chosen[j])
    pmfs,meta = {},{}
    for k,policy in {"ceiling":bytes(top),**plans}.items():
        check(all(x==y or {x,y}=={4,5} for x,y in zip(policy,chosen,strict=True)))
        rec = confirm(w,world,policy,ev,rows,ids,calls)
        check(rec["completion"]==1)
        gap = regret(rows,[policy[j] for j in ids])
        flipped = sum((m for (m,_,_),j in zip(rows,ids,strict=True) if policy[j]!=chosen[j]),F(0))
        pmfs[k] = rec
        result = stats(rec["payoff"],calls)
        meta[k] = dict(result,flipped=flipped,gap=gap)
        compare(meta["ceiling"],result,gap)
    return pmfs,meta


def summarize(w,records):
    pooled = {k:w.pool([pmfs[k] for pmfs,_ in records],F(1)) for k in records[0][0]}
    keys = ("J","mean","pooled_CVaR95","calls")
    def paired(name,ref):
        a,b = pooled[name],pooled[ref]
        d = {k:a[k]-b[k] for k in keys}
        gains = [m[name]["J"]-m[ref]["J"] for _,m in records]
        check(d["calls"]==0)
        return dict(delta={k:float(v) for k,v in d.items()},better=sum(g>0 for g in gains),
                    worse=sum(g<0 for g in gains),minimum=float(min(gains)),maximum=float(max(gains)),
                    passes=bool(d["J"]>=0 and (ref!="e6" or d["J"]>0)
                                and d["mean"]>=0 and d["pooled_CVaR95"]<=0))
    result = {}
    for name,r in pooled.items():
        def avg(key):
            return sum(m[name][key] for _,m in records)/len(records)
        gap = avg("gap")
        compare(pooled["ceiling"],r,gap)
        out = dict(scores={k:float(r[k]) for k in keys},completion=1,
                   mean_gap=float(gap),flipped=float(avg("flipped")),vs_e6=paired(name,"e6"))
        if name.endswith("_direct"):
            out["vs_bp"] = paired(name,name[:-6]+"bp")
        result[name] = out
    return result


def run(src,checkpoint,folder):
    fit,params = locked_params(folder)
    seed = seed_at(HERE/"test.txt")
    impl,model,assets,independent = frozen(src,checkpoint,True)
    w = impl.w
    ctx,actor,_,enum = assets
    fresh = panel(src,w,fit,seed)
    records = {k:[] for k in LAW}
    hashes,counts = [],Counter()
    for i,pub in enumerate(fresh):
        world = w.prepare(*assets,pub,model,F(1),counts,teacher=False)
        plans = policies(w,world,params)
        hashes.append(digest(b"".join(plans[k] for k in sorted(plans))))
        _,other,prob,_ = w.graph(ctx,actor,independent,enum,pub,model,world["states"])
        records["learned"].append(assess(w,world,plans,world["law"],world["posterior"],None))
        records["independent"].append(assess(w,world,plans,other,prob,(other,prob)))
        if i%32==31:
            print("checked",i+1,flush=True)
    rows = {k:summarize(w,r) for k,r in records.items()}
    return dict(seed=seed,publics=digest_keys(fresh),decisions=digest("".join(hashes).encode()),
                counts=dict(counts),panel=rows,primary="d49_n16384_direct",production=False)


if __name__=="__main__":
    start = clock()
    src,checkpoint,folder = map(Path,sys.argv[1:])
    dump(folder/"result.json",run(src,checkpoint,folder))
    print("end-to-end test ns",clock()-start)
