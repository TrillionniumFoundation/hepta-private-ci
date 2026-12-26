"""Exact Pareto recursion over four integer gains and one additive edit cost."""
from fractions import Fraction as F
from ..direct_flight_regret.game import add,subtract,ZERO,UNIT
from .wire import install

LIMIT = 100000
BUCKETS = 1000000


class Unresolved(Exception):
    pass


def dominates(a,b):
    return a[1]<=b[1] and all(v>=w for v,w in zip(a[0],b[0],strict=True))


def pareto(raw,record):
    # Coalesce identical vectors by lexicographic order, independent of
    # input order. Ascending cost, descending total gain is topological.
    selected = {}
    for score,length,edits in raw:
        pair = score,length
        if pair not in selected or edits<selected[pair]:
            selected[pair] = edits
        if len(selected)>LIMIT:
            raise Unresolved("candidate cap")
    record[0] += len(selected)
    viable = {}
    for key in sorted(selected,key=lambda x:(x[1],-sum(x[0]),x[0])):
        if not any(dominates(x,key) for x in viable):
            viable[key] = selected[key]
    record[1] = max(record[1],len(viable))
    return [(g,k,path) for (g,k),path in viable.items()]


def frontier(nodes,clock,record):
    total = [(ZERO,0,())]
    for node in nodes:
        actions = []
        for yes,sub in enumerate((node.skip,node.probe)):
            flip = yes!=(node.path[-1]&1)
            cost = len(node.path)*(1+clock) if flip else 0
            base = (node.path,) if flip else ()
            benefit = node.immediate if yes else ZERO
            for score,length,edits in frontier(sub,clock,record):
                actions.append((add(score,benefit),cost+length,base+edits))
        choices = pareto(actions,record)
        if len(choices)*len(total)>BUCKETS:
            raise Unresolved("cross product cap")
        total = pareto(((add(v,w),a+b,x+y) for v,a,x in total for w,b,y in choices),record)
    return total


def candidates(options,optimum,dual,clock):
    rows = []
    for gain,width,path in options:
        actual = install(path,clock,1) if path else 0
        assert actual==(7+width if width else 0)
        regret = F(max(subtract(optimum,gain)),UNIT)
        increment = F(min(subtract(gain,dual)),UNIT)
        rows.append((gain,actual,path,regret,increment))
    return rows


def choose(rows,price,writes,objective):
    def key(item):
        gains,cost,table,regret,increment = item
        expense = price*(cost+writes*(cost>0))
        penalty = (regret if objective=="regret" else -increment)+expense
        return penalty,cost,-sum(gains),table
    return min(rows,key=key)
