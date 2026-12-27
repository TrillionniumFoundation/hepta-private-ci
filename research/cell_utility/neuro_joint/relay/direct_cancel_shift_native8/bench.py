"""Reconstruct each charged update and verify every local output in a shared C loop."""
from collections import Counter,defaultdict
from hashlib import sha256
import struct
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_wealth_native18.bench import Panel
from ..direct_cancel_shift8.pilot import PANELS,CELLS,sender
from ..direct_cancel_shift8.rows import Posterior,PRIMARY,TAGS,add,Z,difference,quantize
from ..direct_cancel_shift8.replay import ORDERS,Network,unpacked


PRIMARY_ID = TAGS.index(PRIMARY)
ARMS = ("hia_direct","hia_gradient","c_direct","c_gradient","copy")
ROUNDS = 2*len(ARMS)
PASSES = 1
PERIODS = ("1","2","3")


def visit(r,d):
    """Return the pre-update quantization and post-update exact state."""
    data = struct.pack("<8I",*r.a,r.b,r.n,*d)
    before = quantize(r.a)
    r.receive(d)
    expected = before+tuple(r.a)+(r.b,)
    return data,expected


def capture(priors,records,selection):
    batches = dict(forecast=[],local=[],incoming=[])
    h = sha256()
    stats = Counter()
    for order in ORDERS:
        for side in PANELS:
            previous = selection["prices"][order+"/"+side]
            route = Network("tree",8,"ok","partial")
            states = [{p:Posterior(priors[side][c]["ring"][p],8) for p in PERIODS}
                      for c in CELLS]
            own = [{p:Z for p in PERIODS} for c in CELLS]
            remote = [{p:Z for p in PERIODS} for c in CELLS]
            events = records[order,side]
            cursor = 0
            for i in range(previous["rounds"]):
                while cursor<len(events) and events[cursor][2]==i:
                    pair,c,step,p,y,raw = events[cursor]
                    cursor += 1
                    check(c==sender(pair[0]) and step==i,"clock")
                    r = states[c][p]
                    first = visit(r,Z)
                    check(first[1][:3]==unpacked(raw)[PRIMARY_ID],"paid forecast")
                    batches["forecast"].append(first)
                    d = tuple(int(j==y) for j in range(3))
                    batches["local"].append(visit(r,d))
                    own[c][p] = add(own[c][p],d)
                if (i+1)%8==0:
                    route.apply((i+1)//8,own)
                    for c in CELLS:
                        for p in PERIODS:
                            d = difference(route.remote[c][p],remote[c][p])
                            if sum(d):
                                batches["incoming"].append(visit(states[c][p],d))
                                stats["received"] += sum(d)
                            else:
                                stats["empty"] += 1
                            remote[c][p] = route.remote[c][p]
            check(cursor==len(events) and route.finish()==previous["network"],"network")
            for c in CELLS:
                for p in PERIODS:
                    r = states[c][p]
                    counts = add(own[c][p],remote[c][p])
                    want = [r.alpha*v+r.n*d for v,d in zip(r.pseudo,counts,strict=True)]
                    check(list(r.a)==want and r.b==sum(want),"end state")
                    h.update(encoded([order,side,c,p,want]))
                    stats["steps"] += r.steps
    check(len(batches["forecast"])==len(batches["local"])==22208,"coverage")
    check(len(batches["local"])+len(batches["incoming"])==stats["steps"],"update count")
    return batches,dict(final=h.hexdigest(),stats=stats)


def trial(lib,fns,prepared,timing):
    receipt,measurement = {},{}
    for name,data in prepared.items():
        start = now()
        rows = Panel(data)
        elapsed = now()-start
        for arm in ARMS:
            rows.measure(lib,fns,arm,1)
        receipt[name] = dict(rows=len(data),commitment=rows.commitment)
        if timing:
            samples = defaultdict(list)
            for i in range(ROUNDS):
                j = i%len(ARMS)
                order = ARMS[j:]+ARMS[:j]
                if i>=len(ARMS):
                    order = order[::-1]
                for arm in order:
                    samples[arm].append(rows.measure(lib,fns,arm,PASSES))
            measurement[name] = dict(prepare=elapsed,times=samples)
    return receipt,measurement
