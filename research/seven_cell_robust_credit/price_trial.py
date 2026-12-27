"""Calendar transfer. Fit on history, lock each stage, predict from requests, score after commit."""
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from calendar_fit import memory
from calendar_grade import pay
from calendar_method import ANCHOR,FIXED,candidates,mutate,pack
from calendar_numeric import Device,PIN as CAL
from calendar_source import SITES as PRIOR
from day_transfer import context,moments
from deferred_check import HERE,wire
from dual_replay import PIN as DUAL,Ranking
from grow_stage import start,delta
from hour_numeric import Kernel,PIN as HOUR
from hour_search import optimize,NAMES
from metro_fit import inputs,write
from price_source import inspect,SITES,YEARS,year_key
from retention_search import IMAGE,engine
from scale_audit import check
from settle_split_check import digest

LINES = ("Q","L","E","W")
CONTROL = ("L0","E0","W0","M8","F","R","N")
check(not set(SITES)&set(PRIOR))
FILES = ("price_trial.py","price_source.py","dual_replay.py","calendar_method.py","calendar_fit.py",
         "calendar_grade.py","day_transfer.py","hour_search.py","hour_source.py","metro_source.py",
         "metro_fit.py","retention_search.py","grow_stage.py","PRICE_PLAN.md")


def lock(path,data):
    raw = wire(data)
    if not path.exists():
        write(path,data)
    check(path.is_file() and not path.is_symlink() and raw==path.read_bytes())
    return digest(raw)


def source(root,year,part):
    path = root/f"{part}{year}"
    ref = inspect(path,year,part)
    faults = {k:v for k,v in ref.items() if "failure" in v}
    if faults:
        raise RuntimeError(faults)
    lock(root/f"source{year}{part}",ref)
    rows,answers,missing = {},{},{}
    for site in SITES:
        key = year_key(site,year)
        bad = []
        for p in part:
            ok,req,value,_ = inputs(path,ref,key,p)
            if not ok:
                bad.append(p)
        if len({s[:10] for s,x in req})<10:
            bad.append("dates")
        if bad:
            missing[key] = bad
        else:
            rows[key],answers[key] = req,value
    return rows,answers,missing,ref


def run_models(programs,mem,rows,hour,cal):
    stamp = start()
    pre = {k:pack(v,hour) for k,v in sorted(rows.items())}
    shared = delta(stamp)
    n = cal.calls["adjust"]
    details,timing,positions = candidates(programs,mem,pre,cal)
    check(cal.calls["adjust"]-n==len(programs)*sum(len(v) for v in rows.values()))
    return details,positions,dict(shared=shared,models=timing)


