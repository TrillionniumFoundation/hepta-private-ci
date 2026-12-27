"""Rebuild a four-way relay from public logs and compare every local decision with NumPy."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from massive_bids_peer import SESSION,DEV,FRAMES,bid
from massive_bids_split import calibration
from massive_data import N,FRONT,ROOT
from massive_exchange import setup,hash_stats
from massive_frontier import bank,groups
from massive_growth import problem
from massive_panel import body,require

BITS = (1,2,4,8)


def ask(prices,n,answers):
    request = [SESSION,n,prices]
    expected = sha256(body(request)).hexdigest()
    require(len(answers)==4,"quorum")
    votes = []
    for i,(receipt,peer,ordered) in enumerate(answers):
        require(receipt==expected and type(peer) is int and peer==i and ordered and
                ordered==sorted(set(ordered)) and all(type(a) is int and 1<=a<15 and
                a&BITS[i] for a in ordered),"demand")
        votes.append(ordered)
    clears = []
    for g in product(*votes):
        sent = [m^b for b,m in zip(BITS,g,strict=True)]
        use = [sum(bool(m&b) for m in sent) for b in BITS]
        if all(q<=1 and (q or p==0) for q,p in zip(use,prices,strict=True)):
            clears.append(list(g))
    chosen = [v[0]^b for v,b in zip(votes,BITS,strict=True)]
    count = [sum(bool(m&b) for m in chosen) for b in BITS]
    if clears:
        return clears,None
    require(max(count)>1,"no clear")
    return [],[p+int(c>1) for p,c in zip(prices,count,strict=True)]


def reference():
    task,demo,x,p,panels,_ = problem()
    dev = panels["v"].x[N:FRONT]
    predictions = groups(task,task.owner,dev,p,bank(task,demo,x,p))
    require([r["raw"] for r in calibration()]==DEV,"panel")
    parts = setup("e")
    reference = []
    for i,b in enumerate(BITS):
        table = {}
        take = task.peer[N:FRONT]==i
        truth = task.action[N:FRONT][take]
        for m in range(1,15):
            if m&b:
                rows = [r for j,s in enumerate(parts) if m&BITS[j] for r in s["rows"]]
                actions = predictions[m][take].astype(np.uint8)
                table[str(m)] = [int(np.sum(truth==actions)),sha256(actions.tobytes()).hexdigest(),
                                 hash_stats(sorted(rows))[1]]
        reference.append(table)
    return reference


def verify(report):
    local = report["init"]
    receipts = report["installed"]
    require(len(local)==len(receipts)==4,"peers")
    tables = reference()
    for i,row in enumerate(local):
        require(row["rank"]==i and row["session"]==SESSION and row["calls"]==90 and
                row["table"]==tables[i] and row["ns"]>0,"fit")
    prices = [0]*4
    log = []
    sent = received = 0
    clears = []
    for n,(ticket,answers) in enumerate(report["packets"]):
        require(not clears and ticket==[SESSION,n,prices],"sequence")
        require(answers==[bid(i,t,ticket) for i,t in enumerate(tables)],"local optimum")
        sent += 4*len(body(ticket))
        received += sum(len(body(a)) for a in answers)
        clears,prices = ask(prices,n,answers)
        log.append([ticket[2],len(clears)])
    require(clears and clears==report["clears"],"match")
    graph = clears[0]
    senders = []
    calls = sum(r["calls"] for r in local)
    for i,r in enumerate(receipts):
        m = graph[i]
        expected = [[j,tables[i][str(m^b)]] for j,b in enumerate(BITS) if i!=j and b&m]
        require(r["rank"]==i and r["mask"]==m and r["session"]==SESSION and
                r["trace"]==expected and r["ns"]>0 and r["calls"]==30*len(expected),"restore")
        senders.extend(j for j,v in expected)
        calls += r["calls"]
    require(sorted(senders)==[0,1,2,3],"ownership")
    return dict(session=SESSION,rounds=log,graphs=clears,choices=4*7*118,
                native=calls,requests=sent,responses=received,exits=len(senders))


if __name__=="__main__":
    record = json.loads((ROOT/"massive_bids_log.json").read_bytes())
    sys.stdout.buffer.write(body(verify(record))+b"\n")
