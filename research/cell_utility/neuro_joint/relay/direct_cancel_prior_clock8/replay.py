"""One public appointment trace per panel. Alternatives share no future label."""
from hashlib import sha256
from struct import Struct
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_quota8.service import (PERIODS,ORDERS,PANELS,CELLS,PRIMARY,
    key,quantize,status,Z,add,STATIC,Network,merge)
from .schedule import PRIORS,POLICIES,portfolio
from .frames import calendar,bitmap


TAGS = tuple(prior+"/"+clock for prior in PRIORS for clock in POLICIES)
FRAME = Struct(">"+str(3*len(TAGS))+"I")


def support(p,y):
    check(y in {"1":(0,2),"2":(0,1),"3":(1,)}[p],"outside declared support")


def unpack(data):
    rows = FRAME.unpack(data)
    return tuple(zip(rows[::3],rows[1::3],rows[2::3],strict=True))


def panel(tools,rows,bought):
    length = max(map(len,rows))
    periods = [[int(key(d,"period")) for _,d in r] for r in rows]
    delivered,input_bytes = calendar(periods)
    check(delivered==periods,"public slots")
    portfolio_rows = portfolio(delivered)
    check(tuple(portfolio_rows)==TAGS,"tags")
    schedules = {}
    for tag,plan in portfolio_rows.items():
        route = tuple(plan["boundaries"])
        if route not in schedules:
            schedules[route] = Network("tree",8,"ok","partial")
        if tag.split("/")[1] not in ("local","full"):
            plan["output"] = bitmap(length//8,list(route))
            plan["input"] = input_bytes
        else:
            plan["output"] = plan["input"] = 0
    serving = [(PRIORS[t.split("/")[0]],schedules[tuple(portfolio_rows[t]["boundaries"])])
               for t in TAGS]
    own = [dict.fromkeys(PERIODS,Z) for c in CELLS]
    forecasts,settled = sha256(),sha256()
    cases = []
    calls = 0
    for i in range(length):
        for c in CELLS:
            if i>=len(rows[c]):
                continue
            pair = rows[c][i]
            p = key(pair[1],"period")
            local = own[c][p]
            if p=="3":
                offers = (STATIC["default"][p],)*len(serving)
            else:
                offers = tuple(quantize(add(prior[int(p)-1],add(local,link.remote[c][p])))
                               for prior,link in serving)
            data = FRAME.pack(*(v for q in offers for v in q))
            check(unpack(data)==offers,"ABI")
            paid = p!="3" and sum(local)<PRIMARY
            forecasts.update(encoded([c,i,pair,paid]))
            forecasts.update(data)
            y = None
            if paid:
                y = status(tools,pair)
                support(p,y)
                settled.update(encoded([c,i,pair,y]))
                own[c][p] = add(local,tuple(int(j==y) for j in range(3)))
                calls += 1
            cases.append((pair,p,data,y))
        if (i+1)%8==0:
            epoch = (i+1)//8
            for route,link in schedules.items():
                if epoch in route:
                    link.apply(epoch,own)
                    for c in CELLS:
                        check(link.remote[c]==merge(own[:c]+own[c+1:]),"status counts")
    check(calls==bought["calls"] and settled.hexdigest()==bought["purchases"],"acquisition")
    for tag,plan in portfolio_rows.items():
        route = tuple(plan["boundaries"])
        network = schedules[route].finish()
        check(network.get("wire",0)==644*len(route),"frames")
        plan["wire"] = network.get("wire",0)
    return dict(contracts=portfolio_rows,forecasts=forecasts.hexdigest(),
                purchases=settled.hexdigest(),calls=calls,epochs=length//8),cases


def select(fx,streams,previous):
    contracts,tapes = {},{}
    for order in ORDERS:
        for side in PANELS:
            route = [r if order=="fixed" else r[::-1] for r in streams[side]]
            name = order+"/"+side
            bought = previous[name+"/"+str(PRIMARY)]["sync"]
            contracts[name],tapes[name] = panel(fx.tools,route,bought)
    return dict(panels=contracts,tags=list(TAGS)),tapes
