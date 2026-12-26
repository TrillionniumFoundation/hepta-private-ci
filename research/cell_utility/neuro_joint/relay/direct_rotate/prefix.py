"""Construct each complete public prefix once and verify all roots against the old trajectory."""
from collections import Counter
from dataclasses import dataclass
from time import perf_counter_ns

import numpy as np

from ..direct_bids.bids import FIXED
from ..direct_bids.replay import packet,prices
from ..direct_history.system import solution
from ..direct_history.wire import pack,unpack
from ..direct_hybrid.protocol import LOW,inspect,offer,transfer
from ..direct_hybrid.replay import summary
from ..direct_lexical.wire import restore,separate
from ..direct_line.dyadic import prepare
from ..direct_schur.exact import P,projected
from ..direct_schur.project import SCALAR,audit,choose,install,replies,send_direction
from ..direct_shrink.metric import estimate
from ..direct_shrink.schedule import roster
from ..model import check
from .schedule import distances,profile


@dataclass
class Result:
    vector: np.ndarray
    model: np.ndarray
    final: bytes
    timing: dict


@dataclass
class Request:
    bids: list
    packets: list
    profile: object
    duration: int


def request(root,seq,rows,signals,credits):
    tick = perf_counter_ns()
    bids,packets = [],[]
    for node,i in enumerate(roster(root)[1:],1):
        blob,_ = summary(*rows[i],0,node,seq,signals[i])
        msg = offer(node,seq,credits[i],len(blob),LOW,False,blob)
        decoded = inspect(node,seq,msg,LOW)
        check(decoded.credit==credits[i] and decoded.requested==len(blob),"declaration")
        bids.append(decoded)
        packets.append(blob)
    info = profile(bids)
    return Request(bids,packets,info,perf_counter_ns()-tick)


def candidate(seq,root,rows,signals,state,sources,known):
    begin = perf_counter_ns()
    group = roster(root)
    h = solution(state,P)
    scale = sum(len(y) for a,y in rows)
    g = np.sum([signals[i] for i in group],axis=0)
    lexical,_ = estimate(rows[root][0][:,65:],scale,g,"diagonal")
    base = unpack(pack(h,8),P,8)
    vector,direction = send_direction(lexical,seq)
    dispatched = perf_counter_ns()
    check(direction==FIXED["direction"],"direction")
    items = [sources[i] for i in group]
    exact = [projected(item,vector) for item in items]
    projected_time = perf_counter_ns()
    center,radius,reply,_ = replies(exact,seq)
    check(reply==FIXED["reply"],"terms")
    delivered = perf_counter_ns()
    candidates,decision,bounds,solved = choose(state,base,vector,center,radius)
    beta,alpha = candidates["guard"]
    final = pack(beta,8)+SCALAR.pack(alpha)
    ready = perf_counter_ns()
    models = {name:install(b,vector,a,seq)[0] for name,(b,a) in candidates.items()}
    record = audit(state,items,exact,models,vector,decision,bounds)
    if known is not None:
        check(record==known,"frozen guard and deployed objective")
    return Result(vector,models["guard"],final,
                  dict(fit_direction=dispatched-begin,project=projected_time-dispatched,
                       reply=delivered-projected_time,solve=solved-delivered,guard=ready-solved,
                       audit=perf_counter_ns()-ready))


class Prefix:
    def __init__(self,seq,blocks,rows,old):
        self.seq,self.rows = seq,rows
        self.clock = Counter()
        self.edits = {}
        self.credits,times = prices(blocks)
        self.clock.update(credit=sum(times))
        self.owner_credit = times
        start = perf_counter_ns()
        raw = [packet(a,y) for a,y in rows]
        self.signals = [restore(v,4) for v in raw]
        ready = perf_counter_ns()
        self.requests = [request(i,seq,rows,raw,self.credits) for i in range(8)]
        self.profiles = [r.profile for r in self.requests]
        self.prices = [r.headroom for r in self.profiles]
        self.history,self.length,self.own_time = [],[],[]
        for i,(a,b) in enumerate(rows):
            tick = perf_counter_ns()
            ref,h = summary(a,b,0,1,seq,raw[i])
            self.history.append(h)
            self.length.append(len(ref))
            self.own_time.append(perf_counter_ns()-tick)
        state = np.sum(self.history,axis=0)
        check(state[0]==sum(len(b) for a,b in rows),"history")
        for root in range(8):
            # Every counterfactual star can now be priced using received declarations
            # plus the current root's measured hypothetical outgoing summary.
            indices = roster(root)[1:]
            request_info = self.requests[root]
            for k,bid in zip(indices,request_info.bids,strict=True):
                check(self.length[k]==bid.requested,"owner-specific length")
        encoded = perf_counter_ns()
        self.geometry = distances(self.signals,[len(b) for a,b in rows])
        compared = perf_counter_ns()
        sources = [prepare(a,b) for a,b in rows]
        self.clock.update(lexical=ready-start,openings=encoded-ready,geometry=compared-encoded,
                          integer_setup=perf_counter_ns()-compared)
        self.results = [candidate(seq,i,rows,self.signals,state,sources,
                                  None if old is None else old[i]["events"][seq-1]) for i in range(8)]

    def exchange(self,root,record):
        req = self.requests[root]
        amount = sum(b.requested for b in req.bids if b.later)
        permit = record["take"]
        fees = dict(grant=21*req.profile.short*int(permit),denial=147*int(not permit),
                    missing=amount*int(permit))
        received = transfer(self.seq,dict(take=permit,fees=fees),req.bids,req.packets)
        if permit:
            for slot,i in enumerate(roster(root)[1:],1):
                counts,signal = separate(received[slot-1],slot,self.seq,P,4)
                check(np.array_equal(counts,self.history[i]) and np.array_equal(signal,self.signals[i]),
                      "all complete cumulative inputs")
        return sum(fees.values())+sum(b.opening for b in req.bids)
