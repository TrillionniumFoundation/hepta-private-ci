"""Run the 32-byte main candidate on a separate set of E6 conditions."""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path

from ...bias_overlap import keys,known
from ..evaluate import (describe,sample,previous,old_worlds,first,check_prior,models,read,require,restore,
                        expand,cut,prefix,evaluations,parse,save,VERSIONS)
from ..inverse.native import timed

HERE = Path(__file__).resolve().parent
CHECK = HERE.parents[2]/"recheck"


def draw(impl,a):
    # Include old stopping subjects as well as all the groups that study checked.
    prior,_ = sample(impl,a)
    prior += sum(known(impl,a.latest).values(),[])+previous(impl)+old_worlds(impl)+first(impl)
    for k in ("admission","selection","portfolio"):
        prior.extend(impl.w.sample(int((HERE.parents[1]/k/"seed.txt").read_text(),16),4096,k))
    seed = (HERE/"seed.txt").read_text().strip()
    require(len(bytes.fromhex(seed))==16,"seed")
    worlds = impl.w.sample(int(seed,16),2048,"main24")
    stats = check_prior(impl,a.ls,a.v2,a.v3,worlds)
    stats["additional"] = len(prior)
    stats["common"] += len(keys(impl,worlds)&keys(impl,prior))
    require(stats==dict(previous=656,additional=20384,unique=2048,common=0),"overlap")
    return worlds,dict(overlap=stats,seed=seed)


def pin(data):
    return dict(bytes=len(data),sha256=sha256(data).hexdigest())


def choose(a,assets):
    ctx,_,_,_,_,_,_,impl,_ = assets
    note = read(CHECK,"milestone24.json")["rebuilt"]
    require(note["word"]==4592107454530065530 and pin(a.checkpoint.read_bytes())==note["checkpoint"],"candidate")
    free = read(HERE.parent,"training.json")["controls"]["free"]
    actors,records = {},{}
    for key,k in dict(parent=0,primary=note["word"],free=free).items():
        actor,rec = restore(a,assets,k)
        if key!="free":
            expected = note["original" if key=="parent" else "candidate"]
            require(pin(actor.network["b2"].astype("<f8").tobytes())==expected,"published b2")
        if key=="primary":
            require(rec["squared"]==note["squared"] and rec["changed"]==3,"radius and coordinates")
        actors[key],records[key] = actor,rec
    worlds,draw_record = draw(impl,a)
    stats,choices,digest = Counter(),[],sha256()
    for world in worlds:
        answers = {}
        for k,actor in actors.items():
            tree,n = expand(ctx,actor,world)
            stats[k+"_states"] += n
            stats[k+"_prefix"] += int(prefix(answers.get("parent",tree),tree))
            answers[k] = tree
            answers[k+"_cut"] = cut(tree)
        choices.append(answers)
        digest.update(ctx.canonical([world,answers]).encode())
    source = {s:sha256((HERE/s).read_bytes()).hexdigest() for s in
              ("PLAN.md","run.py","../evaluate.py","../scan.py","../../dominance/score.py",
               "../../dominance/bounds.py","../../../recheck/milestone24.json")}
    return dict(draw_record,tree_counts=stats,trace=digest.hexdigest(),records=records,
                source=source,actual_main_worlds=0,upstream_validation=False),worlds,choices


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
