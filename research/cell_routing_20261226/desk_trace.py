"""Recompute local course, all actions, terminal counts and teacher support masks."""
from hashlib import sha256
import json
from pathlib import Path

from desk_panel import ACTION,CARDS,PANELS,TEACHERS,attempt,digest,episodes,require,stamp
from desk_sdk import replay
from open_decoder import BASE
from bias_model import PIN as M_PIN


def policy(observation,k):
    p,v = observation["profile"],observation["values"]
    source = M_PIN if k=="m" else sha256((BASE/"open_weights.json").read_bytes()).hexdigest()
    require(k in TEACHERS and p["source"]==source and p["key"]==k and p["catalog"]==stamp() and
            len(v)==480 and p["actions"]==digest(v) and len(set(p["readout"]))==5,"teacher")
    require(all(row[0]==0 and len(row)==5 and all(type(c) is int and abs(c)<2**31 for c in row)
                for row in v),"margins")
    require(len(p["checks"])==6 and all(a<.001 and b<.01 for i,n,a,b in p["checks"]),"sampling")
    return [max(range(5),key=row.__getitem__) for row in v]


def trace(table,path):
    actions,ok = attempt(table,path)
    events,accepted,value = replay(path,actions)
    require(ok==accepted,"controller")
    return [path[:len(actions)],actions,events,accepted,value]


def analyze(paths,events):
    totals = [0]*5
    cuts = [0]*5
    groups = [[0,0,0] for _ in range(6)]
    for path,(seen,actions,marks,ok,value) in zip(paths,events,strict=True):
        require(seen==path[:len(actions)] and replay(path,actions)==(marks,ok,value),"transcript")
        t = CARDS[path[0]][0]%6
        for i,x in enumerate((1,int(ok),len(marks))):
            totals[i] += x
            groups[t][i] += x
        totals[3] += int(not ok and actions[-1]==4)
        totals[4] += len(actions)
        if not ok:
            cuts[len(actions)-1]+=1
    require(sum(cuts)+totals[1]==totals[0],"cuts")
    return dict(totals=totals,first_error=cuts,groups=groups,transcript=digest(events),
                wins="".join(str(int(row[3])) for row in events))


def summary(table,panel):
    paths = list(episodes(panel))
    return analyze(paths,[trace(table,path) for path in paths])


def cardinality(table):
    correct = [int(x==y) for x,y in zip(table,ACTION,strict=True)]
    return [sum(correct[i:i+40]) for i in range(0,480,40)]


def sources(src):
    docs = {k:json.loads((Path(src)/("desk_"+k+".json")).read_bytes()) for k in TEACHERS}
    return {k:policy(doc,k) for k,doc in docs.items()},digest(docs)


def masks(reports,panel):
    wins = [reports[k][panel]["wins"] for k in TEACHERS]
    flags = [sum(int(v)<<j for j,v in enumerate(t)) for t in zip(*wins,strict=True)]
    return flags,dict(patterns=[flags.count(j) for j in range(8)],
                      union=[sum(bool(n&j) for n in flags) for j in range(8)])


def verify(src,doc):
    tables,ident = sources(src)
    rows = {k:{name:summary(t,name) for name in PANELS} for k,t in tables.items()}
    require(doc["source"]==ident and doc["catalog"]==stamp() and doc["executed"]==rows,"SDK provenance")
    flags = {name:masks(rows,name) for name in PANELS}
    require(doc["coverage"]=={k:r for k,(v,r) in flags.items()},"support")
    return flags["train"][0],tables
