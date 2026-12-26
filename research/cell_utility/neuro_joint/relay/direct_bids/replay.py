"""Paired schedules. Identical reconstructed prefixes share one audited projected solve."""
from collections import Counter
from time import perf_counter_ns

import numpy as np

from ..direct_history.system import score
from ..direct_history.wire import encode,stats
from ..direct_lexical.diagnostic import signal
from ..direct_lexical.wire import attach,encode as lexical,restore,separate,width
from ..direct_line.dyadic import prepare
from ..direct_personal.edit import dual
from ..direct_rows.measure import measure
from ..direct_schur.exact import P
from ..direct_schur.exchange import allocate,exchange
from ..direct_shrink.metric import IDX
from ..direct_shrink.schedule import roster
from ..direct_stream.protocol import SCHEDULE,start
from ..model import check
from .bids import FIXED,MODES,account,confirm,eligible,open_bid,read


def prices(blocks):
    credits,times = [],[]
    for owner,(x,y,_) in enumerate(blocks):
        begin = perf_counter_ns()
        _,info,_ = measure(owner or 1,x,y)
        credits.append(min(info["lengths"].values()))
        times.append(perf_counter_ns()-begin)
    return credits,times


def packet(a,y):
    return lexical(signal(a,y,IDX)[0],4)


def settlement(mode,root,seq,rows,seen,credits,before):
    assignment = roster(root)
    split = mode=="separate"
    start_time = perf_counter_ns()
    summaries,offers = [],[]
    for node,i in enumerate(assignment[1:],1):
        a,y = rows[i]
        c = stats(a[seen[i]:,IDX],y[seen[i]:])
        h = encode(c,int(c[0]),node,seq)[0]
        summaries.append(h)
        length = len(h)+width(4)
        blob = b""
        if not split and eligible(mode,credits[i],length):
            blob = attach(h,packet(a,y),node,seq,4)
        msg = open_bid(mode,node,seq,credits[i],length,blob)
        offer = read(mode,node,seq,msg)
        check(offer.credit==credits[i] and offer.summary==blob,"summary and quote")
        offers.append(offer)
    opening = perf_counter_ns()
    result = account(mode,before,offers)
    confirm(result,seq)
    decided = perf_counter_ns()
    total = None
    if result["take"]:
        a,y = rows[root]
        total = stats(a[seen[root]:,IDX],y[seen[root]:])
        for node,i in enumerate(assignment[1:],1):
            offer = offers[node-1]
            if split:
                blob = attach(summaries[node-1],packet(*rows[i]),node,seq,4)
                check(len(blob)==offer.later,"quoted length")
            else:
                blob = offer.summary
            h,g = separate(blob,node,seq,P,4)
            total += h
            check(np.array_equal(g,restore(blob[-width(4):],4)),"lexical recovery")
    return result,total,dict(opening=opening-start_time,admission=decided-opening,
                             incoming=perf_counter_ns()-decided)


