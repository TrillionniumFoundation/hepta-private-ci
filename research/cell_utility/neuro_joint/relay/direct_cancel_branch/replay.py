"""Verify the previous predictions exactly before changing only the routed masks."""
from collections import Counter
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_value.replay import partition
from ..direct_cancel_cuts.replay import totals
from .trees import catalogue,evaluate


def score(fx,reverse,numbers,traces,learned):
    _,held = account_split(fx.accounts)
    labels,audit = {},Counter()
    for k,u in sample(fx,held,reverse):
        _,case,error,values,y = inspect(fx,u,k)
        check(not error,"audit")
        kind = partition(case.keys)
        if kind!="mixed":
            check(not numbers[kind]&{x for x,day in values},"excluded numbers")
        labels[k] = y
        audit["details"] += 1
        audit["status"] += len(values)
        audit[kind] += 1
    result = {}
    codes = catalogue()
    for (order,rate),items in traces.items():
        values = {name:totals({k:v for k,v in items.items() if k[0]==name},labels)
                  for name in learned}
        for group,names in (("all",("full",)),("unseen",("0","1")),("side0",("0",)),("side1",("1",))):
            pairs = [values[n][0] for n in names]
            panels = [learned[n]["indices"] for n in names]
            costs = {m:sum(sum(learned[n]["costs"][m].values()) for n in names) for m in panels[0]}
            stats = evaluate(codes,panels,pairs)
            result[order+"/"+rate+"/"+group] = dict(**stats,costs=costs,tasks=sum(values[n][1] for n in names))
    return dict(audit=audit,panels=result)