"""Construct the dictionary without training rows, then choose eight proposals per method."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import process_time_ns
import numpy as np
from ..causal.tree import cut
from ..coalition.family import Family,route
from ..dominance.replay import models
from ..reproduce import read,require
from ..shared.fit import safe
from ..shared.train import material,parse,save
from ..writeback.compile import design,project
from .select import select,value,expectation,send

HERE = Path(__file__).parent
OLD = HERE.parent/"selection"


def dictionary(radius):
    rng = np.random.Generator(np.random.PCG64(202612260853))
    limit = float(radius)*.999999
    for i in range(32):
        v = np.zeros((3,49))
        if i<8:
            v[:,-1] = [1. if i>>j&1 else -1. for j in range(3)]
        else:
            v = rng.standard_normal(v.shape)
        yield project(v*(limit/np.linalg.norm(v)),radius)


def build(a,assets,clock):
    ctx,actor,_,_,_,_,_,impl,_ = assets
    raw = a.checkpoint.read_bytes()
    radius = F(read(a.v3,"PROTOCOL.json")["radius"])
    start = process_time_ns()
    ws = list(dictionary(radius))
    clock["generate"] = process_time_ns()-start
    start = process_time_ns()
    cases = [material(impl,ctx,raw,w,radius) for w in ws]
    ids = [s for _,s in cases]
    require(len({x["archive"]["sha256"] for x in ids})==32,"distinct saved proposals")
    for r in ids:
        require(abs(float(F(r["squared"]))**.5-float(radius)*.999999)<1.e-7,"archive radius")
    clock["dictionary_archives"] = process_time_ns()-start
    return [actor]+[x for x,_ in cases],ids


def solve(rows):
    rng = np.random.Generator(np.random.PCG64(202612260854))
    fake = [[F()]*32 for _ in rows]
    for j in range(32):
        for i,t in enumerate(rng.permutation(len(rows))):
            fake[i][j] = rows[int(t)][j]
        require(sorted(r[j] for r in fake)==sorted(r[j] for r in rows),"gain column")
    ids,top,certificate = select(rows,8,8)
    shuffled,again,control = select(fake,8,8)
    require(top==again,"unconditional order")
    groups = dict(marginal=ids,individual=top,permuted=shuffled,cube=list(range(8)),
                  sphere=list(range(8,16)),all=list(range(32)))
    totals = {k:float(value(rows,v)) for k,v in groups.items()}
    totals["uniform"] = float(expectation(rows,8))
    return groups,dict(objectives=totals,original=certificate,permuted=control)


def source():
    files = ("PLAN.md","PROOF.md","train.py","select.py","test_select.py","../selection/results.json",
             "../selection/seed.txt","../shared/fit.py","../writeback/compile.py")
    for k,v in read(OLD,"results.json")["source"].items():
        require(sha256((OLD/k).read_bytes()).hexdigest()==v,"previous program")
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}


def training(a,assets):
    clock = {}
    ctx,actor,own,_,model,_,_,impl,worlds = assets
    actors,identities = build(a,assets,clock)
    engine = Family(ctx,actors)
    rows = []
    counts = Counter()
    digest = sha256()
    t = process_time_ns()
    for p in worlds:
        trees = engine.trees(p)
        before,target,_,_ = design(ctx,actor,p)
        require(before==trees[0][0] and safe(before,target),"training target")
        require(cut(before)==cut(target),"pruning")
        counts["compressed"] += int(before!=target)
        final,pmf = route(ctx,own,model,p,trees)
        score = {k:impl.w.summary.metrics(pmf[k]["payoff"],pmf[k]["calls"],F(1))["J"] for k in set(final)}
        row = [F(score[k]-score[final[0]]) for k in final[1:]]
        rows.append(row)
        counts["positive_worlds"] += int(max(row)>0)
        counts["positive_entries"] += sum(x>0 for x in row)
        for x in row:
            digest.update(send(x))
    clock["training_laws"] = process_time_ns()-t
    start = process_time_ns()
    groups,proof = solve(rows)
    clock["selection_and_controls"] = process_time_ns()-start
    return dict(models=identities,worlds=len(worlds),counts=counts,encoder=engine.allocations,
                gains=digest.hexdigest(),groups=groups,proof=proof,source=source()),clock,actors


if __name__=="__main__":
    a = parse()
    with models(a) as (assets,_):
        lock,t,_ = training(a,assets)
        save(a.out,"train.json",lock)
        save(a.out,"fit_time.json",t)
        print(lock["groups"],lock["proof"]["objectives"])
