"""Recover the committed forecasts and summarize exact cross-loss products."""
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_cells.model import LABELS
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_read.task import account_split
from ..direct_cancel_value.replay import q,partition
from ..direct_cancel_ring_guard.replay import ORDERS,fit,select,PANELS
from .bounds import ARMS,UNIT,bill


GROUPS = {"all":("full",),"unseen":("0","1"),"side0":("0",),"side1":("1",)}


def errors(forecasts,y):
    return [[p-int(k==y) for p,k in zip(row,LABELS,strict=True)] for row in forecasts]


def products(streams,labels):
    total = [[F(0) for _ in ARMS] for _ in ARMS]
    count = 0
    for stream in streams:
        for k,base,sent in stream:
            # The direction field is the protected endpoint. Its proposal swaps priors.
            forecasts = [base["ring/local"],base["dense/local"],sent["dense",8][0],sent["ring",8][0]]
            check(forecasts[0]==sent["dense",0][0] and forecasts[1]==sent["ring",0][0],"mapping")
            e = errors(forecasts,labels[k])
            count += 1
            for i in ARMS:
                for j in range(i+1):
                    total[i][j] += sum(x*y for x,y in zip(e[i],e[j],strict=True))
    return count,[[total[max(i,j)][min(i,j)] for j in ARMS] for i in ARMS]


def verify_old(g,report,data):
    prior = report["controls"]
    check(q(g[0][0])==prior["ring/local"] and q(g[1][1])==prior["dense/local"],"pure")
    for i,direction in enumerate(("ring","dense")):
        for sync in (0,8):
            rule = report["rules"][direction+"/"+str(sync)]
            a = rule["metrics"]
            j = 1-i+(2 if sync else 0)
            check(q(g[j][j])==a["proposal"][0],"proposal")
            check(q((g[i][i]+2*g[i][j]+g[j][j])/4)==a["half"][0],"midpoint")
            check(rule["wire"]==bill(data,(i,j)),"joint")
            for c,name in enumerate(("ring","dense")):
                check(rule["wire"]-bill(data,(c,))==rule["surcharge"][name],"solo")


def replay(fx,reverse,baseline,sync,previous):
    training,tables,known = fit(fx,reverse,baseline)
    check(training==previous["training"],"pilot")
    choice,obs,_ = select(fx,reverse,tables,sync)
    check(choice==previous["choice"],"fixed predictions")
    _,held = account_split(fx.accounts)
    labels = {}
    for k,u in sample(fx,held,reverse):
        _,case,error,values,y = inspect(fx,u,k)
        check(not error,"audit")
        side = partition(case.keys)
        if side!="mixed":
            check(not known[side]&{num for num,day in values},"excluded numbers")
        labels[k] = y
    rows = {}
    for order in ORDERS:
        single = {name:products(obs[order,name],labels) for name in PANELS}
        for group,names in GROUPS.items():
            key = order+"/all/"+group
            n = sum(single[name][0] for name in names)
            gram = [[sum(single[name][1][i][j] for name in names) for j in ARMS] for i in ARMS]
            charge = sum(choice["bills"][order+"/all/"+name]["online"]["wire"] for name in names)
            check(charge==644*sum(choice["bills"][order+"/all/"+name]["calls"]["turns"]//8 for name in names),"sync")
            row = dict(increment=charge,tasks=n,panels=len(names),
                       floor=[[int((x*UNIT)//1) for x in v] for v in gram])
            verify_old(gram,previous["evaluation"]["panels"][key],row)
            rows[key] = row
    return rows
