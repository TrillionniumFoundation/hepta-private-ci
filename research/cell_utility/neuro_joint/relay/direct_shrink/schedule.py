"""Plan exactly the same feasible schedule for all rotations or use each root's own budget."""
from dataclasses import dataclass
from time import perf_counter_ns

from ..direct_history.wire import encode,stats
from ..direct_lexical.wire import reserve
from ..direct_rows.measure import measure
from ..direct_stream.protocol import SCHEDULE
from ..model import check
from .metric import IDX


REGIMES = ("natural","common")
FIELDS = ("credit","requested","spent","balance","virtual","accepted","pending","barrier","own_credit")


@dataclass
class Order:
    frames: list
    counts: list
    ledger: list
    pricing: int


def credits(blocks):
    # Header length is fixed, regardless of endpoint id. Price each fresh owner only once.
    values = []
    for i,(x,y,_) in enumerate(blocks):
        _,info,_ = measure(i or 1,x,y)
        values.append(min(info["lengths"].values()))
    return [sum(values)-v for v in values]


def roster(root):
    return [root]+[i for i in range(8) if i!=root]


def request(rows,root,seen,seq):
    start = perf_counter_ns()
    counts,packets = [],[]
    for node,i in enumerate(roster(root)):
        x,y,_ = rows[i]
        c = stats(x[seen[i]:,IDX],y[seen[i]:])
        counts.append(c)
        if node:
            packets.append(encode(c,int(c[0]),node,seq)[0])
    return counts,packets,perf_counter_ns()-start


def plans(rows,own,seq,seen,actual,virtual,regime):
    check(regime in REGIMES and len(own)==8,"regime")
    requests = [request(rows,i,seen[i],seq) for i in range(8)]
    sizes = [sum(map(len,p)) for _,p,_ in requests]
    common = regime=="common"
    outputs = []
    for root,(counts,frames,price) in enumerate(requests):
        credit = min(own) if common else own[root]
        base = max(sizes) if common else sizes[root]
        _,barrier,_,_,left,take = reserve(actual[root],virtual[root],credit,len(IDX),base,4,4)
        quote = reserve(actual[root],virtual[root],credit,len(IDX),sizes[root],4,4)[1]
        cost = quote if take else SCHEDULE
        balance = actual[root]+credit-cost
        check(quote<=barrier and 0<=left<=balance,"actual charge")
        pending = 0 if take else sum(int(c[0]) for c in counts)
        ledger = [credit,quote,cost,balance,left,take,pending,barrier,own[root]]
        outputs.append(Order(frames,counts,ledger,price))
    if common:
        check(len({v.ledger[5] for v in outputs})==1 and
              len({v.ledger[4] for v in outputs})==1,"paired schedule")
    return outputs
