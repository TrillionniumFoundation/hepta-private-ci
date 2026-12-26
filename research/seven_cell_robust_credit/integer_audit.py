"""Audit every deployed choice using integer-score optimization and independent brute force."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
from pathlib import Path
import sys

from division_wide import N,Choice
from gram_forecast import PHASES,infer
from integer_native import Integer
from omission_fit import NAMES,ARMS
from return_fit import tables
from return_predict import read
from sense_prepare import HERE,check,digest,dump,pin,put
from set_value_fit import inputs
from set_value_math import MASS

PRED = "7c22a65e9f60267679836f60b2c47f810668d64cbe3839313743c255dd959719"


@lru_cache(maxsize=65536)
def reward(z,y):
    size = z.bit_count()+y.bit_count()
    return (10000*(size-(z^y).bit_count()))//size if size else 10000


@lru_cache(maxsize=13)
def ordering(n):
    return sorted(range(1<<n),key=lambda z:(z.bit_count(),tuple(j for j in range(n) if z&(1<<j))))


def enumerate_actions(law,n,prior):
    scale = sum(law.values())
    choices = ordering(n)
    # No reference to the HIA action or to the support decomposition.
    top = None
    previous = None
    for z in choices:
        score = sum(w*reward(z,y) for y,w in law.items())
        if top is None or score>top:
            top,best = score,z
        if z==prior:
            previous = score
    check(previous is not None and 0<=top-previous<scale,"rounding loss is less than one point")
    return best,top-previous


def calculate(arm,law,width,blank,previous,api,wide,stats):
    check(sum(law.values())==(MASS if arm=="pool" else N),"action mass")
    z,score = api.nonempty(law,width,stats)
    if arm=="pool":
        empty = api.terms(0,0,0,law.get(0,0))
        candidate = z if score>empty else 0
        joint = law
    else:
        check(not law.get(0),"conditional forest")
        candidate = z if wide.choose(score,10000*N,blank) else 0
        joint = {y:w*(N-blank) for y,w in law.items()}
        joint[0] = blank*N
        check(sum(joint.values())==N*N,"joint mass")
    best,gap = enumerate_actions(joint,width,previous)
    check(candidate==best,"floor optimum with ties")
    stats["full"] += 1<<width
    stats["calls"] += 1
    return candidate,gap


def block(config):
    name,fit,packets,old,lib,kernel,out = config
    evidence = read(HERE/"omission_predict.json",PRED)
    manifest = read(HERE/"omission_fit.json",evidence["fit"])
    forecasts = read(old/name,evidence["results"][name]["output"])
    loaded = {}
    for label,info in manifest["records"][name]["objects"].items():
        halftrees = read(fit/name/label,info["model"])
        loaded[label] = [tree for batch in halftrees for tree in tables(batch["forest"],batch["labels"])]
    api,wide = Integer(kernel),Choice(lib)
    counts = Counter()
    amended = {}
    try:
        for phase in PHASES:
            packet,_ = inputs(packets/phase,phase)
            patches = []
            for i,((x,votes),before) in enumerate(zip(packet["inputs"],forecasts[phase],strict=True)):
                width = sum(v>=0 for v in votes)
                values = {k:infer(model,x)[0] for k,model in loaded.items()}
                values["pool"] = dict(Counter(values["L"])+Counter(values["M"]))
                blank = values["G"].get(0,0)
                for j,arm in enumerate(ARMS):
                    candidate,gap = calculate(arm,values[arm],width,blank,before[j],api,wide,counts)
                    if candidate!=before[j]:
                        patches.append([i,j,before[j],candidate,gap])
                        counts["changed"] += 1
                        counts["positive"] += int(gap>0)
                        if arm=="pool":
                            counts["pool_loss"] += int(gap>0)
                    else:
                        check(not gap,"unchanged")
            amended[phase] = patches
        counts["wide"] = wide.total
        counts["terms"] = api.terms.cache_info().misses
        counts["cached"] = api.terms.cache_info().hits
        payload = dump(amended)
        put(out/name,payload)
        return name,dict(counts=counts,trace=pin(payload))
    finally:
        api.close()
        wide.close()


def run(fit,packets,old,lib,kernel,out):
    out.mkdir(mode=0o700)
    jobs = ((name,fit,packets,old,lib,kernel,out) for name in NAMES)
    with ProcessPoolExecutor(max_workers=3) as pool:
        receipt = dict(pool.map(block,jobs))
    counts = Counter()
    for r in receipt.values():
        counts.update(r["counts"])
    old_counts = read(HERE/"omission_predict.json",PRED)["counts"]["pooled"]
    check(counts["full"]==len(ARMS)*old_counts["subsets"] and
          counts["calls"]==len(ARMS)*old_counts["queries"] and
          counts["pool_loss"]==old_counts["rounded_loss_count"],"all groups and all arms")
    return dict(source=digest(Path(__file__)),native=digest(HERE/"integer_native.py"),
                lock=digest(HERE/"integer_kernel.json"),input=PRED,details=receipt,counts=counts)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
