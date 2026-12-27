"""Recover earlier activation paths without relying on hidden labels."""
from collections import Counter
from fractions import Fraction as F
from struct import pack
from prefix import root
from ..direct_repeated.study import check
from ..direct_compose_rank.candidate import frame
from ..direct_compose_exit.force import Controller,raw
from ..direct_compose_exit.schedule import cohort,replay
from .request import dispatch,MODES


def provider(group):
    activated = set()
    def ask(i,kind):
        if kind in ("meta","attached"):
            check(i not in activated,"already activated")
            activated.add(i)
            c = group[i]
            base = frame(c,"local")
            return base+pack(">I",len(c.delta)) if kind=="attached" and c.rows else base
        check(i in activated,"access before activation")
        body = group[i].delta
        if kind=="raw":
            return body
        if kind=="framed":
            return pack(">I",len(body))+body
        check(kind=="length","request")
        return pack(">I",len(body))
    return ask


def ordering(seal,prior,scheme):
    if scheme=="adaptive":
        first = seal["first"]
        default = next(i for i in prior if i!=first)
        def second(metadata):
            return seal["table"].get(pack(">BBB",*metadata).hex(),default)
        return first,second
    check(scheme in ("prior","fixed"),"order")
    a,b,_ = prior if scheme=="prior" else seal["fixed"]
    return a,lambda metadata:b


def path(ctrl,rule,order,group):
    first,lookup = order
    second = lookup(raw(group[first]))
    perm = (first,second,3-first-second)
    winner,orig = replay(group,rule,ctrl,perm)
    active = perm[:orig["calls"]]
    cost = {}
    for mode in MODES:
        senders,value,row = dispatch(ctrl,rule,mode,order,provider(group))
        check((senders,value)==(active,winner),"changed prefix or result")
        check(row["writes"]==orig["writes"],"changed replay")
        row["win"] += row["bytes"]<orig["exact_bytes"]
        row["loss"] += row["bytes"]>orig["exact_bytes"]
        row["no_delta"] += not row["state_queries"]
        cost[mode] = row
    return active,winner,orig,cost


def totals(groups,ctrl,rule,scheme,seal,baseline):
    order = ordering(seal,ctrl.order,scheme)
    old = Counter()
    summary = {mode:Counter() for mode in MODES}
    audit = []
    for group in groups.values():
        active,winner,orig,by_mode = path(ctrl,rule,order,group)
        old.update(orig)
        audit.append((active,winner))
        for mode,cost in by_mode.items():
            summary[mode].update(cost)
    for key in ("calls","writes","query","delta","replies","metadata","dispatch","exact_bytes"):
        check(old[key]==baseline.get(key,0),"baseline mismatch")
    size = seal["table_bytes"] if scheme=="adaptive" else 0
    for mode,cost in summary.items():
        cost["saved"] = old["exact_bytes"]-cost["bytes"]
        cost["runs"] = {str(n):F(n*cost["bytes"]+size,n) for n in (1,10,100)}
    return dict(groups=len(groups),replay=root(audit),baseline=old,table=size,cost=summary)


def study(archive,d,engine,old,seals,report,reverse):
    groups = cohort(archive,d,engine,False,reverse)
    ctrl = Controller(old)
    plans = {}
    for rule in ("majority","both","state_normal"):
        seal = seals["rules"][rule]["optimum"]
        baseline = report["rules"][rule]["deployed"]
        plans[rule] = {scheme:totals(groups,ctrl,rule,scheme,seal,baseline[scheme])
                       for scheme in ("prior","fixed","adaptive")}
    return plans
