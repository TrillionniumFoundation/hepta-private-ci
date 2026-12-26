"""All ambiguity and unambiguous certificates with pooled or absent terminal marginals."""
from dataclasses import replace
from fractions import Fraction as F
from itertools import product

from ..student_order_dependence import train as prior
from . import witness as w

m, check, s = w.m, w.check, prior.s
MAIN, BLIND, SAFE = "pooled", "unknown_selection", "no_write"
ARMS = ("joint", prior.MAIN, MAIN, BLIND, SAFE)


def universal(menus):
    return {k:tuple(replace(t, risks=(F(w.writing(t.tree)),)*8) for t in v)
            for k,v in menus.items()}


def program(counts, cue, menus, arm):
    base = s.build(counts,cue,menus)
    if arm == MAIN:
        return base
    check(arm == BLIND)
    # Unknown selection can concentrate on any candidate. The mass constraints
    # for each active class are reused with the tighter limit.
    n = len(base.safe)
    return replace(base, matrix=base.matrix[:n]*2, limits=base.limits[:n]+(m.s.LIMIT,)*n,
                   labels=base.labels[:n]+tuple(f"worst,{i}" for i in base.safe))


def clear(labels, cue):
    weights = prior.c.f.prior(cue)
    safe,base = m.b.public.sol.restricted(labels,weights,0)
    tree,open_score = m.s.optimize(labels,weights,3,"open")
    check(not w.writing(base) and open_score>=safe)
    check(m.opt.utility(tree,labels,weights)==open_score)
    mix = {base:F(1)}
    if open_score>safe:
        check(w.writing(tree))
        mix = {base:1-m.s.LIMIT,tree:m.s.LIMIT}
    value = safe + m.s.LIMIT*(open_score-safe)
    check(sum(x*m.opt.utility(t,labels,weights) for t,x in mix.items()) == value)
    return dict(safe=base.code(), unrestricted=tree.code(), safe_value=str(safe),
                open_value=str(open_score), worst=str(w.mass(mix)),
                lower=str(value-F(4,50)), upper=str(value-F(4,50)),
                mix=[[t.code(),str(x)] for t,x in mix.items()])


def decode(table, counts, cue, arm, labels):
    item = table["policies"][arm][m.code(counts,cue)]
    result = {}
    for key,pairs in item["mix"].items():
        i = int(key)
        options = table["frontiers"][f"{i},{cue}"]["frontier"]
        result[i] = {m.b.private.decode(options[j]["tree"],3,labels[i]):F(x) for j,x in pairs}
        check(min(result[i].values())>0 and sum(result[i].values())==1)
    return result


def views(table):
    plans, labels = m.inventory()
    result = {}
    for counts,cue in m.contexts():
        key = m.code(counts,cue)
        actions = {arm:decode(table,counts,cue,arm,labels) for arm in ARMS if arm!=SAFE}
        safe = {}
        for i,num in enumerate(counts):
            if not num:
                continue
            options = table["frontiers"][f"{i},{cue}"]["frontier"]
            node, = [m.b.private.decode(v["tree"],3,labels[i]) for v in options
                     if not any(map(F,v["risks"]))]
            safe[i] = {node:F(1)}
        actions[SAFE] = safe
        result[key] = actions
    for i,cue in product(range(3),m.CUES):
        key = f"{i},{cue}"
        item = table["clear"][key]
        old = m.choose(plans,i,cue,"public3",-1)
        mix = {m.b.private.decode(t,3,labels[i]):F(x) for t,x in item["mix"]}
        safe = {m.b.private.decode(item["safe"],3,labels[i]):F(1)}
        result[key] = {arm:{i:row} for arm,row in zip(ARMS,(old,old,mix,mix,safe),strict=True)}
    return result


def cap(counts, actions, blind):
    weight = {i:w.mass(v) for i,v in actions.items()}
    if sum(counts)==1 or blind:
        return max(weight.values())
    return max(m.P*weight[i]+m.E*weight[j] for i,j,g in w.c.pairs(counts))


def solve(original, other, saved=None):
    menus, info = prior.c.f.frontiers(original["bank"])
    check(other["frontiers"]==original["frontiers"]==info)
    all_trees = universal(menus)
    policies = {"joint":original["certificates"],prior.MAIN:other["certificates"]}
    for arm in (MAIN,BLIND):
        policies[arm] = {}
        for counts,cue in m.contexts():
            key = m.code(counts,cue)
            p = program(counts,cue,all_trees,arm)
            policies[arm][key] = s.proof(p,None if saved is None else saved["policies"][arm][key])
    labels = m.inventory()[1]
    direct = {f"{i},{cue}":clear(labels[i],cue) for i,cue in product(range(3),m.CUES)}
    table = dict(frontiers=info,policies=policies,clear=direct)
    examples = {}
    groups = views(table)
    risks, losses = {}, {}
    for key,group in groups.items():
        numbers = tuple(map(int,key.split(",")))
        unique = len(numbers)==2
        counts = tuple(int(k==numbers[0]) for k in range(3)) if unique else numbers[:3]
        costs = {}
        for arm,options in group.items():
            bound = cap(counts,options,arm==BLIND)
            costs[arm] = str(bound)
            if arm in (MAIN,BLIND,SAFE):
                check(bound<=m.s.LIMIT)
            if arm in (MAIN,BLIND):
                audit = direct[key] if unique else policies[arm][key]
                check(bound==F(audit["worst"]))
        risks[key] = costs
        if unique:
            i,cue = numbers
            mix = group[prior.MAIN][i]
            V = sum(x*m.opt.utility(t,labels[i],prior.c.f.prior(cue)) for t,x in mix.items())-F(4,50)
            loss = V-F(direct[key]["lower"])
        else:
            loss = F(policies[prior.MAIN][key]["lower"])-F(policies[MAIN][key]["lower"])
        check(loss>=0 or (unique and cue==-1))
        losses[key] = str(loss)
    for key,selected in (("0,2,0,-1",[(1,m.P),(1,m.E)]),("0,1",[(0,F(1))])):
        report = [w.construct(groups[key][prior.MAIN][i],p) for i,p in selected]
        check(sum(F(r["achieved"]) for r in report)>m.s.LIMIT)
        examples[key] = report
    summary = {}
    for kind,amount in (("multiple",155),("single",15)):
        records = [k for k in risks if (k.count(",")==3)==(kind=="multiple")]
        check(len(records)==amount)
        summary[kind] = dict(size=amount, cost_count=sum(F(losses[k])>0 for k in records),
                             max_loss=str(max(F(losses[k]) for k in records)),
                             min_loss=str(min(F(losses[k]) for k in records)),
                             above={arm:sum(F(risks[k][arm])>m.s.LIMIT for k in records)
                                    for arm in ARMS})
    out = dict(table,risks=risks,losses=losses,summary=summary,examples=examples)
    check(saved is None or saved==out)
    return out
