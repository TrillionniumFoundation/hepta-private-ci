"""Independent behavior test of the first feasible Pareto change reported at M25."""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path

from ..guard.native import expected, packet, WORK, MARK
from ..main24.run import CHECK, draw, pin
from ..evaluate import (VERSIONS, describe, evaluations, keys, known, models, parse, read,
                        require, restore, expand, cut, prefix, save, previous, old_worlds,
                        sample, first, check_prior)
from ..inverse.native import timed

HERE = Path(__file__).resolve().parent


def fresh(impl,a):
    prior,_ = draw(impl,a)
    prior += sample(impl,a)[0]+sum(known(impl,a.latest).values(),[])
    prior += previous(impl)+old_worlds(impl)+first(impl)
    for k in ("admission","selection","portfolio"):
        prior.extend(impl.w.sample(int((HERE.parents[1]/k/"seed.txt").read_text(),16),4096,k))
    seed = (HERE/"seed.txt").read_text().strip()
    require(len(bytes.fromhex(seed))==16,"seed")
    worlds = impl.w.sample(int(seed,16),4096,"main25")
    stats = check_prior(impl,a.ls,a.v2,a.v3,worlds)
    stats["additional"] = len(prior)
    stats["common"] += len(keys(impl,worlds)&keys(impl,prior))
    require(stats==dict(previous=656,additional=22432,unique=4096,common=0),"sample")
    return worlds,dict(seed=seed,overlap=stats)


def choose(a,assets):
    ctx,_,_,_,_,_,_,impl,_ = assets
    new = read(CHECK,"milestone25.json")
    old = read(CHECK,"milestone24.json")["rebuilt"]
    words = dict(parent=0,primary=new["training"]["word"],free=old["word"])
    require(words==dict(parent=0,primary=4563938706103128657,free=4592107454530065530),"fixed arms")
    require(old["candidate"]==new["candidate"] and pin(a.checkpoint.read_bytes())==old["checkpoint"],"source")
    actors,records = {},{}
    for name,k in words.items():
        actor,record = restore(a,assets,k)
        buf = actor.network["b2"].astype("<f8").tobytes()
        if name=="parent":
            base = buf
            require(pin(base)==old["original"],"base")
        if name=="free":
            require(pin(buf)==old["candidate"],"old reference")
        if name=="primary":
            require(pin(buf) not in (old["candidate"],old["original"]) and record["changed"]==3,"new")
        for x,y in ((base,buf),(buf,base)):
            out = expected((packet(x,y,1.),x,x,WORK,MARK))
            require(out[0]==0 and out[3]==y,"integer radius and fourth word")
        actors[name] = actor
        records[name] = dict(word=k,bytes=pin(buf),record=record)
    worlds,provenance = fresh(impl,a)
    counts,choices,signature = Counter(),[],sha256()
    for world in worlds:
        row = {}
        for k,actor in actors.items():
            tree,n = expand(ctx,actor,world)
            row[k] = tree
            row[k+"_cut"] = cut(tree)
            counts[k+"_states"] += n
            counts[k+"_prefix"] += int(prefix(row["parent"],tree))
            counts[k+"_changed"] += int(row["parent"]!=tree)
        signature.update(ctx.canonical([world,row]).encode())
        choices.append(row)
    files = ("PLAN.md","run.py","../evaluate.py","../scan.py","../main24/run.py",
             "../../dominance/score.py","../../dominance/bounds.py","../guard/native.py",
             "../../../recheck/milestone25.json")
    return dict(provenance,tree_counts=counts,records=records,trace=signature.hexdigest(),
                source={p:pin((HERE/p).read_bytes()) for p in files}),worlds,choices


def score(assets,lock,worlds,choices):
    ctx,_,own,_,model,extra,_,impl,_ = assets
    require(lock==read(HERE,"choices.json"),"all paths frozen")
    reports = {}
    for law in ("learned","independent"):
        params = own if law=="learned" else impl.context.load_independent(extra,model["n_grid"])
        rows = [evaluations(ctx,p,params,model,t) for p,t in zip(worlds,choices,strict=True)]
        reports[law] = describe({k:[r[k] for r in rows] for k in rows[0]},impl.w.summary)
        print(law,[reports[law]["changes"]["primary"+v]["checks"] for v in VERSIONS],flush=True)
    passed = (lock["tree_counts"]["primary_prefix"]==len(worlds) and
              all(r["changes"]["primary"+v]["passed"] for r in reports.values() for v in VERSIONS))
    return dict(choices=pin((HERE/"choices.json").read_bytes()),law=reports,passed=passed,
                deployments=0,real_users=0,rewards=0)


if __name__=="__main__":
    a = parse()
    with models(a) as (assets,_):
        (lock,worlds,choices),clock = timed(lambda:choose(a,assets))
        print(lock["tree_counts"],flush=True)
        if os.environ["STAGE"]=="choose":
            save(a.out,"choices.json",lock)
            save(a.out,"selection_time.json",clock)
        else:
            require(os.environ["STAGE"]=="score","stage")
            report,cost = timed(lambda:score(assets,lock,worlds,choices))
            save(a.out,"results.json",report)
            save(a.out,"time.json",dict(choices=clock,score=cost))
