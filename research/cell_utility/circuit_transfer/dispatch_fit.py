"""Lock decisions after paired public training jobs. This file never reads a serving label."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np
from scipy.linalg import cho_factor,cho_solve
import dispatch_worker as w
from dispatch_worker import GRID,check,key,wire

MATCHINGS = ((1,0,3,2),(2,3,0,1),(3,2,1,0))
HERE = Path(__file__).resolve().parent


def independent(parts):
    rows = [v for ep in parts for v in ep]
    shared = list(w.sc.OLD)
    words = sorted({k for _,_,hist,name in rows for k in hist+[name]}-set(shared))
    labels = shared+sorted({v[3] for v in rows}-set(shared))
    x = np.zeros((len(rows),257),np.int64)
    x[:,64] = 1
    y = np.zeros((len(rows),len(labels)),np.int64)
    for j,(left,right,history,act) in enumerate(rows):
        for start,n in ((0,left),(193,right)):
            x[j,start:start+64] = np.unpackbits(np.frombuffer(n.to_bytes(8,"little"),dtype=np.uint8),
                                                 bitorder="little")
        for position,word in enumerate(history):
            if word not in shared:
                x[j,129+words.index(word)] = 1
                if position+1==len(history):
                    x[j,65+words.index(word)] = 1
        y[j,labels.index(act)] = 1
    ids = np.flatnonzero(x.any(0))
    g,h = x.T@x,x.T@y
    g.flat[::258] += 4
    q = np.rint(cho_solve(cho_factor(g.astype(float),lower=True),h)*2**24).astype(np.int64)
    check(abs(q).max()<=8*2**24)
    residual = g@q-(2**24)*h
    check(abs(residual).max()<=2**18)
    loss = int((residual**2).sum())
    check(loss<=2**36)
    digest = sha256(wire([words,labels,ids.tolist()]))
    digest.update(q[ids].astype("<i8").tobytes())
    check(not q[~x.any(0)].any())
    return [len(rows),len(ids),len(labels)],[loss,digest.hexdigest()]


def checked(rows,folder,slot,phase):
    receipt = rows["receipt"]
    check(rows["slot"]==slot and rows["phase"]==phase and not rows["production"])
    r = w.receive((folder/(phase+str(slot))).read_text("ascii"),slot,phase)
    check(key(r)==rows["input"])
    cases = {}
    prefix = w.STEPS if phase=="learn" else range(1,9)
    for (f,_,b,_),episodes in r:
        for c in prefix:
            shape,observed = independent(episodes[:c])
            cases[f,b,c] = (shape,observed)
    check(len(cases)==len(receipt["log"]))
    for ids,log in zip(cases,receipt["log"],strict=True):
        shape,seal = cases[ids]
        check(log[0]==list(ids)+shape and log[-1]==seal)
    return key([r[-1] for r in receipt["log"]])


def profiles(sample):
    receipt = sample["receipt"]
    costs = [[0]*len(GRID) for _ in range(6)]
    total = wall = decisions = tied = 0
    sequence = []
    for j,(info,times,(q,choice),seal) in enumerate(receipt["log"]):
        fold,_,count,n,d,p = info
        check([fold,count]==[j//5,w.STEPS[j%5]])
        check([k for k,_,_ in times]==[(j+h)%2 for h in range(6)])
        check(all(type(v) is int and v>0 for _,a,b in times for v in (a,b)))
        known = [row for row in costs if any(row)]
        scores = [sum(Q(r[k],r[0]) for r in known) for k in range(len(GRID))]
        check(q==GRID[scores.index(min(scores))] and choice==int(16*n<=d*q))
        pair = [int(median(a for k,a,_ in times if k==v)) for v in (0,1)]
        decisions += int(pair[choice]==min(pair))
        tied += int(pair[0]==pair[1])
        total += sum(a for _,a,_ in times)
        wall += sum(b for _,_,b in times)
        for k,q0 in enumerate(GRID):
            costs[fold][k] += pair[int(q0*d>=16*n)]
        sequence.append(pair[choice]-min(pair))
    check(costs==receipt["cost"] and receipt["prior"]==w.winner(w.score(costs,range(6))))
    return dict(correct=decisions,ties=tied,cpu=total,wall=wall,prior=receipt["prior"],
                regret=sum(sequence),last_regret=sum(sequence[15:]))


def select(costs):
    def best(hosts,hold=None):
        values = [w.score(costs[i],[f for f in range(6) if f!=hold]) for i in hosts]
        return w.winner([sum(row) for row in zip(*values,strict=True)])
    totals = []
    for peers in MATCHINGS:
        value = Q(0)
        for f in range(6):
            for i,j in enumerate(peers):
                chosen = best((i,j),f)
                value += Q(costs[i][f][GRID.index(chosen)],costs[i][f][0])
        totals.append(value)
    chosen = MATCHINGS[totals.index(min(totals))]
    selected = [[best((i,j)),best([i]),best(range(4)),*w.QBASE] for i,j in enumerate(chosen)]
    return dict(totals=list(map(str,totals)),peers=list(chosen),paths=selected)


def run(folder):
    records = []
    for i in range(4):
        v = w.restore((folder/f"learn93{i}.z").read_text("ascii"))
        proof = checked(v,folder,i,"learn")
        metrics = profiles(v)
        records.append(dict(teacher=v,seal=proof,metrics=metrics))
    graph = select([r["teacher"]["receipt"]["cost"] for r in records])
    return dict(records=records,graph=graph,production=False)


if __name__=="__main__":
    print(wire(run(Path(sys.argv[1]))).decode("ascii"))
