"""On-device public-tree replay, preserving the original independent approval checker."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..student_order_mix import live as before
from . import solver as sol, train

m, check = sol.m, sol.check
a, st, q, p = before.a, before.st, before.q, before.p
KEY = "joint"


def run_menu(host, req, choice, task, cue, learned, menu):
    status = q.gen.STATES.index(choice.order.status)
    total, calls = [F(0)]*len(a.FIELDS), 0
    for tree, mass in menu[min(2,status)].items():
        # One fixed tree is evaluated in each call. No rounding its outer probability.
        current = {(status,i):{"public3":{tree:F(1)}} for i in range(4)}
        out, n = a.terminal(host, req, choice, task, cue, learned, current, "public3")
        total = [t+mass*int(x)/p.SCALE for t,x in zip(total,out,strict=True)]
        calls += n
    return tuple(total), calls


def replay(host, case, req, decision, learned, plans, menus, certs, prior):
    uid, roster, cue = st.authorize(host, req.form, decision, learned)
    reader = st.s.Client(uid, roster, roster, req, host, learned)
    orders = [z for z in reader.read(roster) if st.s.match(req, z.order)]
    statuses = [min(2,q.gen.STATES.index(z.order.status)) for z in orders]
    counts = tuple(statuses.count(i) for i in range(3))
    key = m.code(counts, cue) if len(orders)>1 else None
    menu = menus[key] if key else None
    rates = (m.route(counts, cue, prior) if key else {k:(F(1),)*3 for k in m.ARMS})
    check(uid == case.task.uid)
    # All actions are now frozen. The simulator supplies the hidden goal and confirmation.
    target = next(i for i,z in enumerate(orders) if z.oid == case.task.order)
    bank, joint, calls, fresh = [], [], 0, 0
    for z in orders:
        row = {}
        for name in ("public3","safe3"):
            row[name], n = a.terminal(host, req, z, case.task, cue, learned, plans, name)
            calls += n
        bank.append(row)
        if key:
            weighted, n = run_menu(host, req, z, case.task, cue, learned, menu)
            joint.append(weighted)
            fresh += n
        else:
            joint.append(before.blend(row,F(1)))
    schedule = {k:[before.blend(row,x[i]) for row,i in zip(bank,statuses,strict=True)]
                for k,x in rates.items()}
    schedule[KEY] = joint
    result = {}
    for name,branches in schedule.items():
        for channel in before.CHANNELS:
            values = before.answer(branches, target, channel)
            if name == KEY:
                limit = F(certs[key]["worst"]) if key else m.s.LIMIT
                check(values[2]<=limit<=m.s.LIMIT)
            result[f"{channel}/{name}"] = values
    return result, calls, fresh, key


def run(repo):
    start = a.mark()
    lock = train.build(json.loads((train.HERE/"lock.json").read_bytes()))
    old = json.loads((before.train.HERE/"results.json").read_bytes())
    prior = json.loads((before.train.HERE/"lock.json").read_bytes())["certificates"]
    menus = {m.code(c,i):sol.menu(lock,c,i) for c,i in m.contexts()}
    frozen = json.loads((a.base.HERE/"lock.json").read_bytes())
    check(all(frozen[k] == v for k,v in a.base.stamp().items()))
    data = json.loads((a.base.HERE/"results.json").read_bytes())
    previous, learned, models, inputs = a.base.load(repo)
    check(root((learned,models)) == frozen["evidence"])
    _, plans, tools, db_type, reader = inputs
    seed = a.base.slots.prior.parse((a.base.HERE/"seed.txt").read_bytes())
    n = q.gen.N
    db, cases, packets, inventory = q.draw(repo,db_type,seed,n,previous)
    check(inventory == data["inventory"])
    host = q.d.Host(tools,db)
    requests = [z["name"] for z in packets]
    decisions = p.requests([req.form for req in requests], reader)
    counts, paths, new_paths, panel = Counter(), 0, 0, {}
    for case,req,d in zip(cases,requests,decisions,strict=True):
        outcomes, used, extra, key = replay(host,case,req,d,learned,plans,menus,lock["certificates"],prior)
        if key:
            counts[key] += 1
        paths += used
        new_paths += extra
        for k,row in outcomes.items():
            panel.setdefault(k,[]).append(row)
    check(dict(counts)==old["contexts"] and host.reads==4*n and paths==old["paths"])
    check(root(db.model_dump()) == inventory["database"])
    results, values = {}, {}
    for k, rows in panel.items():
        results[k], values[k] = before.summarize(rows)
        if k in old["results"]:
            check(all(old["results"][k][name]==v for name,v in results[k].items()))
    draws = np.random.default_rng(24122596).integers(0,n,size=(4000,n))
    for k, rows in values.items():
        main = values[k.split("/")[0]+"/"+KEY]
        changes = [v-u for v,u in zip(main,rows,strict=True)]
        avg = sum(changes)/n
        ci = np.quantile(np.array(changes,float)[draws].mean(1),[.025,.975])
        results[k]["paired"] = dict(delta=float(avg), exact=str(avg), ci=ci.tolist(),
                                    wins=sum(x>0 for x in changes),losses=sum(x<0 for x in changes))
    main = results["independent/classes"]["paired"]
    checks = dict(gain=main["delta"]>0, interval=main["ci"][0]>0,
                  bounded=F(lock["summary"]["worst"])<=m.s.LIMIT,
                  observed=all(F(v["worst_observed"])<=m.s.LIMIT for k,v in results.items()
                               if k.endswith("/"+KEY)),
                  authorized=all(not row["unauthorized"] for row in results.values()))
    return dict(results=results, gate=dict(checks=checks, passed=all(checks.values())),
                control_paths=paths, extra_paths=new_paths, reads=host.reads, contexts=len(counts),
                pristine=True, elapsed=a.duration(start),
                sources={k:sha256((train.HERE/k).read_bytes()).hexdigest()
                         for k in ("lock.json","live.py","../student_multiorder/results.json")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
