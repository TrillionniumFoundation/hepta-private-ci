"""In-memory price placement on a frozen fully admitted projection path."""
from collections import Counter
from hashlib import sha256
from time import perf_counter_ns

import numpy as np

from ..direct_bids.bids import FIXED,PRIMARY as FULL
from ..direct_bids.replay import packet,prices
from ..direct_history.wire import encode,stats
from ..direct_lexical.wire import attach,restore,separate
from ..direct_schur.exact import P
from ..direct_shrink.metric import IDX
from ..direct_shrink.schedule import roster
from ..model import check
from .protocol import METHODS,authorize,frontier,inspect,offer,transfer


def summary(a,y,previous,node,seq,signal):
    h = stats(a[previous:,IDX],y[previous:])
    raw = encode(h,int(h[0]),node,seq)[0]
    return attach(raw,signal,node,seq,4),h


class Replay:
    def __init__(self,reserve,force):
        self.reserve,self.force = reserve,force
        self.balance = 0
        self.closed = False
        self.seen = [0]*7
        self.state = [np.zeros(P*(P+3)//2,"<i8") for _ in range(7)]
        self.log = sha256()
        self.clock = Counter()
        self.entries = []

    def wave(self,rows,credits,signals,seq,reference,fresh):
        now = [len(b) for a,b in rows]
        if self.closed:
            r = dict(before=self.balance,credit=0,charged=0,balance=self.balance,draw=0,
                     take=False,short=0,forced=0,exposure=0,peak=0,fees={})
        else:
            begin = perf_counter_ns()
            proposed = [summary(a,b,self.seen[i],i+1,seq,signals[i])
                        for i,(a,b) in enumerate(rows)]
            raw = [v[0] for v in proposed]
            prep = perf_counter_ns()
            bids = []
            for i,(c,blob) in enumerate(zip(credits,raw,strict=True),1):
                msg = offer(i,seq,c,len(blob),self.reserve,self.force,blob)
                value = inspect(i,seq,msg,self.reserve)
                check(value.credit==c and value.requested==len(blob),"opening")
                bids.append(value)
            ready = perf_counter_ns()
            r = authorize(self.balance,self.reserve,bids)
            accepted = transfer(seq,r,bids,raw)
            granted = perf_counter_ns()
            if r["take"]:
                for i,blob in enumerate(accepted):
                    h,v = separate(blob,i+1,seq,P,4)
                    check(np.array_equal(h,proposed[i][1]) and
                          np.array_equal(v,restore(signals[i],4)),"decoded summary")
                    self.state[i] += h
                    check(np.array_equal(self.state[i],reference[i]),"complete prefix")
                    self.log.update(blob)
                if all(x["take"] for x in self.entries):
                    check(accepted==fresh,"same fully active peer inputs")
                self.seen = now
            self.clock.update(history=prep-begin,opening=ready-prep,grant=granted-ready,
                              restore=perf_counter_ns()-granted)
        r.update(suffix=self.closed,pending=sum(n-p for n,p in zip(now,self.seen,strict=True)))
        self.entries.append(r)
        self.balance = r["balance"]
        self.closed |= r["draw"]>0

    def finish(self,baseline,digest):
        record = dict(ledger=self.entries,digest=self.log.hexdigest())
        if all(r["take"] for r in self.entries):
            check(record["digest"]==digest,"full path digest")
            if baseline is not None:
                record.update({k:baseline[k] for k in ("all","later")})
        return record


def panel(waves,baseline):
    histories = [[] for _ in range(8)]
    prepared,clock = [],Counter()
    for seq,items in enumerate(waves,1):
        credits,elapsed = prices(items)
        clock.update(credit=sum(elapsed))
        before = perf_counter_ns()
        for i,(x,y,_) in enumerate(items):
            histories[i].append((np.c_[np.ones(len(y)),x],y.astype(float)))
        rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in histories]
        current = perf_counter_ns()
        lexical,lex_time = [],[]
        for row in rows:
            tick = perf_counter_ns()
            lexical.append(packet(*row))
            lex_time.append(perf_counter_ns()-tick)
        clock.update(rows=current-before,lexical=sum(lex_time))
        prepared.append((seq,rows,credits,elapsed,lexical,lex_time))
    output,timing = [],[]
    for root in range(8):
        order = roster(root)[1:]
        states = [np.zeros(P*(P+3)//2,"<i8") for _ in order]
        last = [0]*7
        paths = {k:Replay(*v) for k,v in METHODS.items()}
        budget,checks = 0,[]
        source = None if baseline is None else baseline[FULL][root]
        digest = sha256()
        local = Counter()
        for seq,records,costs,times,lex,lex_time in prepared:
            rows,credits,signals = ([v[i] for i in order] for v in (records,costs,lex))
            local.update(credit=sum(times[i] for i in order),lexical=sum(lex_time[i] for i in order))
            tick = perf_counter_ns()
            fresh = []
            for i,(a,b) in enumerate(rows):
                blob,h = summary(a,b,last[i],i+1,seq,signals[i])
                fresh.append(blob)
                states[i] += h
                digest.update(blob)
                last[i] = len(b)
            price = sum(map(len,fresh))
            budget += sum(credits)-price-sum(FIXED.values())
            checks.append((budget,[len(blob)+21-c for blob,c in zip(fresh,credits,strict=True)]))
            if source is not None:
                r = source["ledger"][seq-1]
                check(r["take"] and r["balance"]==budget and r["credit"]==sum(credits)
                      and r["fees"]["opening"]==price,"old charges")
            local.update(reference=perf_counter_ns()-tick)
            for obj in paths.values():
                obj.wave(rows,credits,signals,seq,states,fresh)
        limits = frontier(checks)
        result = {k:obj.finish(source,digest.hexdigest()) for k,obj in paths.items()}
        for k,(reserve,forced) in METHODS.items():
            if not forced:
                possible = limits["feasible"]
                check(all(r["take"] for r in result[k]["ledger"])==
                      (possible is not None and possible<=reserve),"prefix criterion")
        output.append(dict(frontier=limits,reference=digest.hexdigest(),methods=result))
        timing.append(dict(shared=dict(local),**{k:dict(obj.clock) for k,obj in paths.items()}))
    return output,dict(roots=timing,once=dict(clock))
