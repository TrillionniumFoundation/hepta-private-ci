"""Which E6 conditions justify changing all three biases under bounded return-law drift?"""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
from time import process_time_ns

from ...dominance.score import lower_shortfall
from ...essential.study import fresh as earlier
from ...essential.duration.study import new
from ..evaluate import (describe,sample,previous,old_worlds,first,check_prior,models,read,require,restore,
                        expand,cut,prefix,evaluations,parse,save,VERSIONS,keys,known)
from ..main24.run import CHECK,draw,pin
from ..main25.run import fresh
from ..inverse.native import timed
from .drift import safe,radius

HERE = Path(__file__).resolve().parent


def subjects(a,impl):
    base = sum(known(impl,a.latest).values(),[])+previous(impl)+old_worlds(impl)+first(impl)
    for k in ("admission","selection","portfolio"):
        base.extend(impl.w.sample(int((HERE.parents[1]/k/"seed.txt").read_text(),16),4096,k))
    ex = sample(impl,a)[0]
    orig = earlier(impl,a)[0]
    duration = new(impl,a,ex,orig)[0]
    m24,m25 = draw(impl,a)[0],fresh(impl,a)[0]
    base += ex+orig+duration+m24+m25
    seed = (HERE/"seed.txt").read_text().strip()
    require(len(bytes.fromhex(seed))==16,"seed")
    worlds = impl.w.sample(int(seed,16),4096,"robust")
    r = check_prior(impl,a.ls,a.v2,a.v3,worlds)
    r["extra"] = len(base)
    r["common"] += len(keys(impl,worlds)&keys(impl,base))
    require(r==dict(previous=656,extra=32672,unique=4096,common=0),"sample")
    extra = len(keys(impl,orig+duration)&keys(impl,m24+m25))
    return worlds,dict(seed=seed,overlap=r,earlier_cross_overlap=extra)


def choose(a,assets):
    ctx,_,own,_,model,_,_,impl,_ = assets
    note = read(CHECK,"milestone24.json")["rebuilt"]
    require(note["word"]==4592107454530065530 and pin(a.checkpoint.read_bytes())==note["checkpoint"],"source")
    worlds,meta = subjects(a,impl)
    actors,counts,clock = {},Counter(),Counter()
    for k,word in (("parent",0),("edit",note["word"])):
        t = process_time_ns()
        actor,record = restore(a,assets,word)
        clock["restore_"+k] += process_time_ns()-t
        buf = pin(actor.network["b2"].astype("<f8").tobytes())
        require(buf==note["original" if k=="parent" else "candidate"],"bias words")
        actors[k] = actor
    choices,digest,policy = [],sha256(),[]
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
        picked = {}
        if changed and feasible:
            t = process_time_ns()
            nominal = evaluations(ctx,p,own,model,row)
            clock["nominal"] += process_time_ns()-t
        for k,g in (("primary",2),("free",1)):
            t = process_time_ns()
            picked[k] = bool(changed and feasible and safe(nominal,g))
            clock["filter_"+k] += process_time_ns()-t
            counts[k] += int(picked[k])
            for v in VERSIONS:
                row[k+v] = row[("edit" if picked[k] else "parent")+v]
        require(not picked["primary"] or picked["free"],"nesting")
        choices.append(row)
        policy.append(int(picked["primary"])+int(picked["free"]))
        digest.update(ctx.canonical([p,row,picked]).encode())
    files = ("PLAN.md","drift.py","run.py","../evaluate.py","../scan.py","../../dominance/score.py",
             "../../causal/tree.py","../../dominance/bounds.py","../../../recheck/milestone24.json")
    lock = dict(meta,tree_counts=counts,trace=digest.hexdigest(),policy=pin(bytes(policy)),
                source={k:pin((HERE/k).read_bytes()) for k in files})
    return lock,worlds,choices,clock


def coverage(old,new,g):
    c = Counter()
    for r,s in zip(old,new,strict=True):
        joint = True
        selected = False
        for v in VERSIONS:
            x,y = "parent"+v,"edit"+v
            if r[x] is r[y]:
                continue
            selected = True
            c["changed"+v] += 1
            both = True
            for name in (x,y):
                d = radius(r[name]["payoff"],s[name]["payoff"])
                inside = d is not None and d<=g
                c[name+"_inside"] += int(inside)
                c[name+"_new_support"] += int(d is None)
                both &= inside
            joint &= both
            c["both"+v] += int(both)
            ok = lower_shortfall(s[x],s[y])
            c["violation"+v] += int(not ok)
            require(ok or not both,"covered counterexample")
            require(s[x]["calls"]>=s[y]["calls"],"prefix calls")
        if selected:
            c["any_change"] += 1
            c["whole_task_inside"] += int(joint)
    return c


def score(assets,lock,worlds,choices):
    require(lock==read(HERE,"choices.json"),"selection lock")
    ctx,_,own,_,model,extra,_,impl,_ = assets
    rows,reports = {},{}
    for name in ("learned","independent"):
        law = own if name=="learned" else impl.context.load_independent(extra,model["n_grid"])
        rows[name] = [evaluations(ctx,p,law,model,z) for p,z in zip(worlds,choices,strict=True)]
        values = {k:[r[k] for r in rows[name]] for k in choices[0] if not k.startswith("edit")}
        reports[name] = describe(values,impl.w.summary)
        print(name,[reports[name]["changes"]["primary"+v]["checks"] for v in VERSIONS],flush=True)
    passes = all(r["changes"]["primary"+v]["passed"] for r in reports.values() for v in VERSIONS)
    audits = {}
    for name,g in (("primary",2),("free",1)):
        pairs = [(r,s) for r,s in zip(rows["learned"],rows["independent"],strict=True)
                 if r[name] is not r["parent"]]
        audits[name] = coverage([u for u,_ in pairs],[v for _,v in pairs],g)
        require(len(pairs)==lock["tree_counts"][name],"selected")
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