class Trajectory:
    def __init__(self):
        self.state = np.zeros(P*(P+3)//2,"<i8")
        self.shared = start().astype(float)
        self.local = [self.shared]*8
        self.seen = [0]*8
        self.retired = False
        self.balance = 0
        self.ledger,self.outputs = [],[]
        self.clock = Counter()

    def predict(self,design):
        begin = perf_counter_ns()
        p = np.concatenate([np.clip(a@self.shared,0.,1.) for a in design])
        q = np.concatenate([np.clip(a@b,0.,1.) for a,b in zip(design,self.local,strict=True)])
        self.clock["predict"] += perf_counter_ns()-begin
        return p,q

    def update(self,record,counts,rows,base,output):
        self.outputs.append(output)
        if record["take"]:
            self.state += counts
            check(np.array_equal(self.state,base.state),"reconstructed model inputs")
            self.shared = base.shared
            self.seen = [len(y) for a,y in rows]
            # Each successful path shares the exact root signal, solve, guard and installation.
            for k,v in base.stage.items():
                if self is not base or k!="root_signal":
                    self.clock[k] += v
        t = perf_counter_ns()
        self.local = [dual(a,y,self.shared) for a,y in rows]
        self.clock["edit"] += perf_counter_ns()-t
        record.update(pending=sum(len(b)-n for (a,b),n in zip(rows,self.seen,strict=True)),
                      suffix=self.retired)
        self.balance = record["balance"]
        self.retired |= record["draw"]>0
        self.ledger.append(record)

    def summarize(self):
        return dict(ledger=self.ledger,all=score(self.outputs),later=score(self.outputs[1:]))


def baseline(base,seq,rows,sources,order,root,old,output):
    check(order.ledger[5] and (old is None or order.ledger==old["ledger"][seq-1]),"old schedule")
    state = base.state.copy()
    models,fees,event,t,install = exchange(rows,sources,order,seq,root,state,"diagonal")
    check(all(fees[k]==v for k,v in FIXED.items()),"later charges")
    if old is not None:
        check(event==old["events"][seq-1],"old guard")
    base.shared = models["guard"]
    base.stage = {k:t[k] for k in ("fit","direction","projected","reply_encoding","reply_frames",
                                  "solve","guard","audit")}
    base.stage.update(installation=install["guard"][0],receipt=install["guard"][1])
    begin = perf_counter_ns()
    packet(*rows[root])
    base.stage["root_signal"] = perf_counter_ns()-begin
    fees["schedule"] = SCHEDULE
    c,_,paid,left = order.ledger[:4]
    check(sum(fees.values())==paid,"old bill")
    record = dict(before=base.balance,credit=c,charged=paid,balance=left,take=True,draw=0,
                  partial=0,exposure=0,peak=0,fees=fees)
    base.clock.update(incoming=t["residual"]+t["encode"]+t["decode"],opening=order.pricing)
    counts = state-base.state
    base.update(record,counts,rows,base,output)
    check(np.array_equal(base.state,state),"base")


def panel(waves,old=None):
    names = ("client",*MODES)
    cases = {name:[Trajectory() for _ in range(8)] for name in names}
    history = [[] for _ in range(8)]
    setup = Counter()
    for seq,blocks in enumerate(waves,1):
        t = perf_counter_ns()
        design = [np.c_[np.ones(len(x)),x] for x,_,_ in blocks]
        setup.update(design=perf_counter_ns()-t)
        predictions = {name:[case.predict(design) for case in cases[name]] for name in names}
        t = perf_counter_ns()
        y,ids = (np.concatenate(v) for v in zip(*(b[1:] for b in blocks),strict=True))
        for i,(_,v,_) in enumerate(blocks):
            history[i].append((design[i],v.astype(float)))
        rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in history]
        setup.update(append=perf_counter_ns()-t)
        fresh,times = prices(blocks)
        setup.update(credit=sum(times))
        reference = cases["client"]
        balance = [b.balance for b in reference]
        orders = allocate([(a,b,None) for a,b in rows],[sum(fresh)-v for v in fresh],seq,
                          [b.seen for b in reference],balance,balance,"natural")
        t = perf_counter_ns()
        sources = [prepare(a,b) for a,b in rows]
        setup.update(integer_setup=perf_counter_ns()-t)
        for root,order in enumerate(orders):
            base = reference[root]
            base.clock.update(credit=sum(times))
            baseline(base,seq,rows,sources,order,root,None if old is None else old[root],
                     (ids,y,*predictions["client"][root]))
            for mode in MODES:
                case = cases[mode][root]
                if not case.retired:
                    result,counts,clock = settlement(mode,root,seq,rows,case.seen,fresh,case.balance)
                    case.clock.update(clock)
                    case.clock.update(credit=sum(times)-times[root])
                else:
                    counts = None
                    result = dict(before=case.balance,credit=0,charged=0,balance=case.balance,
                                  take=False,draw=0,partial=0,exposure=0,peak=0,fees={})
                case.update(result,counts,rows,base,(ids,y,*predictions[mode][root]))
    output = {name:[c.summarize() for c in group] for name,group in cases.items()}
    if old is not None:
        for i,case in enumerate(output["client"]):
            check(all(case[k]==old[i]["methods"]["guard"][k] for k in ("all","later")),"prior scores")
            bill = sum((Counter(r["fees"]) for r in case["ledger"]),Counter())
            check(bill==old[i]["cost"],"prior cost")
    timing = {name:[dict(c.clock) for c in group] for name,group in cases.items()}
    return output,dict(paths=timing,setup=dict(setup))
