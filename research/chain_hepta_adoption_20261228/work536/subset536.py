"""Exhaustive oracle comparison on small binary models only."""
from pathlib import Path
from collections import Counter
import hashlib
import itertools
import json
import sys

root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from all536 import ALL, OLD, bound, need


def distance(p,q):
    return (p^q).bit_count()


def run(m):
    # Evaluate every policy independently before examining schedule costs.
    table=[bound(m,p) for p in ALL]
    simultaneous=[ALL.index(r[0]) for r in table]
    terminal,=[i for i,q in enumerate(simultaneous) if i==q]
    adj=[]
    witnesses=0
    switched=0
    for p,q in enumerate(simultaneous):
        mask=p^q
        edges=[]
        for target in range(16):
            change=p^target
            if target==p or change & ~mask:
                continue
            _,_,e,x=table[p]
            _,_,f,y=table[target]
            for i in range(4):
                if ALL[p][i]!=ALL[target][i]:
                    need(y[i]-x[i]>e+f)
                    switched+=1
            witnesses+=1
            edges.append(target)
        need((not edges)==(p==terminal))
        adj.append(edges)
    # Bellman recurrence on the acyclic improving graph.
    solved={terminal:(0,0,(terminal,))}
    waiting=set(range(16))-{terminal}
    while waiting:
        done=set()
        for p in sorted(waiting):
            if all(q in solved for q in adj[p]):
                solved[p]=min((d+1,w+distance(p,q),(p,)+path) for q in adj[p]
                              for (d,w,path) in [solved[q]])
                done.add(p)
        need(done)
        waiting-=done
    # Independent exhaustive layered search from each start, retaining
    # the least write cost for every endpoint at each exact depth.
    entries=[]
    for p in range(16):
        reach={p:0}
        depth=0
        while terminal not in reach:
            nxt={}
            for v,w in reach.items():
                for q in adj[v]:
                    nxt[q]=min(nxt.get(q,1000),w+distance(v,q))
            reach=nxt
            depth+=1
            need(depth<=15)
        d,w,path=solved[p]
        need((d,w)==(depth,reach[terminal]))
        need(path[0]==p and path[-1]==terminal and all(b in adj[a] for a,b in zip(path,path[1:])))
        # This extra equality establishes minimum possible writes even
        # when a longer path would be allowed.
        need(w==distance(p,terminal))
        full=[p]
        while full[-1]!=terminal:
            full.append(simultaneous[full[-1]])
            need(len(full)<=16)
        total=sum(distance(i,j) for i,j in zip(full,full[1:]))
        entries.append([len(full)-1,total,d,w])
    return dict(model=m["id"],goal=terminal,admissible_edges=witnesses,
                certified_switched_coordinates=switched,
                next_step=[solved[p][2][1] if solved[p][0] else p for p in range(16)],
                from_flip=solved[15-terminal][2]),entries


def main():
    raw=(OLD/"models531.json").read_bytes()
    need(hashlib.sha256(raw).hexdigest()=="2fd6a1f7c3a524fbaecc0e1d388de10cb0c774692da97a33f22433293467cd0e")
    models=json.loads(raw)
    data=[]
    rows=[]
    reverse=[]
    for m in models:
        r,v=run(m)
        rows+=v
        data.append(r)
        reverse.append(v[15-r["goal"]])
    def summary(table):
        return dict(starts=len(table),full_totals=list(map(sum,zip(*table)))[:2],
                    subset_totals=list(map(sum,zip(*table)))[2:],
                    subset_depth=dict(Counter(r[2] for r in table)),
                    fewer_rounds=sum(r[0]>r[2] for r in table),
                    fewer_writes=sum(r[1]>r[3] for r in table))
    return dict(all_starts=summary(rows),reverse=summary(reverse),models=data,
                edges=sum(r["admissible_edges"] for r in data),
                certified_switches=sum(r["certified_switched_coordinates"] for r in data))


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,separators=(",",":")))
