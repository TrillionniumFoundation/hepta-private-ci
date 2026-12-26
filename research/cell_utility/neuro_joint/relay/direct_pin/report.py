from collections import Counter
import json
from statistics import median

from .lock import HERE
from .replay import FIELDS,MODES,STAGES
from .wire import LOSSES,POLICIES


def read(path):
    return json.loads((HERE/path).read_text())


def details(data,mode,loss,policy):
    entries = [v[mode]["paths"][loss] for group in data["panels"].values() for v in group]
    rows = [entry[policy] for entry in entries]
    totals = dict(zip(FIELDS,map(sum,zip(*(v for row in rows for v in row["waves"]),strict=True)),strict=True))
    def costs(k):
        return [sum(w[-1] for w in e[k]["waves"]) for e in entries]
    def compare(k):
        benefits = [u-v for u,v in zip(costs(k),costs(policy),strict=True)]
        return dict(saved=sum(benefits),low=min(benefits),high=max(benefits),wins=sum(b>0 for b in benefits),
                    ties=benefits.count(0),losses=sum(b<0 for b in benefits))
    return dict(**totals,minimum=min(r["stop"][1] for r in rows),stop=dict(Counter(r["stop"][0] for r in rows)),
                absolute=compare("absolute"),optimistic=compare("optimistic"))


def profile(clock,mode,loss,policy,axis=1):
    records = []
    for p in clock["panels"].values():
        for case in p["roots"]:
            data = case[mode][loss][policy]
            waves = [data] if "raw_sha256" in clock else data
            values = zip(*([v[axis] for v in row] for row in waves),strict=True)
            stages = [sum(samples) for samples in values]
            records.append(stages+[stages[1]+stages[2]])
    metrics = [round(median(row)/1e6,4) for row in zip(*records,strict=True)]
    return dict(zip((*STAGES,"both"),metrics,strict=True))


if __name__=="__main__":
    data = read("results.json")
    clocks = [read(filename) for filename in ("timing.json","timing_repeat.json")]
    for c in clocks:
        print({k:v for k,v in c.items() if k!="panels"})
    for m in MODES:
        for l in LOSSES:
            for p in POLICIES:
                print(m,l,p,details(data,m,l,p))
                for c in clocks:
                    print("cpu",profile(c,m,l,p),"wall",profile(c,m,l,p,0))
