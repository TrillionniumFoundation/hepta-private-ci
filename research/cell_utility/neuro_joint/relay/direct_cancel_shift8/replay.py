"""The only status query follows all offers at its receiver."""
from collections import Counter
from hashlib import sha256
from struct import Struct
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_cancel_cells.model import key,category
from ..direct_cancel_graph.edges import CELLS,merge
from ..direct_cancel_graph.replay import PANELS
from ..direct_cancel_outside.tree import Network
from ..direct_cancel_read.task import query,VALID
from ..direct_repeated.study import check
from .rows import Reader,ARMS,TAGS


ORDERS = ("fixed","reverse")
BLOCK = Struct(">"+str(len(TAGS)*3)+"I")


def packed(rows):
    return BLOCK.pack(*(z for v in rows for z in v))


def unpacked(data):
    x = BLOCK.unpack(data)
    return tuple(zip(x[::3],x[1::3],x[2::3],strict=True))


def status(tools,pair):
    answer = query(tools,pair)
    check(answer in VALID,"status")
    return category(answer)


def panel(tools,rows,priors,order):
    view = [r if order=="fixed" else r[::-1] for r in rows]
    readers = [Reader(v) for v in priors]
    h = sha256()
    evidence = sha256()
    network = Network("tree",8,"ok","partial")
    count = Counter()
    time = Counter()
    cases = []
    total = max(map(len,rows))
    for i in range(total):
        for c,r in enumerate(readers):
            if i>=len(view[c]):
                continue
            pair = view[c][i]
            period = key(pair[1],"period")
            start = now()
            predictions = r.forecast(period)
            time["forecast"] += now()-start
            data = packed(predictions)
            check(unpacked(data)==predictions,"ABI")
            h.update(encoded([c,i,pair,period]))
            h.update(data)
            start = now()
            y = status(tools,pair)
            time["status"] += now()-start
            evidence.update(bytes([y]))
            cases.append((pair,c,i,period,y,data))
            start = now()
            r.observe(period,y)
            time["own"] += now()-start
            count["queries"] += 1
            count["warm" if i>=8 else "cold"] += 1
        if (i+1)%8==0:
            start = now()
            own = [v.own for v in readers]
            network.apply((i+1)//8,own)
            time["exchange"] += now()-start
            for c in CELLS:
                check(merge(own[:c]+own[c+1:])==network.remote[c],"known remote")
                start = now()
                readers[c].synchronize(network.remote[c])
                time["other"] += now()-start
    for r in readers:
        steps,events = r.inspect()
        count["gradient_checks"] += steps
        count["observation_terms"] += events
    bill = network.finish()
    check(count["queries"]==sum(map(len,rows)) and bill["wire"]==644*(total//8),"tariff")
    result = dict(forecasts=h.hexdigest(),paid=evidence.hexdigest(),calls=count,
                  rounds=total,network=bill)
    return result,cases,time


def select(fx,priors,streams):
    receipts = {}
    trials = {}
    costs = Counter()
    for order in ORDERS:
        for side in PANELS:
            row,records,time = panel(fx.tools,streams[side],priors[side],order)
            receipts[order+"/"+side] = row
            trials[order,side] = records
            costs.update(time)
    return dict(tags=list(TAGS),prices=receipts),trials,dict(costs)
