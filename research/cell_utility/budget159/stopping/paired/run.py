"""Paired return stress. The primary and the control are both scored by ordinary separate integration."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import os
from pathlib import Path
from time import process_time_ns

from ...dominance.score import lower_shortfall
from ..evaluate import (describe,check_prior,models,read,require,restore,expand,cut,prefix,evaluations,
                        parse,save,VERSIONS,keys)
from ..main24.run import CHECK,pin
from ..inverse.native import timed
from ..robust.drift import radius
from .joint import limit,passes,join

HERE = Path(__file__).resolve().parent
ARMS = {"primary":2,"free":1}


def sample(a,impl):
    history = read(HERE.parent/"robust","choices.json")
    previous = impl.w.sample(int(history["seed"],16),4096,"robust")
    seed = (HERE/"seed.txt").read_text().strip()
    require(len(bytes.fromhex(seed))==16,"seed")
    worlds = impl.w.sample(int(seed,16),4096,"paired")
    r = check_prior(impl,a.ls,a.v2,a.v3,worlds)
    # Rebuild the full prior including all pre-M24 research groups.
    from ..robust.run import (known,first,old_worlds,previous as earlier,draw,sample as old,
                              fresh,new,earlier as essential)
    base = sum(known(impl,a.latest).values(),[])+earlier(impl)+old_worlds(impl)+first(impl)
    for k in ("admission","selection","portfolio"):
        base.extend(impl.w.sample(int((HERE.parents[1]/k/"seed.txt").read_text(),16),4096,k))
    ex = old(impl,a)[0]
    orig = essential(impl,a)[0]
    base += ex+orig+new(impl,a,ex,orig)[0]+draw(impl,a)[0]+fresh(impl,a)[0]+previous
    r["extra"] = len(base)
    r["common"] += len(keys(impl,worlds)&keys(impl,base))
    require(r==dict(previous=656,extra=36768,unique=4096,common=0),"cross sample")
    return worlds,dict(overlap=r,seed=seed)


def joint_rows(ctx,p,law,model,row,r):
    oracle = ctx.Oracle(p,law,model["confusion"])
    data = {}
    for v in VERSIONS:
        x,y = "parent"+v,"edit"+v
        if row[x]!=row[y]:
            joint,gap = join(ctx,p,oracle,row[x],row[y],r[x],r[y])
            bound = limit(joint)
            require(passes(bound,1)==lower_shortfall(r[x],r[y]),"nominal")
            require(r[x]["calls"]>=r[y]["calls"],"calls")
            data[v] = joint,gap,bound
    return data


def eligible(rows,info,g):
    strict = False
    for v,(_,_,bound) in info.items():
        if not passes(bound,g):
            return False
        x,y = rows["parent"+v],rows["edit"+v]
        strict |= y["mean"]>x["mean"] or y["calls"]<x["calls"]
    return strict


def choose(a,assets):
    ctx,_,own,_,model,_,_,impl,_ = assets
    note = read(CHECK,"milestone24.json")["rebuilt"]
    require(note["word"]==4592107454530065530 and pin(a.checkpoint.read_bytes())==note["checkpoint"],"source")
    worlds,meta = sample(a,impl)
    actors,counts,clock = {},Counter(),Counter()
    for k,word in (("parent",0),("edit",note["word"])):
        t = process_time_ns()
        actor,record = restore(a,assets,word)
        clock["restore_"+k] += process_time_ns()-t
        buf = pin(actor.network["b2"].astype("<f8").tobytes())
        require(buf==note["original" if k=="parent" else "candidate"],"bias words")
        actors[k] = actor
    choices,digest,policy = [],sha256(),[]
    largest = F()
    for p in worlds:
        row = {}
        for k,actor in actors.items():
            t = process_time_ns()
            tree,n = expand(ctx,actor,p)
            row[k],row[k+"_cut"] = tree,cut(tree)
            clock["expand_"+k] += process_time_ns()-t
            counts[k+"_states"] += n
        feasible = all(prefix(row["parent"+v],row["edit"+v]) for v in VERSIONS)
        changed = row["parent"]!=row["edit"]
        counts["changed"] += int(changed)
        counts["prefix_failure"] += int(not feasible)
        picked = {k:False for k in ARMS}
        if changed and feasible:
            t = process_time_ns()
            rows = evaluations(ctx,p,own,model,row)
            clock["separate"] += process_time_ns()-t
            t = process_time_ns()
            info = joint_rows(ctx,p,own,model,row,rows)
            clock["joint"] += process_time_ns()-t
            for v,(_,gap,bound) in info.items():
                largest = max(largest,gap)
                counts["nonzero"+v] += int(bool(gap))
                counts["joined"+v] += 1
                counts["infinite"+v] += int(bound is None)
                for g in (1,2):
                    counts["at_least_"+str(g)+v] += int(passes(bound,g))
            picked = {k:eligible(rows,info,g) for k,g in ARMS.items()}
        require(not picked["primary"] or picked["free"],"nesting")
        policy.append(sum(picked.values()))
        for k,use in picked.items():
            counts[k] += int(use)
            for v in VERSIONS:
                row[k+v] = row[("edit" if use else "parent")+v]
        choices.append(row)
        digest.update(ctx.canonical([p,row,picked]).encode())
    files = ("PLAN.md","joint.py","run.py","../evaluate.py","../scan.py","../../dominance/score.py",
             "../../causal/tree.py","../../dominance/bounds.py","../../../recheck/milestone24.json",
             "../robust/choices.json","../robust/run.py","../robust/drift.py")
    lock = dict(meta,tree_counts=counts,trace=digest.hexdigest(),policy=pin(bytes(policy)),
                max_reconciled_mass=str(largest),source={k:pin((HERE/k).read_bytes()) for k in files})
    return lock,worlds,choices,clock


def coverage(assets,worlds,choices,rows,laws):
    ctx,_,_,_,model,_,_,_,_ = assets
    stats = {k:Counter() for k in ARMS}
    largest = F()
    for i,(p,row) in enumerate(zip(worlds,choices,strict=True)):
        if row["free"]==row["parent"]:
            continue
        a,b = [joint_rows(ctx,p,laws[k],model,row,rows[k][i]) for k in ("learned","independent")]
        for name,g in ARMS.items():
            if row[name]==row["parent"]:
                continue
            c = stats[name]
            c["selected"] += 1
            whole = True
            for v,(joint,gap,bound) in b.items():
                require(passes(a[v][2],g),"decision")
                largest = max(largest,gap)
                d = radius(a[v][0],joint)
                inside = d is not None and d<=g
                ok = passes(bound,1)
                require(not inside or ok,"drift counterexample")
                c["changed"+v] += 1
                c["support_shift"+v] += int(d is None)
                c["inside"+v] += int(inside)
                c["violation"+v] += int(not ok)
                whole &= inside
            c["whole_task_inside"] += int(whole)
    return dict(arms=stats,max_reconciled_mass=str(largest))


def score(assets,lock,worlds,choices):
    require(lock==read(HERE,"choices.json"),"selection lock")
    ctx,_,own,_,model,extra,_,impl,_ = assets
    rows,reports,laws = {},{},{}
    for name in ("learned","independent"):
        law = own if name=="learned" else impl.context.load_independent(extra,model["n_grid"])
        laws[name] = law
        rows[name] = [evaluations(ctx,p,law,model,z) for p,z in zip(worlds,choices,strict=True)]
        values = {k:[r[k] for r in rows[name]] for k in choices[0] if not k.startswith("edit")}
        reports[name] = describe(values,impl.w.summary)
        print(name,[reports[name]["changes"]["primary"+v]["checks"] for v in VERSIONS],flush=True)
    passes = all(r["changes"]["primary"+v]["passed"] for r in reports.values() for v in VERSIONS)
    audits = coverage(assets,worlds,choices,rows,laws)
    return dict(choices=pin((HERE/"choices.json").read_bytes()),law=reports,coverage=audits,
                passed=passes,users=0,deployments=0,payments=0)


if __name__=="__main__":
    a = parse()
    with models(a) as (assets,_):
        (lock,worlds,choices,clock),duration = timed(lambda:choose(a,assets))
        print(lock["tree_counts"],flush=True)
        info = dict(cpu_ns=clock,total=duration)
        if os.environ["STAGE"]=="choose":
            save(a.out,"choices.json",lock)
            save(a.out,"selection_time.json",info)
        else:
            require(os.environ["STAGE"]=="score","stage")
            result,cost = timed(lambda:score(assets,lock,worlds,choices))
            save(a.out,"results.json",result)
            save(a.out,"time.json",dict(info,score=cost))
