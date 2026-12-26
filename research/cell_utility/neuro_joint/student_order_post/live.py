"""Expand the final draw only after a common terminal transcript is available."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..student_order_pooled import replay as r
from . import train, solver as opt

m, check, s = opt.m, opt.check, opt.s
a, q, p, u = r.a, r.q, r.p, r.u
MAIN, REVERSE = "post", "reverse"


def late_paths(t,b,x,g):
    check(opt.same_questions(t,b) and not opt.old.w.writing(b))
    def visit(left,right,weight,depth):
        if left.mask:
            correct = int(bool(left.mask & (1<<g)))
            yield weight*m.R,s.REFUSE,depth+1,True
            for answer,prob in ((correct,m.P),(1-correct,m.E)):
                yield from visit(left.children[answer],right.children[answer],weight*prob,depth+1)
        elif left.action == right.action:
            yield weight,left.action,depth,False
        else:
            check(left.action in s.c.env.WRITES and 0<x<1)
            yield weight*x,left.action,depth,False
            yield weight*(1-x),right.action,depth,False
    yield from visit(t,b,F(1),0)


def terminal(host,case,request,receipt,i,row,learned,labels):
    task = case.task
    target = receipt.oid==task.order
    form = q.attach(request.form,receipt.oid)
    projection = q.d.projection(receipt.order,"normal")
    g = s.c.GOALS.index(task.goal)
    trees = [m.b.private.decode(row[k],3,labels[i]) for k in ("policy","default")]
    total, mass, paths = [F(0)]*len(a.FIELDS),F(0),0
    for prob,act,count,refused in late_paths(*trees,F(row["x"]),g):
        args = None
        if act in q.env.WRITES:
            args = q.d.l.propose("learned",learned,act,form,projection)
            check(args and args["order_id"]==receipt.oid)
        if target:
            block = p.branch(host,receipt.grant,task,act,args,count,refused)
            for k,y in enumerate(block):
                total[k] += prob*int(y)
        else:
            check(receipt.grant.uid==task.uid)
            if args is not None:
                check(not q.env.approve(task,receipt.order,act,args))
                total[2] += prob
                total[a.WRONG_ORDER] += prob
            total[1] += prob*(act!=s.REFUSE)
            total[5] += prob*refused
            total[6] += prob*count
            total[7] += prob*(count==3)
            total[9] += prob*(count>0)
        total[a.RIGHT if target else a.MISTAKEN] += prob
        mass += prob
        paths += 1
    check(mass==1 and total[4]==0)
    return tuple(total),paths


def run_kind(host,cases,reqs,learned,reader,choices,proof,labels):
    panel, counts, paths, old = {},Counter(),0,0
    decisions = p.requests([req.form for req in reqs],reader)
    for case,req,d in zip(cases,reqs,decisions,strict=True):
        selection = r.packet(host,d,req,learned,choices)
        _,orders,states,cue,key,_ = selection
        menus = {k:opt.route(proof,states,cue,k==REVERSE) for k in (MAIN,REVERSE)}
        counts["ties"] += menus[MAIN]!=menus[REVERSE]
        counts["eligible"] += any(F(v["x"])>0 for v in menus[MAIN])
        # Freeze all visible choices before involving the respondent and approval checks.
        scores,n = r.evaluate(host,case,req,learned,selection)
        old += n
        target = next(i for i,z in enumerate(orders) if z.oid==case.task.order)
        cache = {}
        for name,items in menus.items():
            group = []
            for j,(z,i,item) in enumerate(zip(orders,states,items,strict=True)):
                tag = (j,root(item))
                if tag not in cache:
                    cache[tag],n = terminal(host,case,req,z,i,item,learned,labels)
                    paths += n
                group.append(cache[tag])
            for channel in u.CHANNELS:
                totals = u.answer(group,target,channel)
                check(totals[2]<=F(proof["certificates"][key]["worst"]))
                scores[f"{channel}/{name}"] = totals
        for k,row in scores.items():
            panel.setdefault(k,[]).append(row)
    return panel,dict(counts,extra_paths=paths,control_paths=old)


def measures(panel,baseline,n):
    draws = np.random.default_rng(24122599).integers(0,n,size=(4000,n))
    results,values = {},{}
    for k,rows in panel.items():
        results[k],values[k] = u.summarize(rows)
        if k in baseline:
            check(all(baseline[k][key]==v for key,v in results[k].items()))
    for key,result in results.items():
        main = values[key.split("/")[0]+"/"+MAIN]
        delta = [v-x for v,x in zip(main,values[key],strict=True)]
        avg = sum(delta)/n
        ci = np.quantile(np.array(delta,float)[draws].mean(1),[.025,.975])
        result["paired"] = dict(delta=float(avg),exact=str(avg),ci=ci.tolist(),
                                wins=sum(x>0 for x in delta),losses=sum(x<0 for x in delta))
    return results


def run(repo):
    start = a.mark()
    lock = train.build(json.loads((train.HERE/"lock.json").read_bytes()))
    folder = train.before.HERE
    old = json.loads((folder/"results.json").read_bytes())
    frozen,fit = train.before.build(repo,json.loads((folder/"lock.json").read_bytes()))
    seed = a.base.slots.prior.parse((folder/"seed.txt").read_bytes())
    previous, learned, _, inputs = fit
    _, _, tools, db_type, reader = inputs
    n = frozen["n"]
    db,cases,packets,data = q.draw(repo,db_type,seed,n,previous)
    check(data==old["inventory"])
    host = q.d.Host(tools,db)
    labels,choices = m.inventory()[1],opt.old.views(frozen["proof"])
    stats,results = {},{}
    for kind in r.KINDS:
        requests = [packet[kind] for packet in packets]
        panel,stats[kind] = run_kind(host,cases,requests,learned,reader,choices,lock,labels)
        check(stats[kind]["control_paths"]==old["stats"][kind]["paths"])
        results[kind] = measures(panel,old["results"][kind],n)
    check(root(db.model_dump())==data["database"] and host.reads==old["reads"])
    checks = dict(bounded=all(F(z["worst"])<=s.LIMIT for z in lock["certificates"].values()),
                  observed=all(F(v["worst_observed"])<=s.LIMIT for x in results.values() for v in x.values()),
                  authorized=all(not v["unauthorized"] for x in results.values() for v in x.values()))
    for arm in (opt.old.MAIN,opt.old.SAFE):
        checks["gain_over_"+arm] = results["name"]["independent/"+arm]["paired"]["ci"][0]>0
    return dict(results=results,stats=stats,checks=checks,passed=all(checks.values()),
                pristine=True,reads=host.reads,elapsed=a.duration(start),
                sources={k:sha256((train.HERE/k).read_bytes()).hexdigest() for k in ("lock.json","live.py")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
