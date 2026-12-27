"""Keep unobserved answers out of both fitting and choice generation."""
from collections import Counter,defaultdict
import json
import os
from pathlib import Path
import sys

from calendar_method import STATIC
from calendar_numeric import Device
from calendar_select import decide
from calendar_source import SITES,year_key
from deferred_check import wire
from fremont_reference import recorded
from metro_fit import inputs,write
from retention_search import engine
from scale_audit import check
from settle_split_check import digest


def split(year,src,folder):
    stage = recorded(f"calendar_stage{year}.json")
    reference = recorded(f"calendar_c{year}.json")
    check(stage["year"]==year and len(reference)==5)
    check({f.name for f in src.iterdir()}=={k+".csv" for k in reference})
    rows,answers,missing = {},{},dict(stage["missing"])
    for site in SITES:
        k = year_key(site,year)
        c,req,cost,_ = inputs(src,reference,k,"C")
        if not c:
            missing.setdefault(k,[]).append("C")
        if k not in missing:
            rows[k],answers[k] = req,cost
    check(rows)
    public = dict(year=year,requests=rows)
    hidden = dict(answer=answers,shown=digest(wire(public)),missing=missing)
    folder.mkdir(mode=0o700)
    write(folder/"shown",public)
    write(folder/"sealed",hidden)
    print("separated",len(rows),hidden["shown"])


def pay(req,errors,positions,day):
    check(positions==sorted(set(positions)) and all(type(i) is int and 0<=i<len(req) for i in positions))
    by_date = Counter(s[:10] for s,x in req)
    check(Counter(req[i][0][:10] for i in positions)==Counter({d:v//4 for d,v in by_date.items()}))
    chosen = set(positions)
    hits = 0
    costs = [0]*10
    for j,((stamp,x),loss) in enumerate(zip(req,errors,strict=True)):
        paid = j in chosen
        hits += int(paid==(loss>20))
        costs[day[stamp[:10]]] += 20 if paid else loss
    return [sum(costs),hits,len(positions)],costs


def account(shown,hidden,program,stage):
    check(digest(wire(shown))==hidden["shown"]==program["shown"])
    check(program["year"]==shown["year"]==stage["year"] and digest(wire(stage))==program["stage"])
    rows,truth,act = shown["requests"],hidden["answer"],program["actions"]
    check(rows.keys()==truth.keys() and set(act)==set(stage["models"])|set(STATIC))
    check(all(m.keys()==rows.keys() for m in act.values()))
    check(program["adjust"]==len(stage["models"])*sum(len(v) for v in rows.values()))
    for name,model in stage["models"].items():
        rec = program["details"][name]
        check(rec["code"]==model["code"] and rec["model"]==model["model"])
        check(rec["positions"]==digest(wire(act[name])))
    check(act["anchor"]==act["M8"])
    dates = sorted({s[:10] for batch in rows.values() for s,x in batch})
    day = {d:j for j in range(10) for d in dates[len(dates)*j//10:len(dates)*(j+1)//10]}
    check(set(day.values())==set(range(10)))
    table = {name:[0]*10 for name in act}
    sites = {}
    for key,v in rows.items():
        values,changes = {},{}
        baseline = set(act["H0"][key])
        for name,moves in act.items():
            score,blocks = pay(v,truth[key],moves[key],day)
            values[name] = score
            changes[name] = len(baseline-set(moves[key]))
            for j,x in enumerate(blocks):
                table[name][j] += x
        sites[key] = dict(hours=len(v),scores=values,replaced=changes)
    check(all(max(v)<=3000000000 for v in table.values()))
    return sites,table


def grade(year,folder,gepa,image,cost):
    shown,hidden,program = [json.loads((folder/k).read_bytes()) for k in ("shown","sealed","choices")]
    stage = recorded(f"calendar_stage{year}.json")
    sites,table = account(shown,hidden,program,stage)
    api = Device(image)
    try:
        changes,timing = decide(stage,table,engine(gepa),api)
    finally:
        api.close()
    write(cost,timing)
    result = dict(year=year,stage=digest(wire(stage)),observed=digest(wire(recorded(f"calendar_c{year}.json"))),
                  shown=digest(wire(shown)),sealed=digest(wire(hidden)),choices=digest(wire(program)),
                  sites=sites,missing=hidden["missing"],partial=table,adjust=program["adjust"],**changes)
    sys.stdout.buffer.write(wire(result))


if __name__=="__main__":
    os.umask(0o077)
    mode,year,*items = sys.argv[1:]
    check(mode in ("split","grade"))
    (split if mode=="split" else grade)(int(year),*map(Path,items))
