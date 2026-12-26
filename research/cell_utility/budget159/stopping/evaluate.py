"""Score actual reloaded archives, adding the alternative law only after all decisions are fixed."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from time import process_time_ns
import numpy as np

from ..admission.flow import first
from ..bias_overlap import keys,known
from ..causal.tree import cut,expand
from ..coalition.exposed import old_worlds
from ..dominance.bounds import bounds,gates,interval,resampled
from ..dominance.replay import models,previous
from ..dominance.score import evaluations
from ..reproduce import read,require
from ..shared.train import parse,save
from ..writeback.study import check_prior
from .scan import HERE,restore

ARMS = ("parent","primary","free")
VERSIONS = ("","_cut")


def sample(impl,a):
    seed = (HERE/"seed.txt").read_text().strip()
    require(len(bytes.fromhex(seed))==16,"seed")
    worlds = impl.w.sample(int(seed,16),2048,"stopping")
    before = sum(known(impl,a.latest).values(),[])+previous(impl)+old_worlds(impl)+first(impl)
    for k in ("admission","selection","portfolio"):
        before.extend(impl.w.sample(int((HERE.parent/k/"seed.txt").read_text(),16),4096,k))
    stats = check_prior(impl,a.ls,a.v2,a.v3,worlds)
    stats["additional"] = len(before)
    stats["common"] += len(keys(impl,before)&keys(impl,worlds))
    require(stats==dict(previous=656,additional=18336,unique=2048,common=0),"overlap")
    return worlds,dict(overlap=stats,seed=seed)


def prefix(a,b):
    # A new decision may end an old continuation, never prolong an old terminal.
    if a==b:
        return True
    if not a[1]:
        return False
    if not b[1]:
        return True
    return a[0]==b[0] and len(a[1])==len(b[1]) and all(prefix(x,y) for x,y in zip(a[1],b[1],strict=True))


def describe(rows,summary):
    boxes = {k:bounds(v,summary) for k,v in rows.items()}
    report = {k:interval(v,summary) for k,v in boxes.items()}
    diff = {}
    def value(r):
        return summary.metrics(r["payoff"],r["calls"],F(1))["J"]
    for version in VERSIONS:
        for name in ("primary","free"):
            initial = "parent"+version
            arm = name+version
            stats = Counter()
            for x,y in zip(rows[initial],rows[arm],strict=True):
                if x is not y:
                    stats["changed"] += 1
                    stats["better"] += int(value(y)>value(x))
                    stats["worse"] += int(value(y)<value(x))
                    stats["calls_up"] += int(y["calls"]>x["calls"])
                    stats["mean_down"] += int(y["mean"]<x["mean"])
            diff[arm] = dict(counts=stats,checks=gates(boxes[initial],boxes[arm]))
    n = len(rows["parent"])
    gains = {v:[] for v in VERSIONS}
    rng = np.random.Generator(np.random.PCG64(202612261102))
    for _ in range(8):
        packet = rng.multinomial(n,np.full(n,1/n),size=500)/n
        for v in VERSIONS:
            gains[v].extend(resampled(rows["primary"+v],packet)["J"]-
                            resampled(rows["parent"+v],packet)["J"])
    for v in VERSIONS:
        r = diff["primary"+v]
        r["paired"] = np.quantile(gains[v],[.025/4,1-.025/4]).tolist()
        r["passed"] = all(r["checks"].values()) and r["paired"][0]>0
    return dict(values=report,changes=diff)


def run(a,assets,clock):
    ctx,_,own,_,model,extra,_,impl,_ = assets
    lock = read(HERE,"training.json")
    for k,v in lock["source"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest()==v,"training code")
    actors = {}
    start = process_time_ns()
    for key in ARMS:
        k = lock["controls"][key]
        actors[key],rec = restore(a,assets,k)
        require(rec==lock["archive"][str(k)]["archive"],"archive")
    clock["load"] = process_time_ns()-start
    worlds,record = sample(impl,a)
    digest = sha256()
    stats = Counter()
    trees = []
    for i,p in enumerate(worlds):
        picks = {}
        for k,actor in actors.items():
            t = process_time_ns()
            node,n = expand(ctx,actor,p)
            clock["actual_"+k] += process_time_ns()-t
            stats[k+"_states"] += n
            picks[k] = node
            picks[k+"_cut"] = cut(node)
            stats[k+"_prefix"] += int(prefix(picks["parent"],node))
        trees.append(picks)
        digest.update(ctx.canonical([p,picks]).encode())
    trace = digest.hexdigest()
    print("all choices",trace,stats,flush=True)
    reports = {}
    for law in ("learned","independent"):
        t = process_time_ns()
        params = own if law=="learned" else impl.context.load_independent(extra,model["n_grid"])
        records = [evaluations(ctx,p,params,model,z) for p,z in zip(worlds,trees,strict=True)]
        reports[law] = describe({k:[r[k] for r in records] for k in records[0]},impl.w.summary)
        clock[law] = process_time_ns()-t
        print("scored",law,flush=True)
    passed = all(r["changes"]["primary"+v]["passed"] for r in reports.values() for v in VERSIONS)
    files = ("training.json","evaluate.py","test_scan.py")
    return dict(record,source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in files},
                law=reports,passed=passed,trace=trace,trees=stats,payments=0,adoptions=0)


if __name__=="__main__":
    a = parse()
    with models(a) as (assets,_):
        clock = Counter()
        result = run(a,assets,clock)
        save(a.out,"results.json",result)
        save(a.out,"time.json",clock)
