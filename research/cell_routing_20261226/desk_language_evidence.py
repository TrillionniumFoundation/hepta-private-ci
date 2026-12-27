"""Reconstruct every execution and derive order counts for a correctly routed phrase reader."""
from collections import defaultdict
from hashlib import sha256
from math import perm
import json
from pathlib import Path
import sys

from desk_fit_semantic import decode,fit
from desk_languages import DATA,EXPECTED,NAMES,OBS,TEXT,episodes,stamp
from desk_panel import body,digest,require


def closed(commands):
    # Five predictions when the relevant input is selected. Two starts and four offsets.
    require(len(commands)==5 and all(type(a) is int and 0<=a<=4 for a in commands),"predictions")
    k = sum(a==i for i,a in enumerate(commands[:4]))
    q = sum(a!=4 for a in commands[:4])
    stop = int(commands[4]==4)
    wins = calls = 0
    for n in (3,4):
        wins += 8*perm(k,n)*stop
        calls += 8*perm(k,n)*(1-stop)
        for d in range(min(n,k+1)):
            calls += 8*perm(k,d)*(q-d)*perm(4-d-1,n-d-1)
    return wins,calls


def readers(root):
    reference = None
    rows = {}
    for mode,observed in fit(True,root):
        record = json.loads((root/("desk_sem_"+mode+".json")).read_bytes())
        if mode=="reference":
            require(observed["pins"]==record["pins"] and observed["no_demo"]==record["no_demo"],
                    "frozen inference")
            reference = observed["no_demo"]
        else:
            require(record==observed,"fit")
            for label,pair in sorted(record.items()):
                for method,s in zip(("direct","bp"),pair,strict=True):
                    rows[mode+"/"+label+"/"+method] = s
    for name in ("s","q","m"):
        rows["reference/"+name] = reference[name]
    require(len(rows)==531,"coverage")
    return rows


def replay(path,table):
    seen,act,marks = [],[],[]
    cursor = 43
    total = 0
    for j in path:
        a = table[j]
        seen.append(j)
        act.append(a)
        if a==4:
            return [seen,act,marks,EXPECTED[j]==4,total]
        value = (cursor+23*a)%101+1
        nxt = (29*cursor+41*a+7)%997+1
        future = None if a!=EXPECTED[j] else path[len(act)]
        marks.append([a,cursor,nxt,value,future])
        if future is None:
            return [seen,act,marks,False,-1]
        cursor = nxt
        total += value
    raise ValueError("end")


def evaluate(root):
    rows = readers(root)
    tables = [decode(s) for s in rows.values()]
    count = len(rows)
    winners = [[0]*12 for _ in rows]
    calls = [[0]*12 for _ in rows]
    patterns = [defaultdict(int) for _ in rows]
    sizes = []
    totals = [0]*4
    chain = sha256()
    for i,path in enumerate(episodes()):
        facet = path[0]//40
        require(i%12==facet and all(j//40==facet for j in path),"case order")
        classes = {}
        for j,row in enumerate(tables):
            event = replay(path,row)
            v = int(event[3])
            if v:
                patterns[j][path[0]]+=1
            winners[j][facet]+=v
            calls[j][facet]+=len(event[2])
            totals[2]+=1
            totals[3]+=len(event[2])
            same,ids = classes.setdefault(tuple(event[1]),(event,[]))
            require(same==event,"response")
            ids.append(j)
        sizes.append(len(classes))
        for event,ids in classes.values():
            chain.update(body([i,event,ids])+b"\n")
            totals[0]+=1
            totals[1]+=len(event[2])
    cases = [[len(sizes),sum(a),sum(b)] for a,b in zip(winners,calls,strict=True)]
    require(len(sizes)==4608 and totals[2]==4608*count,"case coverage")
    record = dict(catalog=stamp(),inputs=digest([list(rows),tables]),distinct=len(set(map(tuple,tables))),
                  totals=totals,cases=cases,sizes=sizes,observations=chain.hexdigest())
    matches = 0
    scores = {}
    for j,(label,s) in enumerate(rows.items()):
        correct = sum(a==b for a,b in zip(tables[j],EXPECTED,strict=True))
        hits = sum(winners[j])
        complete = len(patterns[j])
        wins,cost = winners[j],calls[j]
        if s[0]=="1":
            for g,family in enumerate(DATA):
                cmds = [int(s[1+TEXT.index(t)]) for t in family]
                require((wins[g],cost[g])==closed(cmds),"order identity")
                matches+=1
        scores[label] = [int(s[0]),correct,hits,sum(cost),complete,wins,cost]
    return record,scores,matches


def verify(record,witness):
    require(set(witness)==set(record)|{"elapsed"} and type(witness["elapsed"]) is int and
            witness["elapsed"]>0 and all(record[k]==witness[k] for k in record),"SDK witness")


def report(record,scores,matches):
    main = "rank/7/raw_three/direct"
    baseline = scores[main]
    primary = ["rank/7/"+k+"/direct" for k in ("text","raw_s","raw_q","raw_m")]
    singles = [f"rank/{s}/raw_three/direct" for s in (1,2,4)]
    losses = [g for g,a,b in zip(NAMES,baseline[5],scores[primary[0]][5],strict=True) if a<b]
    wins = {k:baseline[2]-scores[k][2] for k in primary+singles}
    return dict(models=len(scores),different=record["distinct"],ordered=record["observations"],
                costs=record["totals"],traces=[min(record["sizes"]),max(record["sizes"])],
                verified_formula=matches,names=NAMES,preregistered=main,deltas=wins,weaker=losses,
                first=not losses and all(wins[k]>0 for k in primary),second=all(wins[k]>0 for k in singles),
                scores={k:v for k,v in scores.items() if "/7/" in k or "/oracle/" in k or
                        k.startswith("reference/") or "/raw_three/" in k or "/chat_three/" in k},
                scores_digest=digest(scores))


if __name__=="__main__":
    folder = Path(sys.argv[1])
    record,scores,matches = evaluate(folder)
    verify(record,json.loads((folder/"desk_langrun.json").read_bytes()))
    print(body(report(record,scores,matches)).decode())
