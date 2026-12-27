"""Matched and incremental pricing on earlier clocks and immutable cases."""
from collections import Counter
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_prior_clock8.schedule import VIEWS,MAIN,ratio
from ..direct_cancel_prior_clock8.evaluate import (READ,BYTE,UNIT,TABLES,SCOPES,ORDERS,PANELS,
                                                  LOCAL,CHARGES,status,support,loss)
from .replay import TAGS,block
from .blend import MODES,gains


def tally(tools,tape):
    totals = {v:{tag:[0]*len(MODES) for tag in TAGS} for v in VIEWS}
    fixed = {v:{k:0 for k in TABLES} for v in VIEWS}
    count = Counter()
    seen = set()
    for key,p,raw,paid in tape:
        check(key not in seen,"duplicate")
        seen.add(key)
        y = status(tools,key)
        support(p,y)
        check(paid is None or paid==y,"status")
        scores = [[loss(row,y) for row in entries] for entries in block(raw)]
        for v in VIEWS if paid is not None else ("all",):
            count[v] += 1
            for name,table in TABLES.items():
                fixed[v][name] += loss(table[p],y)
            for tag,vals in zip(TAGS,scores,strict=True):
                total = totals[v][tag]
                for i,cost in enumerate(vals):
                    total[i] += cost
    return dict(totals=totals,fixed=fixed,count=count)


def expectations(obs,v):
    G,H = [F(0)]*4,[F(0)]*4
    for (first,t,m,u),count in obs.items():
        if v=="paid" and t>=8:
            continue
        for j,(g,h) in enumerate(gains(first,t,m,u)):
            G[j] += g*count
            H[j] += h*count
    difference = (G[2]-H[2]-G[3]+H[3])/2
    check(difference>=0,"regret")
    return G,H,difference


def panel(parts,meta,prior,additional):
    bill = prior["arms"]
    paid,n = prior["paid"],prior["events"]
    check(paid==sum(p["count"]["paid"] for p in parts),"reads")
    check(n==sum(p["count"]["all"] for p in parts),"audit")
    arms = {}
    for tag in TAGS:
        base = bill[tag]
        extra = sum(r["extra"][tag] for r in additional)
        check(base["wire"]*56==extra*644,"load")
        horizon = sum((x[tag] for x in meta),Counter())
        views = {}
        for v in VIEWS:
            old = base["views"][v]
            values = [sum(item) for item in zip(*(r["totals"][v][tag] for r in parts),strict=True)]
            check(values[0]==old["loss"],"pooled")
            if tag==LOCAL[tag]:
                check(min(values)==max(values),"no remote")
            G,H,regret = expectations(horizon,v)
            check(G[0]==F(*old["shared"]) and H[0]==F(*old["harm"]),"original analytical effects")
            threshold = ratio(regret/extra) if extra else None
            delta = [values[0]-x for x in values]
            check(old["net"][0]==sum(r["fixed"][v]["default"] for r in parts)-values[0]
                  -paid*READ-base["wire"]*BYTE,"default")
            vs_local = old["local"]+delta[3]
            against = [x+delta[3] for x in old["net"]]
            views[v] = dict(loss=values,local=vs_local,net=against,
                robust_pool=delta[3],robust_half=values[1]-values[3],
                exact_robust=values[3]-values[2],
                exact_robust_after_extension=values[3]-values[2]-extra*BYTE,
                threshold=threshold,shared=list(map(ratio,G)),harm=list(map(ratio,H)),
                census=against[0]-2000*READ*len(parts),
                fill=against[0]-(n-paid)*READ if v=="all" else None)
        ok = {j:all(min(x["robust_pool"],x["robust_half"])>0 and
                  min(x["local"],*x["net"])>base["setup"][j]*BYTE
                  for x in views.values()) for j in CHARGES}
        arms[tag] = dict(wire=base["wire"],setup=base["setup"],extra=extra,views=views,success=ok)
    return dict(events=n,paid=paid,arms=arms)


def audit(tools,traces,counts,previous,extra):
    result = {}
    observed = 0
    for order in ORDERS:
        checked = {}
        for side in PANELS:
            name = order+"/"+side
            record = tally(tools,traces[name])
            observed += record["count"]["all"]
            checked[name] = record
        for tag,members in SCOPES.items():
            arms = [order+"/"+s for s in members]
            key = order+"/"+tag
            result[key] = panel([checked[v] for v in arms],[counts[v] for v in arms],
                                previous[key],[extra[v] for v in arms])
    check(observed==22208,"coverage")
    return dict(scenarios=result,primary=MAIN,modes=list(MODES),audit_calls=observed,
                success=all(v["arms"][MAIN]["success"]["cold"] for v in result.values()))
