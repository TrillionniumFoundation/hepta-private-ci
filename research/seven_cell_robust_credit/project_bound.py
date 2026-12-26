"""Finite sample score ceilings, including randomized policies. Read only frozen snapshots."""
from collections import Counter,defaultdict
from fractions import Fraction
from itertools import product
import json
from math import prod
from pathlib import Path
import sys

import gepa_cases
import project_cases
from gepa_judge import read,summary,trace
from sense_prepare import HERE,check,digest,dump,pin


def score(pred,gold):
    size = len(pred)+len(gold)
    return (20000*len(pred&gold)//size if size else 10000,int(pred==gold))


def add(a,b):
    return a[0]+b[0],a[1]+b[1]


def hull(frontier):
    # For a fixed hit count, every smaller sum is dominated. Keep non-dominated hit counts only.
    best = {}
    peak = -1
    for h,v in sorted(frontier.items(),reverse=True):
        if v>peak:
            best[h] = peak = v
    return best


def ceiling(bins,tools):
    # Removing predictions outside the group's union never decreases either score.
    prev = {0:0}
    sizes = []
    for goals in bins.values():
        names = sorted(set().union(*goals)&tools)
        check(len(names)<=12,"finite search")
        choices = {}
        for selected in product((0,1),repeat=len(names)):
            pred = set(k for k,p in zip(names,selected,strict=True) if p)
            f,h = map(sum,zip(*(score(pred,g) for g in goals),strict=True))
            choices[h] = max(choices.get(h,-1),f)
        sizes.append([len(goals),len(set(map(frozenset,goals))),len(names),max(choices)])
        following = {}
        for h,v in prev.items():
            for a,x in choices.items():
                following[h+a] = max(following.get(h+a,-1),v+x)
        prev = hull(following)
    exact = sum(max(Counter(map(frozenset,filter(lambda x:x<=tools,goals))).values(),default=0)
                for goals in bins.values())
    check(exact==max(prev),"modal targets")
    return dict(groups=len(bins),sizes=sorted(sizes),hits=exact,maximum=max(prev.values()),frontier=prev)


def rational(v):
    return None if v is None else [v.numerator,v.denominator]


def mix(choices,need):
    # A probability simplex with one hit half-space has vertices of support at most two.
    support = list(hull(choices).items())
    options = [Fraction(v) for h,v in support if h>=need]
    options += [Fraction(v*(y-need)+w*(need-x),y-x)
                for x,v in support for y,w in support if x<need<y]
    return max(options,default=None)


def table_counts(states):
    cols = []
    width = len(states[0])
    for j in range(width):
        possible = Counter(tuple((1<<j) if s[j]>=k else 0 for s in states) for k in range(18))
        cols.append(possible)
    counts = {}
    for columns in product(*[list(d.items()) for d in cols]):
        label = tuple(map(sum,zip(*(v for v,count in columns),strict=True)))
        check(label not in counts,"independent bits")
        counts[label] = prod(count for v,count in columns)
    check(sum(counts.values())==18**width,"threshold volume")
    return counts


def totals(rows):
    return tuple(map(sum,zip(*rows,strict=True)))


def exact_series(rows,states,tools):
    values = []
    for votes,target,_ in rows:
        at = states.index(tuple(votes))
        goal = {v for j,v in enumerate(tools) if target>>j&1}
        check(len(goal)==target.bit_count(),"vocabulary")
        options = [score({v for j,v in enumerate(tools) if x>>j&1},goal) for x in range(1<<len(tools))]
        values.append((at,options))
    return values


def limited(name,b,c,tools,unrestricted):
    states = sorted({tuple(v[0]) for v in b+c})
    check(len(states)==len(unrestricted["sizes"]),"B states covered by C")
    width = len(tools)
    check(width*len(states)<=16,"policy space")
    patterns = table_counts(states)
    primary = read("project_B.json")["groups"][name]
    history = read("project_C.json")["groups"][name]
    initial = summary(trace(b,"initial"))
    check(initial==primary["parent"],"B floor")
    controls = []
    for k,old in history["used"].items():
        if k=="JE":
            continue
        rules = [w["installed"] for w in primary["decisions"][k]] if k in primary["decisions"] else [k]
        values = [trace(c,key) for key in set(rules)]
        check(all(row==values[0] for row in values),"stable controls")
        f,h = totals([r[:2] for r in values[0]])
        check((old["sum"],old["exact"])==(16*f,16*h),"prior controls")
        controls.append((f,h,[r[0] for r in values[0]]))
    hit = max(q[1] for q in controls)
    floor = max(q[0] for q in controls)+100*len(c)
    bx,cx = (exact_series(rows,states,tools) for rows in (b,c))
    counts = {k:Counter() for k in ("lookup","threshold","tables")}
    best = {k:dict(all={},allowed={}) for k in counts}
    for outputs in product(range(1<<width),repeat=len(states)):
        fs,h = totals([v[outputs[j]] for j,v in bx])
        scores = [v[outputs[j]] for j,v in cx]
        fc,g = totals(scores)
        allowed = h>=initial["exact"] and fs>=initial["sum"]+100*len(b)
        good = allowed and g>=hit and fc>floor and all(
            sum((x>y)-(x<y) for (x,_),y in zip(scores,other,strict=True))>0 for _,_,other in controls)
        for k,num in (("lookup",1),("threshold",int(outputs in patterns)),("tables",patterns.get(outputs,0))):
            if not num:
                continue
            counts[k]["all"] += num
            counts[k]["accepted"] += num*allowed
            counts[k]["hit_and_mean"] += num*int(allowed and g>=hit and fc>floor)
            counts[k]["pass"] += num*good
            for layer in ("all","allowed") if allowed else ("all",):
                u = best[k][layer]
                u[g] = max(u.get(g,-1),fc)
    check(hull(best["lookup"]["all"])==unrestricted["frontier"],"joint enumeration")
    check(counts["tables"]["all"]==18**width,"tables")
    check(counts["threshold"]["all"]==len(patterns),"patterns")
    control = summary(trace(c,"initial"))
    content = {}
    for k,p in best.items():
        usable = p["allowed"].copy()
        h = control["exact"]
        usable[h] = max(usable.get(h,-1),control["sum"])
        v = mix(usable,hit)
        content[k] = dict(counts=dict(counts[k]),any=hull(p["all"]),approved=hull(p["allowed"]),
                   mix_any=rational(mix(p["all"],hit)),mix_installed=rational(v),
                   impossible_with_B=v is None or v<=floor)
    return dict(groups=content,hit_floor=hit,strict_score_floor=floor)


def observe(repo,module,name):
    tasks,parts = module.load(repo,name)
    refs,b,c = ([x for key in parts[p] if (x:=gepa_cases.item(tasks[key])) is not None] for p in "ABC")
    tools = sorted(set().union(*(r[2] for r in refs)))
    by_feature,by_vote = defaultdict(list),defaultdict(list)
    series = {}
    for p,raw in (("B",b),("C",c)):
        items = [gepa_cases.encode(row,refs,tools,None) for row in raw]
        series[p] = items
        if module==project_cases:
            check(pin(dump(items))==read(f"project_input_{p}.json")["meta"][name]["features"],"task bytes")
        else:
            check(pin(dump(items))==read(f"gepa_input_{p}.json")["meta"][name]["rows"],"task bytes")
    for row,(votes,_,_) in zip(c,series["C"],strict=True):
        by_feature[frozenset(row[0]),frozenset(row[1])].append(row[2])
        by_vote[tuple(votes)].append(row[2])
    universe = set().union(*(r[2] for r in c))
    result = dict(tasks=len(c),unknown=len(universe-set(tools)))
    for tag,groups in (("input",by_feature),("votes",by_vote)):
        result[tag] = dict(oracle=ceiling(groups,universe),known=ceiling(groups,set(tools)))
    if module==project_cases:
        result["finite"] = limited(name,series["B"],series["C"],tools,result["votes"]["known"])
    return result


def run(repo):
    audit = {}
    for module,names in ((gepa_cases,gepa_cases.PAIRS),(project_cases,project_cases.SOURCES)):
        for name in names:
            audit[name] = observe(repo,module,name)
    return dict(domains=audit,code={k:digest(HERE/k) for k in
           ("gepa_cases.py","project_cases.py","project_bound.py","gepa_judge.py","project_B.json",
            "project_C.json","project_input_B.json","project_input_C.json","gepa_input_B.json","gepa_input_C.json")})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
