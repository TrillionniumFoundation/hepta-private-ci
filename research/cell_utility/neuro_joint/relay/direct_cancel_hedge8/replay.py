"""Replay only already scheduled purchases and selected binary-tree clocks."""
from collections import Counter
from hashlib import sha256
from struct import Struct
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_prior_clock8 import replay as previous
from ..direct_cancel_prior_clock8.schedule import PRIORS,MAIN,slots
from ..direct_cancel_quota8.service import (census,ORDERS,PANELS,PRIMARY,CELLS,PERIODS,
                                            Z,add,sender,STATIC)
from .blend import reports,MODES
from .squares import Plus


TAGS = previous.TAGS
FRAME = Struct(">"+str(3*len(MODES)*len(TAGS))+"I")


def block(data):
    x = FRAME.unpack(data)
    rows = tuple(zip(x[::3],x[1::3],x[2::3],strict=True))
    return tuple(rows[j:j+len(MODES)] for j in range(0,len(rows),len(MODES)))


def rebuild(contract,events):
    policies = contract["contracts"]
    routes = {tag:tuple(policies[tag]["boundaries"]) for tag in TAGS}
    network = {e:Plus() for e in sorted(set(routes.values()))}
    periods = [[] for c in CELLS]
    for pair,p,_,_ in events:
        periods[sender(pair[0])].append(int(p))
    blocks,snapshots = slots(periods)
    last = {e:0 for e in network}
    own = [dict.fromkeys(PERIODS,Z) for _ in CELLS]
    h = sha256()
    out = []
    tallies = {tag:Counter() for tag in TAGS}
    i = 0
    for r in range(max(map(len,periods))):
        for c in CELLS:
            if r>=len(periods[c]):
                continue
            pair,p,old,y = events[i]
            i += 1
            check(int(p)==periods[c][r] and sender(pair[0])==c,"calendar")
            local = own[c][p]
            paid = p!="3" and sum(local)<PRIMARY
            check(paid==(y is not None),"acquisition")
            if p=="3":
                offered = [(STATIC["default"][p],)*len(MODES)]*len(TAGS)
            else:
                index = int(p)-1
                offered = []
                for tag in TAGS:
                    route = routes[tag]
                    link = network[route]
                    remote = link.remote[c][p]
                    u = link.lifted[c][1][index]
                    counts = snapshots[last[route]][index]
                    expected = sum(v*v for j,v in enumerate(counts) if j!=c)
                    check(u==expected,"public weights")
                    prior = PRIORS[tag.split("/")[0]][index]
                    offers = reports(prior,local,remote,u)
                    offered.append(offers)
                    tallies[tag][prior[0],sum(local),sum(remote),u] += 1
            check(previous.unpack(old)==tuple(rows[0] for rows in offered),"original pooled forecast")
            data = FRAME.pack(*(v for candidates in offered for row in candidates for v in row))
            check(block(data)==tuple(offered),"ABI")
            h.update(encoded([c,r,pair,paid]))
            h.update(data)
            out.append((pair,p,data,y))
            if paid:
                own[c][p] = add(local,tuple(int(z==y) for z in range(3)))
        if (r+1)%8==0:
            epoch = (r+1)//8
            for route,link in network.items():
                if epoch in route:
                    link.exchange(epoch,own)
                    last[route] = epoch
    check(i==len(events),"appointments")
    extra = {}
    for tag in TAGS:
        route = routes[tag]
        link = network[route]
        wire = link.finish().get("wire",0)
        check(wire==policies[tag]["wire"],"original byte bill")
        extra[tag] = link.extra_wire-wire
        check(extra[tag]==56*len(route),"extension")
    return dict(forecasts=h.hexdigest(),extra=extra),out,tallies


def select(fx,streams,bought,reference):
    old,tapes = previous.select(fx,streams,bought)
    check(old==reference,"earlier clock, predictions and purchases")
    commitments,stream,meta = {},{},{}
    for tag,contract in old["panels"].items():
        commitments[tag],stream[tag],meta[tag] = rebuild(contract,tapes[tag])
    return commitments,stream,meta
