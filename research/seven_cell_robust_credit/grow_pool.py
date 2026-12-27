"""Post-release replay. Share the original observed city-day volume across eligible stations."""
from collections import Counter,defaultdict
from pathlib import Path
import json
import sys

from deferred_check import wire
from fremont_reference import recorded
from grow_temporal import innovation
from hour_numeric import Kernel,MAX,scoring
from scale_audit import check
from settle_split_check import digest


def original(row,flags):
    from datetime import date
    s,i = row
    return bool(flags[s][4*int(date.fromisoformat(i[:10]).weekday()>=5)+int(i[-2:])//6])


def schedule(visible,settings,api):
    known = {}
    day = defaultdict(list)
    for site,items in sorted(visible.items()):
        med = innovation(items)
        for rows in scoring(items,[(28,0,16),(28,0,8)],api):
            for t,(x,a,b) in rows:
                k = site,t
                day[t[:10]].append(k)
                known[k] = dict(X=x,A16=a,A8=b,M8=min(MAX,a+med[t]//8))
    flags = {k:settings[k]["flags"] for k in visible}
    plans = defaultdict(set)
    for d,rows in sorted(day.items()):
        old = [k for k in rows if original(k,flags)]
        plans["old"].update(old)
        for t in ("X","A16","A8","M8"):
            ranked = sorted(rows,key=lambda k:(-known[k][t],k))
            plans["share_"+t].update(ranked[:len(old)])
            local = Counter(s for s,_ in old)
            for key in ranked:
                if local[key[0]]:
                    plans["keep_"+t].add(key)
                    local[key[0]] -= 1
    return plans,day


def perfect(ans,days,old):
    # Same station AND day, then permit one unit per new winning station-year.
    ideal = set()
    for d,rows in days.items():
        left = Counter(k[0] for k in rows if k in old)
        for k in sorted(rows,key=lambda k:(-ans[k],k)):
            if left[k[0]]:
                ideal.add(k)
                left[k[0]] -= 1
    positive = set(k for k,s in old)
    moved = set(ideal)
    extra = 35-len(positive)
    trace = []
    for station in sorted(set(k for k,s in ans)-positive):
        options = []
        for k in ans:
            if k[0]!=station or ans[k]<=20:
                continue
            offers = [z for z in days[k[1][:10]] if z in moved and z[0] in positive]
            if offers:
                give = min(offers,key=lambda o:(ans[o],o))
                options.append((ans[give]-ans[k],k,give))
        if options:
            gap,receive,give = min(options)
            moved.remove(give)
            moved.add(receive)
            trace.append([give[0],receive[0],ans[receive]-20,ans[give]-20])
        if len(trace)==extra:
            break
    return dict(upper=ideal,shift=moved),trace


def account(ans,old,new):
    def totals(mask):
        count = Counter()
        hit = Counter()
        cost = Counter()
        for z,d in ans.items():
            station = z[0]
            paid = z in mask
            count[station] += int(paid)
            cost[station] += 20 if paid else d
            hit[station] += int(paid==(d>20))
        return count,hit,cost
    a,b,c = totals(old)
    x,y,z = totals(new)
    check(Counter(t[:10] for k,t in old)==Counter(t[:10] for k,t in new))
    def flows(plan):
        return Counter((s,t[:10]) for s,t in plan)
    moved = sum((flows(new)-flows(old)).values())
    shifted = sum((x-a).values())
    gain = {k:c[k]-z[k] for k in a}
    def combine(which):
        r = Counter()
        for k,v in gain.items():
            r[which(k)] += v
        return r
    bysite = combine(lambda k:k[:-5])
    block = combine(lambda k:(int(k[-4:])-2016)//2)
    win = sum(d>0 for d in gain.values())
    dh = sum(y.values())-sum(b.values())
    good = (win>=35 and len(a)>=40 and dh>=0 and min(block.values())>0 and sum(v>0 for v in bysite.values())>=4)
    return dict(win=win,lose=sum(d<0 for d in gain.values()),tie=sum(d==0 for d in gain.values()),
                hit=dh,save=sum(gain.values()),total=sum(z.values()),paid=len(new),daily_moved=moved,
                across_sites=shifted,digest=digest(wire(sorted(new))),sites=bysite,period=block,
                threshold=good,worst=min(gain.items(),key=lambda v:v[1]),old_zero_win=sum(
                a[k]==0 and gain[k]>0 for k in gain))


def review(root,native):
    actions,days,truth = defaultdict(set),{},{}
    known = {}
    api = Kernel(native)
    try:
        for i in range(5):
            run = root/f"growTrial{i}a"
            data = json.loads((run/"visible.json").read_bytes())
            ref = recorded(f"grow_release{i}.json")
            check(digest(wire(data))==ref["roster"])
            items = data["requests"]
            plans,calendar = schedule(items,recorded(f"grow_stage{i}.json")["prior"],api)
            for name,mask in plans.items():
                actions[name].update(mask)
            days.update(calendar)
            known.update(ref["records"])
        # Only scoring and the two explicitly labelled upper bounds may see outcomes.
        for i in range(5):
            run = root/f"growTrial{i}a"
            ans = json.loads((run/"outcomes.json").read_bytes())
            ref = recorded(f"grow_release{i}.json")
            check(digest(wire(ans))==ref["answers"])
            data = json.loads((run/"visible.json").read_bytes())
            for k,vals in ans["answer"].items():
                for (s,x),d in zip(data["requests"][k],vals,strict=True):
                    truth[k,s] = d
        check(len(truth)==sum(map(len,days.values()))==122647 and len(known)==46)
        old = actions["old"]
        for k,v in known.items():
            rows = sorted(z for z in truth if z[0]==k)
            check(digest(wire([j for j,z in enumerate(rows) if z in old]))==v["scores"]["old"][3])
        options,trace = perfect(truth,days,old)
        answers = {k:account(truth,old,v) for k,v in {**actions,**options}.items()}
        lower = 35-sum(x["scores"]["old"][2]>0 for x in known.values())
        a = answers["shift"]
        equality = a["threshold"] and lower==a["across_sites"]==a["daily_moved"]==len(trace)
        return dict(native=api.calls,days=len(days),with_read=len({s[:10] for k,s in old}),bound=lower,
                    shift_equality=equality,transfers=trace,results=answers)
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
