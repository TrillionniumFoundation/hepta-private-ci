"""Deletion diagnostics on frozen choices only. Keep the registered trial intact."""
from collections import Counter
import json
from pathlib import Path
import sys

from season_run import file
from season_market import ALL,check,digest
from season_summary import final,selection

PAIRS = (("cache","M8"),("both","M8"),("right","M8"),("switch","M8"),
         ("switch","cache"),("switch","gepa"),("switch","right"),("switch","boost"),
         ("switch","both"),("guard","gepa"),("guard","cache"))


def load(root):
    panels = []
    for i in range(5):
        home = root/str(i)
        report,call,row = [file(f"season_{k}_{i}") for k in ("panel","actions","score")]
        def read(k,ref):
            blob = (home/k).read_bytes()
            check(digest(blob)==ref)
            return json.loads(blob)
        x = read("visible",report["visible"])
        y = read("answers",report["answers"])
        masks = read("choices",call["actions"])
        indices = selection(row)
        for key,z in masks.items():
            records = []
            for j,ids in enumerate(z):
                active = set(ids)
                loss,hits = Counter(),Counter()
                for t,((stamp,_),delta) in enumerate(zip(x[key],y[key],strict=True)):
                    loss[stamp[:10]] += 20 if t in active else delta
                    hits[stamp[:10]] += int((t in active)==(delta>20))
                check(row["table"][key][j]==[sum(hits.values()),sum(loss.values()),len(active)])
                records.append((loss,hits))
            panels.append((i,key,indices,records))
    return panels


def drop(scores):
    total = [sum(s.values()) for s in scores]
    result = []
    # Same-station, same-calendar-day across stations, or one station-day.
    for show in (lambda k:k[1],lambda k:k[2],lambda k:k):
        groups = [Counter() for j in scores]
        for j,values in enumerate(scores):
            for key,value in values.items():
                groups[j][show(key)] += value
        data = [[key,*[t-s[key] for t,s in zip(total,groups,strict=True)]] for key in groups[0]]
        result.append(dict(groups=len(data),min_savings=min(data,key=lambda v:v[1]),
                           max_savings=max(data,key=lambda v:v[1]),min_hits=min(x[2] for x in data),
                           nonpositive=sum(x[1]<=0 for x in data),fewer_hits=sum(x[2]<0 for x in data)))
    return dict(full=total,by=dict(zip(("station","date","station_day"),result,strict=True)))


def analyse(root):
    summary = final()
    panels = load(root)
    results = {}
    for p,q in PAIRS:
        scores = [{},{}]
        for i,k,idx,series in panels:
            a,b = series[idx[p]],series[idx[q]]
            check(set(a[0])==set(b[0]))
            for day in sorted(a[0]):
                scores[0][i,k,day] = b[0][day]-a[0][day]
                scores[1][i,k,day] = a[1][day]-b[1][day]
        val = drop(scores)
        if p in summary["comparisons"] and q in summary["comparisons"][p]:
            r = summary["comparisons"][p][q]
            check(val["full"]==[r["savings"],r["hits"]])
        results[p+"-"+q] = val
    return dict(posthoc=True,refit=False,pairs=results)


if __name__=="__main__":
    print(json.dumps(analyse(Path(sys.argv[1])),indent=2,sort_keys=True))
