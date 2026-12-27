"""Classify from receiver-visible facts before adding each settled outcome."""
from ..direct_repeated.study import check
from ..direct_cancel_wealth18.replay import ORDERS,SCOPES,LABELS,points,select
from .ledger import FEATURES,Context


def summarize(streams):
    loss = {name:[[0]*4 for slot in range(8)] for name in FEATURES}
    visits = {name:[0]*8 for name in FEATURES}
    for records in streams:
        current = Context()
        for _,y,_,options,_ in records:
            indices = current.observe(options)
            scores = [points(x,y) for x in options]
            for key,j in indices.items():
                visits[key][j] += 1
                for i,v in enumerate(scores):
                    loss[key][j][i] += v
            current.settle(y,LABELS[(LABELS.index(y)+1)%3])
    return loss,visits


def audit(fx,reverse,base,sync,prior,previous):
    choice,records,_ = select(fx,reverse,base,sync,prior)
    check(choice==previous["choice"],"forecast and feedback commitment")
    output = {}
    for order in ORDERS:
        for scope,members in SCOPES.items():
            key = order+"/all/"+scope
            fixed = previous["evaluation"]["panels"][key]
            streams = [items for panel in members for items in records[order,panel]]
            loss,n = summarize(streams)
            for name in FEATURES:
                check(sum(n[name])==fixed["tasks"],"tasks")
                totals = list(map(sum,zip(*loss[name],strict=True)))
                check(totals==fixed["endpoint_points"],"pure totals")
                check(sum(n[name][:4])==sum(min(len(v),8) for v in streams),"before first exchange")
            charge = fixed["supports"]["0123"]["bytes"]
            increments = sum(prior["choice"]["bills"][order+"/all/"+k]["online"]["wire"] for k in members)
            check(charge==828*len(members)+increments,"delivery")
            check(fixed["bytes"]==[p*len(members)+c for c in (0,increments) for p in (368,644)],"fees")
            output[key] = dict(loss=loss,visits=n,points=fixed["endpoint_points"],joint=charge,
                               panels=len(members),standalone=fixed["bytes"])
    return output
