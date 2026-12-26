from collections import Counter
import json
from statistics import mean,median

from .lock import HERE
from .replay import STAGES
from .wire import KINDS


def read(file):
    return json.loads((HERE/file).read_text())


def outcomes(data,mode):
    rows = [r[mode] for r in data["panels"].values()]
    events = [v for r in rows for v in r["waves"]]
    adopted = [v for v in events if v["reason"]=="accepted"]
    later = []
    for cases in data["panels"].values():
        ours = cases[mode]["waves"]
        base = cases["matched"]["waves"]
        for i,v in enumerate(ours[:-1]):
            if v["reason"]=="accepted":
                later.append(ours[i+1]["observed"]["brier"]-base[i+1]["observed"]["brier"])
    proposals = [v for v in events if v["candidate"] is not None]
    return dict(ledger=dict(sum((Counter(v["bill"]) for v in events),Counter())),
                nominal=sum(v["nominal"] for v in events),fees=sum(v["fee"] for v in events),
                terminal=sum(v["fee"] for v in events if v["unused"]),
                minimum=min(v["nominal"]-v["fee"] for v in events),balance=min(v["balance"] for v in events),
                decisions=dict(Counter(v["reason"] for v in events)),
                accepted_terminal=sum(v["unused"] for v in adopted),
                rejected_improving=sum(v["candidate"]<0 and v["reason"]!="accepted" for v in proposals),
                change=mean(v["train"] for v in events),used=len(later),
                next_better=sum(x<0 for x in later),next_worse=sum(x>0 for x in later),
                next_worst=max(later,default=None),**{category:{metric:mean(r[category][metric] for r in rows)
                for metric in ("brier","hit")} for category in ("all","later")})


def compare(data,mode,ref):
    gaps = {k:v[mode]["later"]["brier"]-v[ref]["later"]["brier"] for k,v in data["panels"].items()}
    return dict(mean=mean(gaps.values()),best=min(gaps.values()),worst=max(gaps.values()),
                wins=sum(x<0 for x in gaps.values()),losses=sum(x>0 for x in gaps.values()))


def profile(clock,mode,axis=1):
    paths = []
    for entry in clock["panels"].values():
        samples = [[v[axis] for v in t] for t in entry[mode]]
        row = dict(zip(STAGES,(sum(v) for v in zip(*samples,strict=True)),strict=True))
        row["including_price"] = sum(row.values())-row["audit"]
        row["without_price"] = row["including_price"]-row["price"]
        row["terminal"] = sum(samples[-1][1:-1])
        paths.append(row)
    return {k:round(median(r[k] for r in paths)/1e6,4) for k in paths[0]}


if __name__=="__main__":
    data = read("results.json")
    for k,v in data["panels"].items():
        print(k,*[round(v[m]["later"]["brier"],7) for m in KINDS])
    for m in KINDS:
        print(m,outcomes(data,m))
    for ref in ("matched","random"):
        print("previous minus",ref,compare(data,"previous",ref))
    for f in ("timing.json","timing_repeat.json"):
        c = read(f)
        print(f,c["total"],c["binding"],c["projection"])
        for m in KINDS:
            print(m,"wall",profile(c,m,0),"cpu",profile(c,m,1))
