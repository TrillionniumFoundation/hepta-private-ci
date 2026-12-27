"""Logical eight-party all-reduce with explicit requests and receipts."""
from collections import Counter
from fractions import Fraction as F
from ..direct_cancel_graph.edges import CELLS,PERIODS,merge,transfer,predict
from ..direct_cancel_cells.model import loss
from ..direct_repeated.study import check
from ..direct_cancel_value.replay import q


WEIGHTS = tuple(map(F,("0","1/8","1/4","1/2","1","2")))
STYLES = ("raw","norm")
GRID = tuple(f"{style}/{w}" for style in STYLES for w in WEIGHTS)
RULES = GRID+STYLES+("local8",)


def reduce_tables(rows,root,phase):
    check(len(rows)==8 and root in CELLS and phase in (1,2),"setup")
    ids = [(i+root)%8 for i in CELLS]
    work = list(rows)
    totals = Counter()
    activity = [0]*8
    seen = [{i} for i in CELLS]

    def give(a,b,event):
        stamp = (phase*8+root)*16+event
        t,size = transfer(work[a],stamp)
        check(size==46,"length")
        totals["wire"] += size
        totals["deliveries"] += 1
        for k in (a,b):
            activity[k] += size
        return t

    for j in range(7,0,-1):
        sender,receiver = ids[j],ids[(j-1)//2]
        check(not seen[receiver]&seen[sender],"overlap")
        seen[receiver].update(seen[sender])
        work[receiver] = merge([work[receiver],give(sender,receiver,j)])
    check(seen[root]==set(CELLS),"root coverage")
    for j in range(1,8):
        sender,receiver = ids[(j-1)//2],ids[j]
        work[receiver] = give(sender,receiver,j+8)
    expected = merge(rows)
    check(all(x==expected for x in work),"all receivers")
    check(sum(activity)==2*totals["wire"],"activity")
    return work,dict(totals,by_peer=activity)


def weighted(own,total,w,style):
    check(style in STYLES and w in WEIGHTS,"rule")
    output = {}
    for period in PERIODS:
        a,b = own[period],total[period]
        check(len(a)==len(b)==3 and all(0<=x<=y for x,y in zip(a,b)),"counts")
        raw = tuple(x+w*(y-x) for x,y in zip(a,b))
        if style=="raw":
            output[period] = raw
        elif sum(a)==0:
            output[period] = (F(0),)*3
        else:
            output[period] = tuple(x*sum(a)/sum(raw) for x in raw)
            check(sum(output[period])==sum(a),"same mass")
    return output


def grid(own,total):
    rows = {f"{style}/{w}":weighted(own,total,w,style) for style in STYLES for w in WEIGHTS}
    rows["local8"] = {k:tuple(8*x for x in own[k]) for k in PERIODS}
    check(rows["raw/0"]==own==rows["norm/0"] and rows["raw/1"]==total,"controls")
    return rows


def tune(own,total,held):
    options = grid(own,total)
    result = {}
    for style in STYLES:
        costs = [sum((loss(predict(case,options[f"{style}/{w}"]),y) for case,y in held),F(0))
                 for w in WEIGHTS]
        index = costs.index(min(costs))
        result[style] = dict(weight=str(WEIGHTS[index]),costs=[q(v/len(held)) for v in costs] if held else [])
    return result
