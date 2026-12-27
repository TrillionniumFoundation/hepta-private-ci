"""Read every policy and release in succession, preserving both starts and all four k rules."""
from collections import Counter
import json

from deferred_check import wire
from fremont_rank_review import MODELS as NAMES
from fremont_rank_stage import BLOCKS,LOCK,RANGE,SEEDS,add,freeze,path,results,wins
from fremont_reference import YEARS,recorded
from scale_audit import check
from settle_observed_check import canonical
from settle_split_check import digest

METHODS = ["E","K0","K1","K2","K3","adaptive",*NAMES]


def model(r,seed,m):
    programs = r["programs"][seed]
    if m=="E":
        return programs["gepa"]
    if m=="adaptive":
        return programs["inherited"]
    if m.startswith("K"):
        return programs["choices"][int(m[1:])]
    check(m in NAMES)
    return m


def score(r,seed,m):
    return r["scores"][model(r,seed,m)]


def total(records,seed,m):
    return add([score(r,seed,m) for r in records])


def diff(a,b):
    check(a[2]==b[2])
    return [a[i]-b[i] for i in (0,1)]


def change(rows,seed,a,b):
    pair = [(r,model(r,seed,a),model(r,seed,b)) for r in rows]
    choices = sum(x!=y for _,x,y in pair)
    switched = [r["flips"][x][y] for r,x,y in pair]
    t,u = total(rows,seed,a),total(rows,seed,b)
    return dict(models=choices,years_changed=sum(int(x>0) for x in switched),actions=sum(switched),
                difference=diff(t,u),better=wins(t,u))


def validate(year):
    scores = year["scores"]
    check(set(scores)==set(NAMES) and year["count"]>=year["reads"]>0 and 0<year["days"]<=122)
    for m in NAMES:
        h,c,q = scores[m]
        check(type(h)==type(c)==type(q)==int and 0<=h<=year["count"] and
              c>=20*q and q==year["reads"] and canonical(year["actions"][m]))
        for t in NAMES:
            v = year["flips"][m][t]
            check(type(v)==int and v==year["flips"][t][m] and v%2==0 and 0<=v<=2*q)
            check((v==0)==(year["actions"][m]==year["actions"][t]))
            check(abs(scores[m][0]-scores[t][0])<=v)
            if v==0:
                check(scores[m]==scores[t])


def history():
    rows = []
    values = []
    for i,span in enumerate(BLOCKS):
        policy = freeze(i)
        check(wire(policy)==wire(recorded(path(i))))
        report = recorded(results(i))
        check(report["block"]==i and report["frozen"]==digest(wire(policy)) and
              sorted(report["years"])==list(map(str,span)))
        block = [report["years"][str(y)] for y in span]
        check(report["operations"]=={"load_score":4*sum(r["count"] for r in block)})
        for y,row in zip(span,block,strict=True):
            check(row["programs"]==policy["years"][str(y)])
            validate(row)
        values.append(policy["k"])
        rows.append(block)
    return rows,values


def tests(blocks,values,seed):
    rows = sum(blocks[1:],[])
    aggregate = {m:total(rows,seed,m) for m in METHODS}
    lowest = min(aggregate[m][1] for m in NAMES)
    strongest = [m for m in NAMES if aggregate[m][1]==lowest]
    yearly = [diff(score(r,seed,"K1"),score(r,seed,"E")) for r in rows]
    wins_by_year = sum(cost<0 for _,cost in yearly)
    periods = [diff(total(block,seed,"K1"),total(block,seed,"E")) for block in blocks]
    e = change(rows,seed,"K1","E")
    fixed = {m:change(rows,seed,"K1",m) for m in strongest}
    accepted = (wins_by_year>=7 and all(cost<0 for _,cost in periods[1:]) and
                e["better"] and all(c["better"] for c in fixed.values()))
    stages = []
    for j in range(1,4):
        old = "K"+str(values[j-1])
        new = "K"+str(values[j])
        selected = change(blocks[j-1],seed,new,old)
        future = change(blocks[j],seed,new,old)
        passed = (new!=old and selected["better"] and future["better"] and
                  min(future["actions"],selected["actions"])>0)
        stages.append(dict(old=old,new=new,past=selected,future=future,passed=passed))
    controls = {str(k):change(rows,seed,"adaptive","K"+str(k)) for k in RANGE}
    return dict(totals=aggregate,strict_years=wins_by_year,annual=yearly,blocks=periods,gepa=e,
                strongest=fixed,met=accepted,inheritance=stages,retention=controls)


def track(book,values,rows):
    points = []
    for y,r in zip(YEARS,sum(rows,[]),strict=True):
        methods = {}
        for s in SEEDS:
            entry = book["years"][str(y)]["search"][s]
            p = r["programs"][s]
            check(entry["gepa"]==p["gepa"] and entry["choices"]==p["choices"])
            methods[s] = dict(calls=entry["calls"],frontier=len(entry["accepted"]),
                              E=entry["gepa"],choices=p["choices"],adaptive=p["inherited"])
        points.append(dict(year=y,history=64,items=r["count"],reads=r["reads"],
                           k=values[(y-2013)//3],programs=methods))
    return points


def clock(points,label):
    a = recorded("fremont_rank_search_"+label+".json")
    times = {y:v for i in range(4) for y,v in recorded(f"fremont_rank_time{i}_{label}.json").items()}
    check(sorted(a)==sorted(times)==list(map(str,YEARS)))
    clocks = {}
    for seed in SEEDS:
        c = Counter()
        for point in points:
            y = str(point["year"])
            data = a[y][seed]
            check(set(data)=={"search_ns","validation_argmin_ns","all_four_k_ns"} and
                  all(type(t)==int and t>=0 for t in data.values()))
            check(set(times[y])==set(NAMES) and all(type(t)==int and t>0 for t in times[y].values()))
            if point["year"]<2016:
                continue
            c.update(data)
            k = point["programs"][seed]
            c["selected_E_ns"] += times[y][k["E"]]
            c["selected_K1_ns"] += times[y][k["choices"][1]]
            c["selected_adaptive_ns"] += times[y][k["adaptive"]]
        clocks[seed] = dict(c)
    return clocks


def analysis():
    blocks,values = history()
    points = track(recorded(LOCK),values,blocks)
    lines = {s:tests(blocks,values,s) for s in SEEDS}
    steps = [all(lines[s]["inheritance"][j]["passed"] for s in SEEDS) for j in range(3)]
    consecutive = any(steps[i] and steps[i+1] for i in range(2))
    fixed = all(c["better"] for v in lines.values() for c in v["retention"].values())
    a,b = [lines[s]["gepa"]["difference"] for s in SEEDS]
    return dict(k=values,years=points,results=lines,second_minus_first=[b[i]-a[i] for i in (0,1)],
                success=all(u["met"] for u in lines.values()),joint_steps=steps,
                beats_all_k=fixed,inherited=consecutive and fixed,
                clocks={label:clock(points,label) for label in ("rog","pocket")})


if __name__=="__main__":
    print(json.dumps(analysis(),sort_keys=True,indent=2))
