"""Independent complete trace partition, feedback bounds and score verification."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json
import sys

from desk_panel import ACTION,PANELS,body,digest,episodes,require,stamp
from desk_witness import MODES,load


def rollout(path,bank):
    # Rebuild from scratch, including the value carried by an incorrect tool call.
    seen,actions,marks = [],[],[]
    token = 43
    total = 0
    for j in path:
        a = bank[j]
        seen.append(j)
        actions.append(a)
        correct = a==ACTION[j]
        if a==4:
            return [seen,actions,marks,correct,total]
        n = (29*token+41*a+7)%997+1
        value = 1+(token+23*a)%101
        after = path[len(seen)] if correct else None
        marks.append([a,token,n,value,after])
        if not correct:
            return [seen,actions,marks,False,-1]
        total += value
        token = n
    raise ValueError("no stop")


def verify(root,record):
    names,table = load(root)
    require(record["catalog"]==stamp() and record["inputs"]==digest([names,table]),"metadata")
    reports = {k:json.loads((root/f"desk_{k}_counts.json").read_bytes()) for k in MODES}
    result = {}
    for label in PANELS[1:]:
        groups = [defaultdict(int) for t in table]
        chain = sha256()
        costs = [0,0,0,0]
        totals = [[0,0,0,0,0] for t in table]
        sizes = []
        for i,path in enumerate(episodes(label)):
            sets = {}
            for j,row in enumerate(table):
                event = rollout(path,row)
                calls = len(event[2])
                ok = int(event[3])
                if ok:
                    groups[j][path[0]]+=1
                for pos,v in enumerate((1,ok,calls,int(not ok and event[1][-1]==4),len(event[1]))):
                    totals[j][pos]+=v
                key = tuple(event[1])
                value,users = sets.setdefault(key,(event,[]))
                require(event==value,"state divergence")
                users.append(j)
                costs[2]+=1
                costs[3]+=calls
            sizes.append(len(sets))
            for event,ids in sets.values():
                chain.update(body([i,event,ids])+b"\n")
                costs[0]+=1
                costs[1]+=len(event[2])
        out = record["results"][label]
        require(out["sizes"]==sizes and out["totals"]==costs and out["observations"]==chain.hexdigest()
                and out["cases"]==[x[:3] for x in totals],"witness coverage")
        summary = []
        for (mode,arm,title),row,wins in zip(names,totals,groups,strict=True):
            obs = reports[mode][arm][title][label]
            require(row==obs["totals"] and sum(wins.values())==row[1],"summary")
            # Number of successful paths, represented starts, forced losses and success pairs.
            n = len(wins)
            summary.append([row[1],n,row[1]-n,sum(k*(k-1)//2 for k in wins.values()),max(wins.values(),default=0)])
        result[label] = dict(confirmed=costs,width=[min(sizes),max(sizes)],feedback=summary)
    return dict(names=names,policy_count=len(table),distinct=len(set(map(tuple,table))),results=result)


if __name__=="__main__":
    root = Path(sys.argv[1])
    print(body(verify(root,json.loads((root/"desk_witness.json").read_bytes()))).decode())
