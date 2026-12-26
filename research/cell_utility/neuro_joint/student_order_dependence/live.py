"""Account-paired independent and adverse-option diagnostics with frozen menus."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..student_order_trees import live as prior
from . import train

check, s, m, MAIN = train.check, train.s, train.m, train.MAIN
a, q, st, p, util = prior.a, prior.q, prior.st, prior.p, prior.before


def audit(host, case, req, decision, learned, plans, menus, risk):
    uid, roster, cue = st.authorize(host, req.form, decision, learned)
    client = st.s.Client(uid,roster,roster,req,host,learned)
    choices = [z for z in client.read(roster) if st.s.match(req,z.order)]
    statuses = [min(2,q.gen.STATES.index(z.order.status)) for z in choices]
    counts = tuple(statuses.count(i) for i in range(3))
    key = m.code(counts,cue) if len(choices)>1 else None
    active = {name:g[key] for name,g in menus.items()} if key else {}
    # Agreement and task checks belong to the local host after the menu is fixed.
    check(uid==case.task.uid)
    target = next(i for i,z in enumerate(choices) if z.oid==case.task.order)
    bank = {k:[] for k in ("half", *menus)}
    paths = Counter()
    for z in choices:
        pair = {}
        for arm in ("public3","safe3"):
            pair[arm],n = a.terminal(host,req,z,case.task,cue,learned,plans,arm)
            paths["control"] += n
        bank["half"].append(util.blend(pair,F(1,2) if key else F(1)))
        for name in menus:
            if key:
                row,n = prior.run_menu(host,req,z,case.task,cue,learned,active[name])
                paths[name] += n
            else:
                row = bank["half"][-1]
            bank[name].append(row)
    rows = {}
    for name,group in bank.items():
        for channel in util.CHANNELS:
            row = util.answer(group,target,channel)
            check(row[2]<=(F(risk[key][name]) if key else m.s.LIMIT))
            rows[f"{channel}/{name}"] = row
    return key, paths, rows


def run(repo):
    start = a.mark()
    lock = train.build(json.loads((train.HERE/"lock.json").read_bytes()))
    original = json.loads((train.previous.HERE/"lock.json").read_bytes())
    prior_scores = json.loads((train.previous.HERE/"results.json").read_bytes())
    menus = {arm:{m.code(c,i):s.menu(data,c,i) for c,i in m.contexts()}
             for arm,data in (("joint",original),(MAIN,lock))}
    frozen = json.loads((a.base.HERE/"lock.json").read_bytes())
    check(all(frozen[k]==v for k,v in a.base.stamp().items()))
    previous, learned, models, inputs = a.base.load(repo)
    check(root((learned,models))==frozen["evidence"])
    _, plans, tools, db_type, reader = inputs
    seed = a.base.slots.prior.parse((a.base.HERE/"seed.txt").read_bytes())
    n = q.gen.N
    db, cases, packets, inventory = q.draw(repo,db_type,seed,n,previous)
    check(inventory==json.loads((a.base.HERE/"results.json").read_bytes())["inventory"])
    host = q.d.Host(tools,db)
    requests = [z["name"] for z in packets]
    decisions = p.requests([req.form for req in requests],reader)
    paths, counts, panel = Counter(), Counter(), {}
    for case,req,d in zip(cases,requests,decisions,strict=True):
        key, usage, rows = audit(host,case,req,d,learned,plans,menus,lock["risks"])
        if key:
            counts[key] += 1
        paths.update(usage)
        for k,v in rows.items():
            panel.setdefault(k,[]).append(v)
    check(root(db.model_dump())==inventory["database"] and host.reads==4*n)
    check(paths["control"]==prior_scores["control_paths"] and paths["joint"]==prior_scores["extra_paths"])
    check(sum(counts.values())==inventory["duplicate_names"])
    results, values = {}, {}
    for k,rows in panel.items():
        results[k], values[k] = util.summarize(rows)
        if k in prior_scores["results"]:
            check(all(prior_scores["results"][k][name]==v for name,v in results[k].items()))
    draws = np.random.default_rng(24122597).integers(0,n,size=(4000,n))
    for key, scores in values.items():
        main = values[key.split("/")[0]+"/"+MAIN]
        diff = [x-y for x,y in zip(main,scores,strict=True)]
        avg = sum(diff)/n
        ci = np.quantile(np.array(diff,float)[draws].mean(1),[.025,.975])
        results[key]["paired"] = dict(delta=float(avg), exact=str(avg), ci=ci.tolist(),
                                      wins=sum(v>0 for v in diff), losses=sum(v<0 for v in diff))
    violation_counts = {arm:sum(n for key,n in counts.items() if F(lock["risks"][key][arm])>m.s.LIMIT)
                        for arm in ("half","joint",MAIN)}
    checks = dict(bounded=F(lock["summary"]["comparisons"][MAIN]["worst"])<=m.s.LIMIT,
                  observed=all(F(v["worst_observed"])<=m.s.LIMIT for v in results.values()),
                  authorized=all(v["unauthorized"]==0 for v in results.values()))
    return dict(results=results, gate=dict(checks=checks, passed=all(checks.values())),
                contexts=len(counts), reads=host.reads, paths=dict(paths), pristine=True,
                accounts_with_possible_violation=violation_counts, elapsed=a.duration(start),
                sources={k:sha256((train.HERE/k).read_bytes()).hexdigest()
                         for k in ("lock.json","live.py","../student_multiorder/results.json")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
