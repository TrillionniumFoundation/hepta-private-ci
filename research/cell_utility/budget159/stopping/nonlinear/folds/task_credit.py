"""Audit outcome portability directly from the integers, without model or data loaders."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent


def need(v):
    if not v:
        raise ValueError("inconsistent experiment")


def verify(lock, digest):
    need(sha256((HERE/lock).read_bytes()).hexdigest()==digest)


def differences(steps, i, j):
    fields = Counter()
    by_task = Counter()
    by_teacher = Counter()
    prefix = Counter()
    for source,group,_,n,*p in steps:
        need(all(0<=v<=n for v in p))
        hit,ref = p[i]==n,p[j]==n
        fields["both" if hit and ref else "won" if hit else "lost" if ref else "neither"] += 1
        by_task[group] += int(hit)-int(ref)
        by_teacher[source] += int(hit)-int(ref)
        prefix[group] += F(p[i]-p[j],n)
    need(len(steps)>max(Counter(t[1] for t in steps).values()))
    total = sum(prefix.values())
    worst = min((total-v)/(len(steps)-sum(t[1]==g for t in steps)) for g,v in prefix.items())
    return dict(paths=dict(fields),full_change_by_task=[[g,x] for g,x in sorted(by_task.items()) if x],
                full_change_by_source=[by_teacher[h] for h in range(4)],
                min_full_drop_one=sum(by_task.values())-max(by_task.values()),min_prefix_drop_one=str(worst))


def audit():
    scores,clock,lock = [json.loads((HERE/p).read_bytes()) for p in
                         ("folds_eval.json","folds_time.json","folds.json")]
    verify("folds.json",scores["selection"])
    verify("folds_time.json",scores["time"])
    verify("score_folds.py",scores["evaluation"])
    for name,v in lock["files"].items():
        verify(name,v)
    out = {}
    for domain,n in (("airline",50),("retail",114)):
        d = scores[domain]
        episodes = [s for part in d["parts"] for s in part["success"]]
        tasks = [r for part in d["parts"] for r in part["hits"]]
        need(sorted(t[0] for t in tasks)==list(range(n)))
        need(len(set(tuple(s[:3]) for s in episodes))==len(episodes))
        for m,row in enumerate(lock[domain]):
            need(row["append"]["ticks"]==0 and row["append"]["drift"]<1e-8)
            need(sum(row["arms"]["temporal"]["types"].values())==64)
            need(row["arms"]["frozen"]["digest"][1]==row["arms"]["prior"]["digest"][1])
            need(len(clock[domain]["splits"][m]["passes"])==2)
        out[domain] = {}
        for key,contrast in d["comparisons"].items():
            a,b = key.split("_")
            i,j = [scores["arms"].index(name) for name in (a,b)]
            ports = differences(episodes,i,j)
            total = contrast["overall"]
            need(sum(ports["full_change_by_source"])==total["full"])
            need(sum(F(r[4+i]-r[4+j],r[3]) for r in episodes)/len(episodes)==F(total["prefix"]))
            for panel,labels in (("old",(1,2)),("mini",(3,)),("o4",(4,))):
                ds = [sum(F(t[h][1+i]-t[h][1+j],t[h][0]) for h in labels)/len(labels) for t in tasks]
                entry = total["quality"][panel]
                need(F(entry["delta"])==sum(ds)/n and F(entry["dropped"])==(sum(ds)-max(ds))/(n-1))
                need(entry["losses"]==sum(g<0 for g in ds))
            ratios = [median(p[b]["selected"][0]/p[a]["selected"][0] for p in f["passes"])
                      for f in clock[domain]["splits"]]
            need(ratios==contrast["wall_ratios"])
            ports["all_steps_cpu_faster"] = sum(
                p[a]["all"][1]<p[b]["all"][1] for f in clock[domain]["splits"] for p in f["passes"])
            out[domain][key] = ports
    return out


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,indent=2))
