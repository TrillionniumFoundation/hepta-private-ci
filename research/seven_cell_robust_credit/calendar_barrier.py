"""Post-release test of one-step selection limits. No call to this module selects an agent."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits
from calendar_graph import ANCHOR,CONTROLS,edge,mutate,panel
from fremont_reference import recorded
from scale_audit import check


def summary(rec):
    loss,hits = [sum(v[i] for v in rec["scores"].values()) for i in (0,1)]
    early = sum(rec["partial"][:6])
    check(loss==sum(rec["partial"]))
    return loss,hits,early,loss-early


def constraint(rows,index):
    # L_i - b H_i <= L_j - b H_j is required, ties always favor the candidate here.
    loss,hits,early,late = rows[index]
    lower,upper = F(0),None
    dominated = False
    for l,h,x,y in rows:
        dominated |= l<=loss and h>=hits and (l,h)!=(loss,hits)
        if hits>h:
            lower = max(lower,F(loss-l,hits-h))
        if hits<h:
            t = F(loss-l,hits-h)
            upper = min(t,upper) if upper is not None else t
        if hits==h and loss>l:
            lower,upper = F(1),F(0)
    viable = upper is None or lower<=upper
    if viable:
        check(all(loss-l<=lower*(hits-h) for l,h,_,_ in rows))
    return lower,upper,viable,dominated


def policy(tables,beta):
    code = ANCHOR
    seq = []
    for year in range(2020,2025):
        rows = tables[year,code]
        i = min(range(6),key=lambda j:rows[j][0]-beta*rows[j][1])
        seq.append(i)
        code = mutate(code)[i]
    return tuple(seq)


def examine(seq,tables,effects,refs):
    code = ANCHOR
    loss = hits = run = longest = 0
    limit = F()
    ceiling = None
    status = True
    fail = Counter()
    steps = []
    seen = 0
    for y,i in enumerate(seq,2020):
        rows = tables[y,code]
        l,h,x,z = rows[0]
        a,b,c,d = rows[i]
        lo,hi,ok,dom = constraint(rows,i)
        limit = max(limit,lo)
        if hi is not None:
            ceiling = min(ceiling,hi) if ceiling is not None else hi
        child = mutate(code)[i]
        delta,m,n = effects[y+1,code,i]
        loss += m
        hits += n
        status &= m<=refs[y+1]["E0"][0]
        run = run+1 if delta[-1] else 0
        longest = max(longest,run)
        seen += min(delta[0],0)
        fail.update(dict(no_current_weight=int(not ok),dominated=int(dom),early_increase=int(c>x),
                         early_nonstrict=int(i>0 and c>=x),current_increase=int(a>l),
                         current_hit_drop=int(b<h),future_increase=int(delta[0]<0)))
        steps.append([c-x,d-z,a-l,b-h,m,n,delta[0],delta[1]])
        code = child
    pass_all = longest>=2 and status and all(
        loss<sum(v[k][0] for v in refs.values()) and hits>=sum(v[k][1] for v in refs.values())
        for k in CONTROLS)
    fixed = ceiling is None or limit<=ceiling
    return dict(sequence="".join(map(str,seq)),loss=loss,hits=hits,passed=pass_all,flags=fail,
                consecutive=longest,fixed_weight=fixed,steps=steps,future_concession=-seen,
                max_early=max(max(0,x[0]) for x in steps),max_current=max(max(0,x[2]) for x in steps))


def run(original,trial):
    old = recorded("calendar_graph2025.json")
    graph = {ANCHOR}
    tables,effects,refs = {},{},{}
    for year in range(2020,2026):
        current = {k for parent in graph for k in mutate(parent)} if year>2020 else graph
        required = {k for parent in current for k in mutate(parent)} if year<2025 else current
        facts,ref,stamp = panel(year,required,original,trial)
        check(old["by_year"][str(year)]["digest"]==stamp)
        if year>2020:
            refs[year] = ref
            for p in graph:
                for i,c in enumerate(mutate(p)):
                    l,h,_,_ = summary(facts[c])
                    effects[year,p,i] = (edge(facts[p],facts[c]),l,h)
        if year<2025:
            for p in current:
                tables[year,p] = [summary(facts[c]) for c in mutate(p)]
        graph = current
    paths = [examine(seq,tables,effects,refs) for seq in product(range(6),repeat=5)]
    passed = [p for p in paths if p["passed"]]
    check(len(passed)==old["counts"]["fixed_controls"] and passed)
    check(min(p["loss"] for p in passed)==old["best"]["fixed_controls"][0])
    def count(group):
        available = {k:sum(p["flags"][k]==0 for p in group) for k in group[0]["flags"]}
        return dict(paths=len(group),constant=sum(p["fixed_weight"] for p in group),none=available)
    keys = ("max_early","max_current","future_concession")
    best = {k:min((p[k],p["sequence"]) for p in passed) for k in keys}
    menu = {}
    for beta in (0,1,2,4,8,16,20,32):
        seq = policy(tables,beta)
        p = examine(seq,tables,effects,refs)
        check(p["fixed_weight"])
        menu[beta] = [p[k] for k in ("sequence","loss","hits","consecutive","passed")]
    return dict(total=count(paths),conditional=count(passed),minimum=best,grid=menu,
                columns=["early_cost_increase","late_cost_increase","cost_increase","hit_gain",
                         "next_loss","next_hits","next_saved","next_hit_gain"],passing=passed)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
