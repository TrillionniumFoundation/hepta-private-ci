"""Serial socket-pair microbenchmark and complete-trajectory affordability."""
from time import perf_counter_ns,process_time_ns

import numpy as np

from ..direct_bids.bids import BASE,FIXED,MAXIMUM,RESPONSE
from ..direct_bids.replay import packet,prices
from ..direct_history.system import solution
from ..direct_history.wire import stats
from ..direct_hybrid.protocol import LOW,SURCHARGE
from ..direct_lexical.wire import restore
from ..direct_rotate.replay import FIELDS
from ..direct_rotate.schedule import EXTRA
from ..direct_stream.protocol import SCHEDULE
from ..model import check
from ..transport.client import pair
from ..transport.frames import HEADER,read
from .codec import METHODS,receive,send


KINDS = ("fresh","prefix")
CLOCKS = ("wall","cpu")
STAGES = ("encode","transport","decode","verify")
REPEATS = 3


def tick():
    return perf_counter_ns(),process_time_ns()


def delta(a,b):
    return [b[0]-a[0],b[1]-a[1]]


def trial(tx,rx,method,node,seq,state,credit,signal,expected):
    start = tick()
    blob = send(method,node,seq,state,credit,signal)
    encoded = tick()
    tx.sendall(blob)
    header = read(rx,HEADER.size)
    op,_,n,size = HEADER.unpack(header)[3:]
    check(size<=MAXIMUM-HEADER.size,"body size")
    message = header+read(rx,size)
    arrived = tick()
    c,z,g = receive(message,node,seq)
    decoded = tick()
    check(n==state[0] and credit==c and blob==message and state.tobytes()==z.tobytes()
          and expected.tobytes()==g.tobytes(),"received fields")
    verified = tick()
    elapsed = delta(start,encoded)+delta(encoded,arrived)+delta(arrived,decoded)+delta(decoded,verified)
    return [len(message),op],z,g,elapsed


def exercise(tx,rx,seq,states,credits,signals,offset):
    frames,timing,values = [],[],[]
    expected = [restore(v,4) for v in signals]
    for i,(state,c,v) in enumerate(zip(states,credits,signals,strict=True)):
        node = i%7+1   # node is a local link slot for benchmarking, never an owner id
        row,times,restored = {},{k:[] for k in METHODS},{}
        for t in range(REPEATS+1):
            shift = (offset+i+t)%len(METHODS)
            for mode in METHODS[shift:]+METHODS[:shift]:
                item,z,g,clock = trial(tx,rx,mode,node,seq,state,c,v,expected[i])
                check(row.setdefault(mode,item)==item,"stable packet")
                if t:
                    times[mode].append(clock)
                restored[mode] = z,g
        check(row["best"]==min((row[k] for k in METHODS[:-1]),key=lambda x:x[0]),"minimum")
        frames.append([row[k] for k in METHODS])
        timing.append([times[k] for k in METHODS])
        values.append(restored)
    return frames,timing,values


def schedule(items):
    """First breach of a full path. Each input is a list of (credit,full fee) by root."""
    result = []
    for root in range(9):
        left,minimum = 0,None
        for seq,row in enumerate(items,1):
            if root<8:
                c,f = row[root]
            else:
                c,f = min(v[0] for v in row),max(v[1] for v in row)
            left += c-f
            minimum = left if minimum is None else min(left,minimum)
            if left<0:
                break
        result.append([seq if left<0 else 0,minimum])
    return result


def costs(lengths,credits,notice):
    check(len(lengths)==len(credits)==8 and LOW==RESPONSE,"peers")
    result = []
    for root in range(8):
        links = [(u,c) for i,(u,c) in enumerate(zip(lengths,credits,strict=True)) if i!=root]
        short = sum(u>c for u,c in links)
        opening = sum(BASE if u>c else u for u,c in links)
        check(all((BASE if u>c else u)+RESPONSE<=c+LOW for u,c in links),"prepaid")
        fee = sum(u for u,c in links)+sum(FIXED.values())+SURCHARGE*short+EXTRA*notice
        check(fee==opening+RESPONSE*short+sum(u for u,c in links if u>c)
              +sum(FIXED.values())+EXTRA*notice,"billing")
        result.append([sum(c for u,c in links),fee,short])
    return result


