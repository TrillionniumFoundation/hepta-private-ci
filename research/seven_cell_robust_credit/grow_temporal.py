"""A second program semantics. Versioned leaves add a causal median innovation."""
from collections import defaultdict
from datetime import date
from statistics import median_low

import numpy as np

from grow_learn import describe
from grow_rank import extended,grow,rank_edits,response,trials
from hour_numeric import MAX
from scale_audit import check

VERSION = "median-28-residual-v1"
# For each branch, residual rule followed by divisor for the median innovation.
METHODS = ((0,0),(1,0),(2,0),(0,8),(0,4),(2,8))


def innovation(requests):
    result = {}
    history = defaultdict(list)
    for stamp,x in requests:
        d = date.fromisoformat(stamp[:10])
        n = d.toordinal()
        key = d.weekday()>=5,stamp[11:]
        line = history[key]
        valid = [y for j,y in line if 0<n-j<=28]
        result[stamp] = 4096*abs(x-median_low(valid or [x]))
        line.append((n,x))
    check(len(requests)==len(result))
    return result


def panel(requests,errors,kernel):
    book = extended(requests,errors,kernel)
    memo = innovation(requests)
    days = sorted({s[:10] for s,x in requests})
    values = [[] for _ in days]
    groups = {t:i for i,t in enumerate(days)}
    for s,x in requests:
        values[groups[s[:10]]].append(memo[s])
    observed = values[len(days)*6//10:]
    check(list(map(len,observed))==list(map(len,book["rank"])))
    book["innovation"] = observed
    return book


def evaluate(route,branches,book):
    med = np.asarray([v+[0]*(24-len(v)) for v in book["innovation"]],dtype=np.int64)
    def rule(keys,stats,idx):
        residual,divisor = METHODS[idx]
        out = response(keys,stats,residual)
        return np.minimum(MAX,out+med//divisor) if divisor else out
    return trials(route,branches,book,rule)


def synthesize(program,training,machine):
    def edit(program,route,training):
        return rank_edits(program,route,training,evaluate)
    models,lock = grow(program,training,machine,edit)
    lock["version"] = VERSION
    return models,lock


def present(requests,cut,kernel):
    med = innovation(requests)
    return [[(s,state,r,med[s]) for s,state,r in row] for row in describe(requests,cut,kernel)]


def predict(machine,route,weights,days,constant=None):
    code,modes = route
    selected = []
    for group in days:
        scores = []
        for stamp,state,r,dev in group:
            i = code[state]
            mode = modes[i] if constant is None else constant
            residual,divisor = METHODS[mode]
            base = machine.adjust(r,weights[i],residual)
            # Exactly two HIA calls on every arm and item, including no update.
            value = machine.call("correct",base,dev if divisor else 0,0,1,(divisor or 2)-1,1)
            check(value<=MAX)
            scores.append((-value,stamp))
        selected.extend(sorted(t for _,t in sorted(scores)[:len(group)//4]))
    return selected
