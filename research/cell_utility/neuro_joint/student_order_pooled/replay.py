"""Prospective application to synthetic users. No access to true goals during selection."""
from collections import Counter
from fractions import Fraction as F
import json

import numpy as np

from prefix import root
from ..student_order_dependence import live as prior
from . import solver as s

m, check = s.m, s.check
a, q, p, st, u = prior.a, prior.q, prior.p, prior.st, prior.util
KINDS = ("name","variant")


def packet(host, decision, request, learned, choices):
    uid, roster, cue = st.authorize(host,request.form,decision,learned)
    client = st.s.Client(uid,roster,roster,request,host,learned)
    selected = [z for z in client.read(roster) if st.s.match(request,z.order)]
    states = [min(2,q.gen.STATES.index(z.order.status)) for z in selected]
    check(1<=len(states)<=4)
    check(request.kind!="variant" or len(states)==1)
    counts = tuple(states.count(i) for i in range(3))
    key = m.code(counts,cue) if len(states)>1 else f"{states[0]},{cue}"
    return uid,selected,states,cue,key,choices[key]


def evaluate(host, case, request, learned, selection):
    uid, selected, states, cue, key, menu = selection
    check(uid==case.task.uid)
    target = next(i for i,z in enumerate(selected) if z.oid==case.task.order)
    branches, paths = {arm:[] for arm in s.ARMS},0
    for z,i in zip(selected,states,strict=True):
        cache = {}
        for arm in s.ARMS:
            total = [F(0)]*len(a.FIELDS)
            for tree,x in menu[arm][i].items():
                if tree not in cache:
                    probs = {i:{tree:F(1)}}
                    cache[tree],n = prior.prior.run_menu(host,request,z,case.task,cue,learned,probs)
                    paths += n
                total = [y+x*v for y,v in zip(total,cache[tree],strict=True)]
            branches[arm].append(tuple(total))
    responses = {}
    for arm,group in branches.items():
        for channel in u.CHANNELS:
            row = u.answer(group,target,channel)
            check(not row[4] and not row[10] and not row[11] and not row[13])
            check(row[2]<=m.s.LIMIT)
            responses[f"{channel}/{arm}"] = row
    return responses,paths


def paired(panel, n):
    draws = np.random.default_rng(24122598).integers(0,n,size=(4000,n))
    results, values = {}, {}
    for k,rows in panel.items():
        results[k],values[k] = u.summarize(rows)
    for key,item in results.items():
        main = values[key.split("/")[0]+"/"+s.MAIN]
        delta = [x-y for x,y in zip(main,values[key],strict=True)]
        estimate = sum(delta)/n
        interval = np.quantile(np.array(delta,float)[draws].mean(1),[.025,.975])
        item["paired"] = dict(delta=float(estimate), exact=str(estimate), ci=interval.tolist(),
                              wins=sum(x>0 for x in delta), losses=sum(x<0 for x in delta))
    return results


def simulate(repo, seed, n, fit, proof):
    previous, learned, models, inputs = fit
    _, _, tools, db_type, reader = inputs
    third = a.base.slots.prior.parse((a.base.HERE/"seed.txt").read_bytes())
    dev = seed==q.gen.DEV and n==8
    check(dev or len({z[:24] for z in (*previous,third,q.gen.DEV,seed)})==5)
    db, cases, packets, inventory = q.draw(repo,db_type,seed,n,previous)
    if not dev:
        old = "synth-"+third[:24]
        check(all(old not in uid and old not in item.email for uid,item in db.users.items()))
        check(all(old not in oid for oid in db.orders))
    choices = s.views(proof)
    host = q.d.Host(tools,db)
    results, stats = {}, {}
    for kind in KINDS:
        reqs = [packet[kind] for packet in packets]
        decisions = p.requests([req.form for req in reqs],reader)
        panel, paths, contexts = {},0,Counter()
        for case,request,decision in zip(cases,reqs,decisions,strict=True):
            selection = packet(host,decision,request,learned,choices)
            outcomes,calls = evaluate(host,case,request,learned,selection)
            contexts[selection[4]] += 1
            paths += calls
            for key,row in outcomes.items():
                panel.setdefault(key,[]).append(row)
        results[kind] = paired(panel,n)
        mult = sum(v for k,v in contexts.items() if k.count(",")==3)
        check(mult==(inventory["duplicate_names"] if kind=="name" else 0))
        possible = {arm:sum(v for k,v in contexts.items() if F(proof["risks"][k][arm])>m.s.LIMIT)
                    for arm in s.ARMS}
        stats[kind] = dict(ambiguities=mult,contexts=len(contexts),paths=paths,possible=possible)
    check(host.reads==4*n*len(KINDS) and root(db.model_dump())==inventory["database"])
    change = results["name"]["independent/"+s.SAFE]["paired"]
    checks = dict(exact=all(not item["above"][s.MAIN] for item in proof["summary"].values()),
                  observed=all(F(v["worst_observed"])<=m.s.LIMIT for r in results.values() for v in r.values()),
                  authorized=all(not v["unauthorized"] for r in results.values() for v in r.values()),
                  improvement=change["delta"]>0, lower_positive=change["ci"][0]>0)
    return dict(results=results, inventory=inventory, stats=stats, checks=checks, passed=all(checks.values()),
                reads=host.reads, pristine=True, excluded_three_prior_seeds=not dev)
