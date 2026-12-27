"""Calendar reconstruction and marginal-slot reference, without importing daily_budget."""
from bisect import bisect_right
from collections import Counter,defaultdict
from datetime import datetime
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import recorded
from grow_review import example
from hour_review import grid
from metro_review import dense,m8
from scale_audit import check
from settle_split_check import digest


def panels(root,name):
    if name=="Seattle":
        for i in range(5):
            path = root/f"growTrial{i}a"
            row = recorded(f"grow_release{i}.json")
            yield (path/"visible.json",path/"outcomes.json",row,
                   recorded(f"grow_stage{i}.json")["prior"])
    else:
        path = root/"metroRuna"
        yield path/"shown",path/"sealed",recorded("metro_scored.json"),recorded("metro_fitted.json")["sites"]


def fill(root,city):
    seattle = city=="Seattle"
    archive = recorded("hour_ab_source.json" if seattle else "metro_ab.json")
    byday = defaultdict(lambda:defaultdict(list))
    costs,old,points,percent = {},set(),{},{}
    for public,private,ref,summary in panels(root,city):
        visible,answer = (json.loads(path.read_bytes()) for path in (public,private))
        check(digest(wire(visible))==ref["roster"] and digest(wire(answer))==ref["answers"])
        for name,rows in visible["requests"].items():
            b = (grid(root/"hourAB",archive,name,"B") if seattle else
                 dense(root/"metroAB",archive,name,"B"))[0]
            library = sorted(map(m8,example(b,0)))
            flags = summary[name]["flags"]
            masked = {}
            for (s,v),d in zip(rows,answer["answer"][name],strict=True):
                instant = datetime.fromisoformat(s)
                g = 4*int(instant.weekday()>4)+instant.hour//6
                masked[instant] = g,(s,v,v)
                z = name,s
                if flags[g]:
                    old.add(z)
                costs[z] = d
                byday[s[:10]][name].append(z)
            for row in example(masked,0):
                z = name,row[0]
                points[z] = m8(row)
                percent[z] = bisect_right(library,points[z])*10**6//len(library)
    check(points.keys()==costs.keys())
    return byday,points,percent,old,costs


def queue(data,portion):
    days,marks,ranks,old,_ = data
    benefit = lambda z:(-marks[z],z)
    priority = lambda z:(-ranks[z],-marks[z],z)
    for day,sites in sorted(days.items()):
        sizes = {k:sum(z in old for z in rows) for k,rows in sites.items()}
        total = sum(sizes.values())
        if not total:
            continue
        local = {k:portion*n//4 for k,n in sizes.items()}
        fixed,openings,proposals = [],[],[]
        for k,group in sites.items():
            ranked = sorted(group,key=benefit)
            fixed.extend(ranked[:local[k]])
            openings.extend(ranked[local[k]:])
            if local[k]==0:
                u = min(group,key=priority)
                if ranks[u]>=900000:
                    proposals.append(u)
        yield day[:4],fixed,sorted(openings,key=benefit),total-len(fixed),sorted(proposals,key=priority)


def reference(schedule,scores,label):
    fraction = int(label[-1]) if label.startswith("ratio") else 0
    price = 0 if label=="free" else 81920
    budget = int(label[3:])*4096 if label.startswith("cap") else 4096000000000
    paid = set()
    tally = Counter()
    changes = []
    remaining = {}
    count = 0
    for y,fixed,ordered,capacity,candidates in schedule:
        protected = set()
        cash = remaining.setdefault(y,budget)
        for v in candidates:
            size = capacity-len(protected)
            if size==0 or tally[v[0]]>=4 or label=="base":
                continue
            current = [z for z in ordered if z not in protected][:size]
            if v in current:
                protected.add(v)
                continue
            count += 1
            donor = current[-1]
            cost = scores[donor]-scores[v]
            check(cost>=0)
            if scores[v]>=price and 4*scores[v]>=fraction*scores[donor] and cash>=cost:
                cash -= cost
                protected.add(v)
                changes.append((v,donor,cost))
        remaining[y] = cash
        grant = fixed+sorted(protected)+[z for z in ordered if z not in protected][:capacity-len(protected)]
        check(len(set(grant))==capacity+len(fixed))
        paid.update(grant)
        tally.update(k for k,t in grant)
    return paid,changes,count,remaining

def items(answers,chosen):
    spend = Counter()
    hit = 0
    for z in sorted(answers):
        spend[z[0]] += 20 if z in chosen else answers[z]
        hit += int((answers[z]<=20)==(z not in chosen))
    return spend,hit


def audit(root,city,records):
    data = fill(root,city)
    days,scores,labels,old,truth = data
    check(len(truth)==records["visible"])
    origin,basehit = items(truth,old)
    cap = Counter(t[:10] for k,t in old)
    masks = set()
    policies = records["results"]
    checked = trials = events = 0
    for n in (0,3):
        calendar = list(queue(data,n))
        base,_,_,_ = reference(calendar,scores,"base")
        measures,start_hits = items(truth,base)
        for key,actual in policies.items():
            a,label = key.split("_")
            if int(a)!=n:
                continue
            chosen,swaps,count,balance = reference(calendar,scores,label)
            mask = digest(wire(sorted(chosen)))
            masks.add(mask)
            check(mask==actual["digest"] and len(chosen)==actual["paid"]==len(old))
            check(Counter(t[:10] for k,t in chosen)==cap)
            cost,hits = items(truth,chosen)
            delta = {k:origin[k]-cost[k] for k in origin}
            site,period = Counter(),Counter()
            for k,d in delta.items():
                site[k[:-5]] += d
                period[str((int(k[-4:])-2016)//2)] += d
            check(site==actual["sites"] and period==actual["period"] and hits-basehit==actual["hit"])
            check(sum(delta.values())==actual["save"] and sum(cost.values())==actual["total"])
            check([sum(int((d>0)-(d<0)==s) for d in delta.values()) for s in (1,0,-1)]==
                  [actual[k] for k in ("win","tie","lose")])
            check(actual["threshold"]==(len(cost)>=40 and actual["win"]>=35 and hits>=basehit
                  and min(period.values())>0 and sum(d>0 for d in site.values())>=4))
            checked += 1
            if label!="base":
                check(len(swaps)==actual["accepted"] and count==actual["attempts"])
                check(digest(wire(swaps))==actual["transfers"] and actual["balance"]==balance)
                check(sum(scores[z] for z in base)-sum(scores[z] for z in chosen)==actual["credit"])
                check([sum(measures.values())-sum(cost.values()),hits-start_hits]==actual["delta"])
                check([sum(truth[t[i]]-20 for t in swaps) for i in range(2)]==
                      [actual["actual_price"],actual["displaced"]])
                trials += count
                events += len(swaps)
    check(checked==24)
    return dict(days=len(days),proposals=trials,exchanges=events,distinct_masks=len(masks),
                positions=checked*len(truth),replayed_reads=checked*len(old),policies=checked)


if __name__=="__main__":
    book = recorded("daily_budget.json")
    report = {k:audit(Path(sys.argv[1]),k,v) for k,v in book["rows"].items()}
    check(sum(r["proposals"] for r in report.values())+book["tests"]["calls"]==book["native"])
    check(sum(r["exchanges"] for r in report.values())==
          book["native"]-book["rejected"]-book["tests"]["calls"]+book["tests"]["rejected"])
    print(json.dumps(report,sort_keys=True,indent=2))