def fees(seq,frames,credits,reference,previous):
    all_prices = {}
    for kind in KINDS:
        prices_by_mode = {}
        for j,mode in enumerate(METHODS):
            lengths = [v[j][0] for v in frames[kind]]
            prices_by_mode[mode] = costs(lengths,credits,kind=="prefix")
        all_prices[kind] = prices_by_mode
    checks = []
    for root in range(8):
        c,amount,short = all_prices["fresh"]["legacy"][root]
        cc,full,_ = all_prices["prefix"]["legacy"][root]
        check(c==cc,"equal credit")
        client = amount-short*SURCHARGE+SCHEDULE
        if reference is not None:
            a = reference[root]["methods"]["mixed"]["ledger"][seq-1]
            b = dict(zip(FIELDS,previous[root]["ledger"][seq-1],strict=True))
            check(a["take"] and amount==a["charged"] and short==a["short"]
                  and full==b["need"]+EXTRA and b["take"] and c==a["credit"]==b["credit"],"reference")
        checks.append([c,client,amount,full-EXTRA])
    return all_prices,checks


def panel(waves,reference=None,previous=None):
    streams,elapsed,history = [],[],[[] for _ in range(8)]
    maps = {k:{m:[] for m in METHODS} for k in KINDS}
    pending = {m:np.zeros((8,170),"<i8") for m in METHODS}
    tx,rx = pair()
    with tx,rx:
        for seq,blocks in enumerate(waves,1):
            start = tick()
            credits,_ = prices(blocks)
            quoted = tick()
            for i,(x,y,_) in enumerate(blocks):
                history[i].append((np.c_[np.ones(len(y)),x],y.astype(float)))
            rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in history]
            formed = tick()
            signals = [packet(*row) for row in rows]
            signaled = tick()
            fresh = [stats(h[-1][0][:,:17],h[-1][1]) for h in history]
            computed = tick()
            cumulative = [stats(x[:,:17],y) for x,y in rows]
            prepared = tick()
            clocks = dict(credit=delta(start,quoted),design=delta(quoted,formed),
                          lexical=delta(formed,signaled),fresh=delta(signaled,computed),
                          prefix=delta(computed,prepared))
            frames,samples,received = {},{},{}
            for t,(kind,states) in enumerate(zip(KINDS,[fresh,cumulative],strict=True)):
                frames[kind],samples[kind],received[kind] = exercise(tx,rx,seq,states,credits,signals,16*seq+8*t)
            end = tick()
            target = np.sum(cumulative,axis=0)
            model = solution(target,17)
            for mode in METHODS:
                pending[mode] += np.array([values[mode][0] for values in received["fresh"]])
                counts = np.array([values[mode][0] for values in received["prefix"]])
                state = counts.sum(axis=0)
                check(np.array_equal(pending[mode],counts) and np.array_equal(state,target)
                      and solution(state,17).tobytes()==model.tobytes(),"pooled system")
                for i,actual in enumerate(signals):
                    check(restore(actual,4).tobytes()==received["prefix"][i][mode][1].tobytes(),
                          "prefix lexical signal")
            bills,prior = fees(seq,frames,credits,reference,previous)
            for kind in KINDS:
                for m in METHODS:
                    maps[kind][m].append([row[:2] for row in bills[kind][m]])
            clocks.update(measurement=delta(prepared,end),audit=delta(end,tick()),samples=samples)
            streams.append(dict(frames=frames,reference=prior,bills=bills))
            elapsed.append(clocks)
    status = {k:{m:schedule(items) for m,items in data.items()} for k,data in maps.items()}
    return dict(waves=streams,status=status),elapsed
