"""Retrospective reachability under every five-transition sequence of actual mutations."""
from collections import Counter,defaultdict
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from calendar_fit import current,memory
from hour_search import NAMES,optimize
from retention_search import engine
from calendar_method import ANCHOR,fit,mutate
from calendar_report import CONTROLS
from day_transfer import context
from deferred_check import wire
from fremont_reference import recorded
from scale_audit import check
from settle_split_check import digest


def features(req):
    days,anchor,x,_ = context(req)
    a = np.array([i for key,ix in days for i in ix])
    check(np.array_equal(a,np.arange(len(req))))
    order = np.array([j for j,(_,ix) in enumerate(days) for i in ix])
    budget = np.array([i<len(ix)//4 for key,ix in days for i in range(len(ix))])
    check(np.isfinite(x).all() and abs(x).max()<=4000000)
    return order,anchor,np.rint(x*1024).astype(np.int64),budget


def rank(task,b,g):
    day,base,mat,paid = task
    raw = (mat@b).clip(-2147483648000000,2147483648000000)
    score = (base+(raw*g+262144)//524288).clip(0,4096000000)
    index = np.lexsort((np.arange(len(base)),-score,day))[paid]
    return np.sort(index).tolist()


def score(errors,take):
    chosen = errors[take]
    loss = int(errors.sum()-chosen.sum()+20*len(take))
    hits = int((errors<=20).sum()+2*(chosen>20).sum()-len(take))
    return [loss,hits,len(take)]


def panel(y,required,original,trial):
    stage,release = [recorded(f"calendar_{tag}{y}.json") for tag in ("stage","release")]
    mem,age = memory(y,original,trial)
    raw,_,missing,ab = current(y,trial)
    check(stage["inputs"]==age and stage["missing"]==missing and stage["ab"]==ab)
    job = trial/str(y)/"job"
    def get(name):
        blob = (job/name).read_bytes()
        check(digest(blob)==release[name])
        return json.loads(blob)
    shown,sealed,acts = [get(k) for k in ("shown","sealed","choices")]
    check(acts["stage"]==release["stage"]==digest(wire(stage)))
    cb = {k:features(v[0]) for k,v in sorted(raw.items())}
    cc = {k:features(v) for k,v in sorted(shown["requests"].items())}
    err = {k:np.array(v,dtype=np.int64) for k,v in sealed["answer"].items()}
    dates = sorted({t[:10] for req in shown["requests"].values() for t,x in req})
    ix = {t:((i+1)*10-1)//len(dates) for i,t in enumerate(dates)}
    tile = {k:np.array([ix[t[:10]] for t,x in rows]) for k,rows in shown["requests"].items()}
    records = {}
    groups = defaultdict(list)
    for name,rec in stage["models"].items():
        groups[tuple(rec["code"])].append(name)
    check(cc.keys()==err.keys()==release["sites"].keys())
    for code in sorted(required|groups.keys()):
        b = fit(code,mem)
        B,C = [{k:rank(v,b,code[3]) for k,v in rows.items()} for rows in (cb,cc)]
        z = {k:score(err[k],v) for k,v in C.items()}
        costs = np.zeros(10,np.int64)
        for k,take in C.items():
            charged = err[k].copy()
            charged[take] = 20
            np.add.at(costs,tile[k],charged)
        bill = costs.tolist()
        check(sum(bill)==sum(v[0] for v in z.values()))
        proof = dict(code=list(code),model=digest(wire(b.tolist())),positions=digest(wire(B)))
        for tag in groups.get(code,[]):
            check(release["partial"][tag]==bill)
            check(stage["models"][tag]==proof and acts["actions"][tag]==C)
            check(all(release["sites"][k]["scores"][tag]==v for k,v in z.items()))
        records[code] = dict(**proof,C=digest(wire(C)),scores=z,partial=bill)
    ref = {k:[sum(row["scores"][k][i] for row in release["sites"].values()) for i in (0,1)]
           for k in CONTROLS+("H0",)}
    return records,ref,digest(wire(list(records.values())))


def edge(a,b):
    check(a["scores"].keys()==b["scores"].keys())
    delta = [[a["scores"][k][0]-v[0],v[1]-a["scores"][k][1]] for k,v in b["scores"].items()]
    wins = sum(x>0 for x,y in delta)
    saved,hits = sum(x for x,y in delta),sum(y for x,y in delta)
    changed = (a["code"]!=b["code"] and (a["model"]!=b["model"] or a["code"][3]!=b["code"][3])
               and a["positions"]!=b["positions"] and a["C"]!=b["C"])
    return [saved,hits,wins,changed,changed and saved>0 and hits>=0 and wins>=3]


def allow(module,year,parent,facts):
    rows = [facts[k]["partial"] for k in mutate(parent)]
    info,_ = optimize(module,year,NAMES[0],lambda k,i:rows[NAMES.index(k)][i])
    accepted = set(NAMES.index(k) for k in info["accepted"])
    gates = {}
    for j,row in enumerate(rows):
        saved = [x-y for x,y in zip(rows[0],row,strict=True)]
        train = sum(saved[:6])>0
        h = train and sum(saved[6:])>0 and sum(x>0 for x in saved)>=5
        in_gepa = j in accepted
        check(not j or not in_gepa or train)
        gates[j] = [not j or test for test in (train,h,in_gepa,h and in_gepa)]
    return gates,info


def explore(original,trial,gepa,end=2025):
    check(end in range(2021,2026))
    module = engine(gepa)
    stages = ("better_on_first_six","both_splits_and_wins","GEPA_validated","validated_and_both")
    gating = {}
    meta = Counter()
    traces = []
    graph = {ANCHOR}
    size,observed,annual,table = {},{},{},{}
    baseline = {k:[0,0] for k in CONTROLS+("H0",)}
    for year in range(2020,end+1):
        proposed = {c for p in graph for c in mutate(p)} if year>2020 else graph
        required = ({c for p in proposed for c in mutate(p)} if year<end else proposed)
        facts,ref,stamp = panel(year,required,original,trial)
        size[year] = dict(reachable=len(proposed),refit=len(facts),digest=stamp)
        if year<end:
            gating[year] = {}
            bench = recorded(f"calendar_release{year}.json")
            for p in sorted(proposed):
                gates,info = allow(module,year,p,facts)
                gating[year][p] = gates
                meta["runs"] += 1
                meta["calls"] += info["calls"]
                traces.append([year,p,info["trace"]])
                if list(p)==bench["next"]["parent"]:
                    check(info==bench["search"]["H"]["info"])
                    check(all(gates[bench["index"]["H"]]))
                    meta["original_H"] += 1
        if year==2020:
            continue
        for tag,pair in ref.items():
            for j,x in enumerate(pair):
                baseline[tag][j] += x
        annual[year] = ref
        table[year] = {}
        for parent in sorted(graph):
            for i,child in enumerate(mutate(parent)):
                f = facts[child]
                loss,hits = [sum(v[j] for v in f["scores"].values()) for j in (0,1)]
                d = edge(facts[parent],f)
                table[year][parent,i] = (child,loss,hits,d)
        graph = proposed
        r = recorded(f"calendar_release{year-1}.json")
        observed[year] = r["index"]["H"]
        old = tuple(r["next"]["parent"])
        child,l,h,d = table[year][old,observed[year]]
        check(child==tuple(r["next"]["H"]) and [l,h]==ref["H0"])
        follow = [table[year][old,i][3] for i in range(6)]
        size[year].update(selected=observed[year],actual_menu=follow)
    counts,streaks,failed = Counter(),Counter(),Counter()
    examples = {}
    trade = []
    filters = {k:Counter() for k in stages}
    candidate = {k:{} for k in stages}
    def consider(k,loss,hits,seq,details):
        counts[k] += 1
        item = [loss,-hits,seq,details]
        if k not in examples or item[:3]<examples[k][:3]:
            examples[k] = item
    for seq in product(range(6),repeat=end-2020):
        loss = hits = streak = longest = 0
        eligible = True
        now = ANCHOR
        details = []
        permitted = [True]*len(stages)
        for y,i in zip(range(2021,end+1),seq,strict=True):
            permitted = [a and b for a,b in zip(permitted,gating[y-1][now][i],strict=True)]
            now,l,h,d = table[y][now,i]
            loss += l
            hits += h
            streak = streak+1 if d[-1] else 0
            longest = max(longest,streak)
            eligible &= l<=annual[y]["E0"][0]
            details.append([d,l,h])
        streaks[longest] += 1
        versus = {k:loss<l and hits>=h for k,(l,h) in baseline.items() if k!="H0"}
        e = eligible and versus["E0"]
        flags = dict(paths=True,consecutive=longest>=2,versus_E=e,both=longest>=2 and e,
                     fixed_controls=longest>=2 and eligible and all(versus.values()))
        for stage,ok in zip(stages,permitted,strict=True):
            if ok:
                for k,valid in flags.items():
                    filters[stage][k] += int(valid)
                    key = [loss,-hits,seq]
                    if valid and (k not in candidate[stage] or key<candidate[stage][k]):
                        candidate[stage][k] = key
        consider("all",loss,hits,seq,details)
        if e:
            consider("versus_E",loss,hits,seq,details)
        if longest>=2:
            consider("consecutive",loss,hits,seq,details)
            if e:
                consider("both",loss,hits,seq,details)
                failed.update(k for k,v in versus.items() if not v)
                trade.append((loss,-hits,seq))
            if eligible and all(versus.values()):
                consider("fixed_controls",loss,hits,seq,details)
        if list(seq)==list(observed.values()):
            check([loss,hits]==baseline["H0"] and longest<=1 and all(permitted))
    frontier = []
    for t in sorted(trade):
        if not frontier or t[1]<frontier[-1][1]:
            frontier.append(t)
    check(sum(streaks.values())==counts["all"]==6**(end-2020))
    check(meta["original_H"]==end-2020 and meta["runs"]==sum(v["reachable"] for y,v in size.items() if y<end))
    return dict(through=end,counts=counts,filters=filters,filtered_best=candidate,search=meta,traces=digest(wire(traces)),
                example_fields=["loss","negative_hits","indices","year_details"],
                detail_fields=["edge","loss","hits"],edge_fields=["saved","gain","wins","changed","pass"],
                best=examples,streaks=streaks,reference=baseline,by_year=size,
                control_failures_after_both=failed,frontier=frontier,retrospective=True)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(explore(*map(Path,sys.argv[1:4]),int(sys.argv[4])),sort_keys=True,indent=2))
