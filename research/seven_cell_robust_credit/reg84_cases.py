"""Frozen issue-to-project and case order. C does not enter any state."""
from collections import Counter
from lineage_source import check,digest,wire
from reg84_calendar import make,read,group

CAL=make()
FRAME=read("84_frame")
PROJECTS=sorted(CAL["counts"])
WEIGHTS=(0,4,16,64,256)
Q=1<<32


def data():
    labels=read("84_labels")
    check(CAL==read("84_calendar") and digest(CAL)==labels["schedule"])
    check(len(labels["records"])==24)
    for i,record in enumerate(labels["records"]):
        check(record["index"]==i)
        if record["status"]!="complete":
            continue
        yes=set(record["positive"])
        cases=[]
        for batch in CAL["stages"]:
            tasks=[]
            for ids in batch:
                g=PROJECTS.index(group(FRAME[ids[0]]))
                tasks.append((g,tuple(int(v in yes) for v in ids)))
            cases.append(tasks)
        check(sum(sum(t) for batch in cases for g,t in batch)==len(yes))
        yield i,cases


def counts(observations):
    out=[[0,0] for _ in PROJECTS]
    for g,y in observations:
        check(y in (0,1))
        out[g][0]+=1
        out[g][1]+=y
    return out


def history(cases,stage):
    return [(g,x) for block in cases[:stage] for g,t in block for x in t[:3]]


def required(cases,j):
    tasks=cases[j]+(cases[0] if j==3 else [])
    return sorted({(g,sum(t[:3])) for g,t in tasks})
