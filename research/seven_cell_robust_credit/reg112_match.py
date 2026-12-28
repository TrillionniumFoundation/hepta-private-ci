"""Collect only task metadata and matching indicators before freezing the experiment."""
from hashlib import sha256
from collections import defaultdict,Counter
from reg112_catalog import obtain
from lineage_source import wire,digest,check
import json,sys

MODELS=["GPT-4o (Inspect)","o1 (Inspect)","o3 (Inspect)","Gemini 3 Pro"]
KEYS=("task_version","task_source","task_family","human_minutes","scaffold","time_limit")


def table():
    data=obtain()
    check(sha256(data).hexdigest()=="609f904f4b6ae32129388da89d036e00bac511ad94223d2be1e58fc2b45b55cd")
    by=defaultdict(lambda:[[] for _ in MODELS])
    runs=set()
    for line in data.splitlines():
        row=json.loads(line)
        if row["alias"] not in MODELS:
            continue
        name=row["task_id"]
        r=row["run_id"]
        check(r is not None and r not in runs and row["cloned"]==0)
        by[name][MODELS.index(row["alias"])].append(row)
        runs.add(r)
    check(len(by)==228 and len(runs)==4176)
    result={}
    for name,groups in by.items():
        raw=sum(groups,[])
        coverage={k:len({r[k] for r in raw}) for k in KEYS}
        same=[k for k in KEYS if coverage[k]>1]
        result[name]=(groups,same)
    return result


if __name__=="__main__":
    matched=table()
    sizes=Counter()
    families=Counter()
    different=Counter()
    sources=Counter()
    for name,(groups,issue) in matched.items():
        sizes[str([len(g) for g in groups])]+=1
        different[" ".join(issue)]+=1
        if not issue and min(map(len,groups))>=4:
            r=groups[0][0]
            families[r["task_family"]]+=1
            sources[r["task_source"]]+=1
    sys.stdout.buffer.write(wire(dict(sizes=sizes,issues=different,n=sum(families.values()),
                                      families=sorted(families.values()),sources=sources)))
