"""Validate batching on old choices and on each digest before any fresh test."""
from hashlib import sha256
from ..causal.tree import compile_e6
from ..dominance.bounds import bounds,interval
from ..dominance.replay import HERE as TEST,models
from ..dominance.score import evaluations
from ..reproduce import read,require
from ..shared.train import parse,save
from .family import Family,route,solve_all


def old_worlds(impl):
    return impl.w.sample(int((TEST/"seed.txt").read_text(),16),1024,"dominance")


def exposed(a):
    with models(a) as (assets,_):
        actors,identity = solve_all(a,assets)
        save(a.out,"checkpoints.json",identity)
        ctx,_,own,_,model,extra,_,impl,_ = assets
        engine = Family(ctx,actors)
        panel = old_worlds(impl)
        seen = sha256()
        for p in panel[:4]:
            joint = engine.trees(p)
            for j,actor in enumerate(actors):
                prior = compile_e6(ctx,actor,p)[:3]
                require(joint[j]==prior,"family mismatch "+str(j))
            seen.update(ctx.canonical(joint).encode())
        print("all actors",seen.hexdigest(),flush=True)
        pair = Family(ctx,[actors[0],actors[-1]])
        fitted,plans = [],[]
        for p in panel:
            trees = pair.trees(p)
            choices,pmfs = route(ctx,own,model,p,trees)
            selected = dict(base=choices[0],cells8=choices[1])
            fitted.append({k:pmfs[t] for k,t in selected.items()})
            plans.append(selected)
        expected = read(TEST,"results.json")
        changed = sum(t["base"]!=t["cells8"] for t in plans)
        require(changed==expected["changed"]["cells8"],"old decisions")
        independent = impl.context.load_independent(extra,model["n_grid"])
        rows = [evaluations(ctx,p,independent,model,t) for p,t in zip(panel,plans,strict=True)]
        for law,group in (("learned",fitted),("independent",rows)):
            for k in ("base","cells8"):
                summary = impl.w.summary
                box = bounds([m[k] for m in group],summary)
                require(interval(box,summary)==expected["law"][law]["points"][k],"old scores")
        save(a.out,"exposed.json",dict(original_actor_trees=4*len(actors),identity=seen.hexdigest(),
                                       old_primary_worlds=len(panel),changed=changed,fields=16,
                                       encoder_counts=pair.allocations))


if __name__=="__main__":
    exposed(parse())
