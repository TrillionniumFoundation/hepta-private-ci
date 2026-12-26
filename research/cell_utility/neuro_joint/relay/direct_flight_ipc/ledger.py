"""Cross-check both ends, message counts and simulated monetary scope."""
from ..direct_flight.simulator import check
from ..direct_flight_grant.grant import NONE
from .market import PROFILES,DENIED
from .channel import PHASES

SURCHARGES = (0,8,32)


def summarize(reports,profile):
    arm,_,opening = PROFILES[profile]
    result = {k:[0,0,0,0] for k in PHASES}
    root = reports[0]
    price = [0,0]
    for i,part in enumerate(reports[1:],1):
        child,main = part["links"]["0"],root["links"][str(i)]
        check(root["states"] == part["states"] and root["prices"] == part["prices"], "state recovery")
        for a,b in ((child,main),(main,child)):
            check(a["received"] == sum(k[0] for k in b["phases"].values()), "stream pair")
            check(a["confirmations"] == [144,144,144,0,0], "terminal")
        for d,ch in enumerate((child,main)):
            price[d] += ch["price"]
            for k,counts in ch["phases"].items():
                result[k][2*d] += counts[0]
                result[k][2*d+1] += counts[1]
        expect = []
        for e,winner,sale,_ in root["receipts"]:
            if e % 8 == i:
                expect.append([e,winner])
            if winner == i:
                expect.append([e,sale])
        check(part["receipts"] == expect, "matching winner and buyer receipts")

    cost = {k:v[0]+v[2] for k,v in result.items()}
    writes = {k:v[1]+v[3] for k,v in result.items()}
    for k,b,n in (("open",354,6),("close",86,2),("finish",2,1)):
        check((cost[k],writes[k]) == (7*b,7*n), "fixed traffic")
    check(writes["audit"] == 21*int(arm != "none") and writes["support"] == 2016, "data messages")
    events = root["receipts"]
    delays = [sum(3-e//8%4 == j for e,*_ in events) for j in range(4)]
    buyers = sum(e % 8 != 0 for e,*_ in events)
    tools = sum(w != DENIED for _,w,_,_ in events)
    sales = sum(s for _,_,s,_ in events)
    extra = sum(b for *_,b in events)
    check((cost["buyer"],writes["buyer"]) == (13*buyers,3*buyers), "buyer fee")
    check(sum(cost[k] for k in PHASES[-3:]) == extra, "outcome and offer fees")
    for k,b,n in (("seller",13,3),("seller_result",5,2),("buyer_result",5,2)):
        check(n*cost[k] == b*writes[k], "framing")

    hold = 512 if arm == "free" else (0 if arm == "none" else 511)
    background = sum(price)+cost["buyer"]+cost["audit"]
    check(background <= hold,"applicable hold")
    net = 2000*sales-1000*tools-extra-background
    check(root["free"]+hold-background == opening+net >= 0, "cash reconciliation")
    wire, messages = sum(cost.values()),sum(writes.values())
    delta = messages-2079
    check(wire-background-extra == 3094+cost["support"]-sum(price), "baseline")
    return dict(phases=result,prices=price,wire=wire,writes=messages,background=background,
                tools=tools,sales=sales,others=extra,delays=delays,net=net,
                adjusted=[net-h*delta for h in SURCHARGES],owners=[w for _,w,_,_ in events])
