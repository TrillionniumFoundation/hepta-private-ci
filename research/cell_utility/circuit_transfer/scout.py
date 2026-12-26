"""A calibration-only rollback rule, with a separate prefix-bounded execution check."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import bridge as br
from bridge_trial import CONTROLS
from grow_trial import average, dump
from probe_build import studies
from teachers import HERE, NAMES, require

LOCK = "c991210b4ce4bcabeca0023290034392f5b46bb91d643245abe2372520110113"
MAIN = (0,8,32,128)
ALL = (*MAIN,512,"all")
PICKS = ("rollback","filter","new_only","long_rollback","long_filter","fixed","frozen")
NOISE = (Q(0), Q(1,100), Q(1,10), Q(1,2), Q(1))


def calibration(study,name):
    examples = study.collect(name,1)
    p = br.panel(study,name,1)
    p.group["full"] = br.weights(examples,study.cluster,np.ones(len(examples),bool))
    return p


def prefix_pick(evidence, *, stop, protect):
    best = None
    progress = []
    for n,new,old in evidence:
        if not progress:
            require(n==0,"missing frozen baseline")
            reference = old
        require(len(progress)<len(ALL) and n==ALL[len(progress)] and
                0<=new<=1 and 0<=old<=1,"sequence")
        progress.append(n)
        if protect and old<reference:
            if stop:
                break
            continue
        if best is None or new>best[0]:
            best = new,n
    require(best is not None,"empty path")
    return dict(retain=best[1],observed=progress[-1],scans=len(progress))


def exact_path(z,t,x,y,sizes):
    g = z.T@z
    w0 = br.factor(g+4*np.eye(br.D),z.T@t)
    a = br.ALPHAS["soft"]*g+4*np.eye(br.D)
    b = a@w0
    start = 0
    for k in sizes:
        end = len(x) if k=="all" else k
        require(start<=end<=len(y)==len(x),"prefix")
        u,v = x[start:end],y[start:end]
        a += u.T@u
        b += u.T@v
        yield k,br.quantize(br.factor(a,b) if end else w0)
        start = end


def probe(path,old,new):
    for n,w in path:
        yield n,new.measure(w)["full"],sum(v.measure(w)["full"] for v in old)/len(old)


def choose(data,cal_old,cal_new,models):
    z,t,x,y = data[:4]
    path = dict(exact_path(z,t,x,y,ALL))
    require(all(np.array_equal(v,models[k]["soft"]) for k,v in path.items()),"published path")
    ratings = list(probe(path.items(),cal_old,cal_new))
    picks = {}
    for name,budget,stop,protect in (("rollback",MAIN,True,True),("filter",MAIN,False,True),
                                    ("new_only",MAIN,False,False),("long_rollback",ALL,True,True),
                                    ("long_filter",ALL,False,True)):
        decision = prefix_pick(ratings[:len(budget)],stop=stop,protect=protect)
        picks[name] = decision
        if stop:
            # Repeat using only the requested prefix. Never draw or rate a later batch after stopping.
            limit = decision["observed"]
            limit = len(y) if limit=="all" else limit
            check = probe(exact_path(z,t,x[:limit],y[:limit],budget),cal_old,cal_new)
            require(prefix_pick(check,stop=True,protect=True)==decision,"nonlocal stop")
    picks.update(fixed=dict(retain=128,observed=128,scans=0),
                 frozen=dict(retain=0,observed=0,scans=0))
    return dict(training=len(y),old_rows=sum(len(v.y) for v in cal_old),new_rows=len(cal_new.y),
                labels=sha256(dump([v.sample for v in (*cal_old,cal_new)])).hexdigest(),
                ratings=ratings,picks=picks)


def stage(tau,tele):
    source = (HERE/"bridge_lock.json").read_bytes()
    require(sha256(source).hexdigest()==LOCK,"parent")
    parent = json.loads(source)
    for k,h in parent["files"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest()==h,"parent version")
    material = studies(tau,tele)
    train = br.panels(material,0)
    cal = {(s,i):calibration(study,name) for s,study in material.items() for i,name in enumerate(NAMES)}
    for key,p in cal.items():
        require(set(p.sample).isdisjoint(train[key].sample),"calibration overlap")
    decisions,bank = {},{}
    for tag,golden in parent["training"].items():
        s,h,i = tag.rsplit("_",2)
        args = (s,int(h),int(i))
        old,key,_ = br.roles(*args)
        data = br.prep(train,*args)
        models,receipt = br.fit(*data)
        require(dump(receipt)==dump(golden),"frozen training")
        decisions[tag] = choose(data,[cal[k] for k in old],cal[key],models)
        bank[tag] = models
    inputs = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in ("scout.py","SCOUT_PLAN.md")}
    doc = dump(dict(parent=LOCK,files=inputs,choices=decisions))
    return doc,decisions,bank,material,cal


def mix(active,original,p):
    require(set(active)==set(original) and 0<=p<=1,"routing")
    return {k:(Q(1)-p)*v+p*original[k] if not k.startswith("old_") else
            p*v+(Q(1)-p)*original[k] for k,v in active.items()}


def grades(head,old,new):
    prior = average([v.measure(head) for v in old])
    return {**new.measure(head),**{"old_"+k:v for k,v in prior.items()}}


def judge(v,controls):
    return dict(new=all(v["full"]>controls[k] for k in CONTROLS),
                old=v["old_full"]>=controls["old"])


def score(choices,bank,material,cal):
    test = br.panels(material,2)
    for k,p in cal.items():
        require(set(p.sample).isdisjoint(test[k].sample),"scoring overlap")
    results,control,report = {},{},{}
    for s in br.SCENES:
        parent = json.loads((HERE/("bridge_"+s+".json")).read_bytes())
        for h in range(4):
            values = []
            tag = f"{s}_{h}"
            raw = parent[tag]
            control[tag] = {k:Q(raw["series"]["128"][k][0]) for k in CONTROLS}
            control[tag]["old"] = Q(raw["series"]["128"]["frozen"][1])
            for i in range(4):
                if i==h:
                    continue
                name = f"{tag}_{i}"
                old,_,held = br.roles(s,h,i)
                candidates = choices[name]["picks"]
                selected = {k:v["retain"] for k,v in candidates.items()}
                table = {u:grades(bank[name][u]["soft"],[test[q] for q in old],test[held])
                         for u in set(selected.values())}
                for u,k in ((0,"frozen"),(128,"soft")):
                    require(all(table[u][m]==Q(v) for m,v in raw["main"][str(i)][k].items()),"prior")
                point = {k:table[u] for k,u in selected.items()}
                point.update({"route_"+str(p):mix(table[128],table[0],p) for p in NOISE})
                values.append(point)
            means = {k:average([v[k] for v in values]) for k in values[0]}
            results[tag] = means
            report[tag] = {k:[v["full"],v["old_full"]] for k,v in means.items()}
    top = {k:average([u[k] for u in results.values()]) for k in means}
    wins = {}
    for method in top:
        tests = [judge(row[method],control[k]) for k,row in results.items()]
        wins[method] = dict(new=sum(x["new"] for x in tests),old=sum(x["old"] for x in tests),
                            joint=sum(all(x.values()) for x in tests))
    require(wins["fixed"]["joint"]==4,"original gate")
    return dict(folds=report,means=top,wins=wins,passed=wins["rollback"]["joint"]==len(results))


def run(tau,tele,lock,output=None):
    doc,choices,bank,material,cal = stage(tau,tele)
    if not output:
        with lock.open("xb") as f:
            f.write(doc)
        return
    require(lock.read_bytes()==doc,"selection changed")
    result = score(choices,bank,material,cal)
    result["lock"] = sha256(doc).hexdigest()
    with output.open("xb") as f:
        f.write(dump(result))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
