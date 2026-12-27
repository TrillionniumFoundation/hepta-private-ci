"""Development comparison with fixed daily city capacity and station-specific priorities."""
from bisect import bisect_right
from collections import Counter,defaultdict
from itertools import product
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import recorded
from grow_pool import account,original
from grow_temporal import innovation
from hour_numeric import Kernel,MAX,scoring
from hour_search import history
from scale_audit import check
from settle_split_check import digest


def points(request,api):
    surprise = innovation(request)
    return {s:min(MAX,v[1]+surprise[s]//8) for rows in scoring(request,[(28,0,16)],api) for s,v in rows}


def prepare(root,api):
    refs = recorded("hour_ab_source.json")
    flags = {}
    ranks = {}
    labels = {}
    for i in range(5):
        folder = root/f"growTrial{i}a"
        data = json.loads((folder/"visible.json").read_bytes())
        record = recorded(f"grow_release{i}.json")
        check(digest(wire(data))==record["roster"])
        for name,request in sorted(data["requests"].items()):
            station,y = name.split("_")
            panel,reasons = history(root/"hourAB",refs,station,int(y))
            check(not reasons)
            flags[name],before,_ = panel
            library = sorted(points(before,api).values())
            stage = points(request,api)
            m = len(library)
            for stamp,value in stage.items():
                key = name,stamp
                ranks[key] = value
                labels[key] = (bisect_right(library,value)*1000000)//m
    old = {k for k in ranks if original(k,flags)}
    return ranks,labels,old


def priority(ranks,codes,old):
    dates = defaultdict(list)
    for z in ranks:
        dates[z[1][:10]].append(z)
    book = []
    for day,items in sorted(dates.items()):
        offered = Counter(k[0] for k in items if k in old)
        if not offered:
            continue
        risk = sorted(items,key=lambda k:(-ranks[k],k))
        high = sorted(items,key=lambda k:(-codes[k],-ranks[k],k))
        top = {}
        for k in high:
            top.setdefault(k[0],k)
        book.append((offered,risk,list(top.values()),high))
    return book


def online(book,codes,numer,cut,extra):
    # Reserve floor(numer/4 * existing site-day allowance). Fill remaining slots
    # from high B percentiles at underserved sites, then descend by absolute risk.
    mask = set()
    spent = Counter()
    for offered,risk,top,high in book:
        cap = sum(offered.values())
        local = {k:v*numer//4 for k,v in offered.items()}
        chosen = set()
        for z in risk:
            if local.get(z[0],0):
                chosen.add(z)
                local[z[0]] -= 1
        used = {k for k,t in chosen}
        if extra=="percentile":
            order = high
        else:
            first = [z for z in top if spent[z[0]]<extra and z[0] not in used and codes[z]>=cut]
            order = first+risk
        for z in order:
            if len(chosen)==cap:
                break
            chosen.add(z)
        check(len(chosen)==cap)
        spent.update(k for k,t in chosen)
        mask.update(chosen)
    return mask


def targets(root):
    truth = {}
    for i in range(5):
        local = root/f"growTrial{i}a"
        shown = json.loads((local/"visible.json").read_bytes())
        hidden = json.loads((local/"outcomes.json").read_bytes())
        ref = recorded(f"grow_release{i}.json")
        check(digest(wire(hidden))==ref["answers"] and digest(wire(shown))==ref["roster"])
        for k,values in hidden["answer"].items():
            for (s,x),amount in zip(shown["requests"][k],values,strict=True):
                truth[k,s] = amount
    return truth


def details(truth,old,selected):
    out = defaultdict(lambda:[0]*5)
    for z,d in truth.items():
        before = z in old
        after = z in selected
        t = out[z[0]]
        t[0] += before
        t[1] += after
        t[2] += (after-before)*(d-20)
        t[3] += (after-before)*(1 if d>20 else -1)
        t[4] += int(d>20)
    return out


def study(root,native):
    api = Kernel(native)
    try:
        ranks,codes,old = prepare(root,api)
        seq = priority(ranks,codes,old)
        masks = {}
        for n in range(4):
            masks[f"r{n}"] = online(seq,codes,n,0,0)
            masks[f"pct{n}"] = online(seq,codes,n,0,"percentile")
            for threshold,volume in product((90,95,99),(1,4,16)):
                key = f"r{n}_{threshold}_{volume}"
                masks[key] = online(seq,codes,n,10000*threshold,volume)
        masks["r4"] = online(seq,codes,4,0,0)
        check(masks["r0"]==online(seq,codes,0,0,0))
        check(len(masks)==45)
        truth = targets(root)
        check(set(truth)==set(ranks))
        results = {k:account(truth,old,v) for k,v in masks.items()}
        baseline = recorded("grow_pool.json")["results"]
        for title,key in (("r0","share_M8"),("r4","keep_M8")):
            check(wire(results[title])==wire(baseline[key]))
        picked = [k for k in results if results[k]["threshold"]]
        best = min(results,key=lambda k:(-results[k]["win"],results[k]["total"],k))
        cheap = min(picked,key=lambda k:(results[k]["total"],k)) if picked else None
        rows = {k:details(truth,old,masks[k]) for k in dict.fromkeys(["r0","r2","r2_95_4",best,cheap]) if k}
        return dict(native=api.calls,development_only=True,passing=picked,most_wins=best,
                    lowest_eligible_loss=cheap,detail=rows,grid=results)
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(study(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