def account(rows,answer,positions):
    days = sorted({s[:10] for req in rows.values() for s,x in req})
    day = {d:((j+1)*10-1)//len(days) for j,d in enumerate(days)}
    check(set(day.values())==set(range(10)) and rows.keys()==answer.keys())
    sites,table = {},{m:[[0]*10,[0]*10] for m in positions}
    total = {m:[0]*3 for m in positions}
    for key,req in sorted(rows.items()):
        scores = {}
        for name,acts in positions.items():
            check(acts.keys()==rows.keys())
            score,shards = pay(req,answer[key],acts[key],day)
            seen = set(acts[key])
            count = Counter(day[s[:10]] for i,(s,_) in enumerate(req)
                            if (i in seen)!=(answer[key][i]>20))
            check(score[1]+sum(count.values())==len(req))
            for j,x in enumerate(shards):
                table[name][0][j] += x
                table[name][1][j] += count[j]
            scores[name] = score
            total[name] = [a+b for a,b in zip(total[name],score,strict=True)]
        sites[key] = dict(hours=len(req),scores=scores)
    check(len({t[2] for t in total.values()})==1)
    return sites,table,total


def choose(y,api,module,table,tot,n):
    selected,extra,clock = {},{},{}
    for tag in LINES:
        names = [tag+str(i) for i in range(6)]
        price = 4 if tag in ("Q","W") else 0
        cells = [[l+price*m for l,m in zip(*table[k],strict=True)] for k in names]
        check(all(sum(v)==tot[k][0]+price*(n-tot[k][1]) and max(v)<=3000000000
                  for k,v in zip(names,cells,strict=True)))
        if tag in ("Q","L"):
            t = start()
            i = api.select([tot[k][:2] for k in names],n,price*256)
            clock[tag] = delta(t)
            check(i==min(range(6),key=lambda j:sum(cells[j])))
            extra[tag] = dict(calls=60,unique=60)
        else:
            info,clock[tag] = optimize(module,y,NAMES[0],lambda k,j:cells[NAMES.index(k)][j])
            i = NAMES.index(info["best"])
            visits = {(k,j) for k,idx in info["call_order"] for j in idx}
            extra[tag] = dict(**info,unique=len(visits),unused=60-len(visits))
        selected[tag] = i
    return selected,extra,clock


def compare(b,c,sites,tot):
    a,z = "Q0","parent"
    changed = b[a]["code"]!=b[z]["code"]
    model = b[a]["model"]!=b[z]["model"] or b[a]["code"][3]!=b[z]["code"][3]
    bdiff = b[a]["positions"]!=b[z]["positions"]
    cdiff = c[a]["positions"]!=c[z]["positions"]
    wins = sum(v["scores"][a][0]<v["scores"][z][0] for v in sites.values())
    loss = tot[z][0]-tot[a][0]
    hit = tot[a][1]-tot[z][1]
    return dict(changed=changed,model=model,B=bdiff,C=cdiff,strict=wins,saved=loss,hits=hit,
                passed=changed and model and bdiff and cdiff and loss>0 and hit>=0 and wins>=3)


def summarize(records):
    costs = {k:[sum(r["totals"][k][i] for r in records[1:]) for i in range(3)]
             for k in ("Q0","parent",*CONTROL)}
    savings = {k:[costs[k][0]-costs["Q0"][0],costs["Q0"][1]-costs[k][1]] for k in CONTROL}
    strong = all(v[0]>0 and v[1]>=0 for v in savings.values())
    annual = all(r["totals"]["Q0"][0]<=r["totals"][k][0] for k in ("E0","W0") for r in records[1:])
    inherited = all(r["edge"]["passed"] for r in records[1:])
    return dict(registered=8,available=sum(len(r["sites"]) for r in records[1:]),costs=costs,
                savings=savings,controls=strong,annual=annual,consecutive=inherited,
                passed=strong and annual and inherited)


def run(original,history,hour,cal,api,module,root):
    root.mkdir(mode=0o700,exist_ok=True)
    check(not root.is_symlink())
    pins = dict(source={m:digest((HERE/m).read_bytes()) for m in FILES},
                dual=DUAL,calendar=CAL,hour=HOUR,optimizer=IMAGE)
    key = lock(root/"lock",pins)
    carried = {k:ANCHOR for k in (*LINES,"parent")}
    receipt,prior,clocks = [],[],{}
    for year in YEARS:
        timer = {}
        ab,_,missing,ref = source(root,year,"AB")
        check(ab)
        t = start()
        mem,age = memory(year,original,history)
        for yr,reqs,labels in prior:
            check(yr<year)
            for site in sorted(reqs):
                f = context(reqs[site])
                for i in range(2):
                    mem[1,i] += moments(f,labels[site],bool(i))
        timer["history"] = delta(t)
        programs = {k+str(i):c for k in LINES for i,c in enumerate(mutate(carried[k]))}
        programs.update(parent=carried["parent"],M8=ANCHOR,**FIXED)
        b,_,timer["B"] = run_models(programs,mem,ab,hour,cal)
        stage = dict(year=year,prev=key,archive=age,incoming=carried,models=b,
                     missing=missing,ab=digest(wire(ref)))
        signature = lock(root/f"stage{year}",stage)
        print("locked",year,signature,file=sys.stderr,flush=True)
        requests,labels,bad,cref = source(root,year,"C")
        fail = {k:missing.get(k,[])+bad.get(k,[]) for k in set(missing)|set(bad)}
        found = sorted(set(ab)&set(requests))
        check(found and len(found)+len(fail)==len(SITES))
        shown = {k:requests[k] for k in found}
        hidden = {k:labels[k] for k in found}
        visible = lock(root/f"requests{year}",shown)
        sealed = lock(root/f"sealed{year}",hidden)
        c,positions,timer["C"] = run_models(programs,mem,shown,hour,cal)
        check(all(c[k]["model"]==b[k]["model"] and c[k]["code"]==b[k]["code"] for k in b))
        program = lock(root/f"choices{year}",dict(visible=visible,stage=signature,actions=positions))
        t = start()
        site,table,total = account(shown,hidden,positions)
        n = sum(s["hours"] for s in site.values())
        timer["grade"] = delta(t)
        take,extra,timer["selection"] = choose(year,api,module,table,total,n)
        edge = compare(b,c,site,total)
        carried = {k:programs[k+str(take[k])] for k in LINES}
        carried["parent"] = programs["Q0"]
        result = dict(year=year,stage=signature,previous=key,ab=stage["ab"],c=digest(wire(cref)),
                      visible=visible,sealed=sealed,choices=program,missing=fail,sites=site,
                      totals=total,partials=digest(wire(table)),B=b["Q0"],parentB=b["parent"],
                      C=c["Q0"],parentC=c["parent"],selected=take,search=extra,
                      next=carried,edge=edge,hours=n)
        key = lock(root/f"result{year}",result)
        receipt.append(result)
        prior.append((year,shown,hidden))
        clocks[str(year)] = timer
        print("released",year,key,file=sys.stderr,flush=True)
    return dict(pins=pins,years=receipt,final=key,comparison=summarize(receipt),
                calls=dict(dual=api.calls,hour=dict(hour.calls),calendar=dict(cal.calls))),clocks


if __name__=="__main__":
    os.umask(0o077)
    original,history,hour,cal,dual,gepa,root = map(Path,sys.argv[1:])
    with closing(Kernel(hour)) as h,closing(Device(cal)) as c,closing(Ranking(dual)) as q:
        with threadpool_limits(limits=1):
            report,timers = run(original,history,h,c,q,engine(gepa),root)
    if not (root/"timing").exists():
        write(root/"timing",timers)
    sys.stdout.buffer.write(wire(report))
