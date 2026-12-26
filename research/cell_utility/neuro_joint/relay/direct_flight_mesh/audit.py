"""Validate both directions and reproduce the logical tape without a free side channel."""
from ..direct_flight.simulator import check
from ..direct_flight_links.run import RETAIN,GRAPH

COMMON = ("open","support","finish","close")
CONTROL = ("buyer","seller","buyer_result","seller_result")


def verify(rows):
    root = rows[0]
    states = {r["states"] for r in rows}
    prices = {r["prices"] for r in rows}
    check(len(states)==len(prices)==1,"matching histories")
    phases = {k:[0]*4 for k in (*COMMON,*CONTROL)}
    fees = [[0]*4 for _ in range(2)]
    masks = root["sales"]
    rewards = [0]*8
    check(len(set(e//384*8+e%8 for e,_ in masks))==len(masks),"daily license")
    for i,r in enumerate(rows):
        check([e for e,m in masks if m>>i&1]==r["sold"],"seller receipts")
        check([[e,m] for e,m in masks if e%8==i]==r["bought"],"buyer receipts")
        rewards[i] = sum(8000//m.bit_count() for e,m in masks if m>>i&1)
        if not i:
            continue
        links = (r["links"]["0"],root["links"][str(i)])
        for d,ch in enumerate(links):
            check(ch["confirmations"]==[144,144,144,0,0],"confirmed terminal")
            check(sum(a for a,_ in ch["phases"].values())==links[1-d]["received"],"every byte")
            check(ch["price"]==sum(ch["prices"][:2]) and ch["phases"]["audit"]==[0,0],"prices")
            check(ch["phases"]["support"][1]==144,"one packet per publication")
            for j,v in enumerate(ch["prices"]):
                fees[d][j] += v
            for k,p in phases.items():
                for j,v in enumerate(ch["phases"][k]):
                    p[2*d+j] += v
        for field,n in (("buyer",len(r["bought"])),("seller",len(r["sold"]))):
            totals = [sum(ch["phases"][k][j] for k in (field,field+"_result") for ch in links)
                      for j in range(2)]
            check(totals==[18*n,5*n],"confirmed endpoint")
    short_up,complete_up,sent,answers = fees[0]
    short_down,complete_down,relayed,extras = fees[1]
    check(not extras and relayed==root["graph"][1],"exact forwarding")
    check(sum(rewards)==8000*len(masks),"payouts")
    check(phases["finish"]==[14,7,0,0],"terminal costs")
    controls,messages = (sum(phases[k][j]+phases[k][j+2] for k in CONTROL) for j in (0,1))
    base = phases["support"][0]-short_up-complete_up,phases["support"][2]-short_down-complete_down
    wire = sum(fees[0][:2]+fees[1][:2])+controls
    net = 1000*len(masks)-wire
    counts = [len(masks),sum(m.bit_count()==2 for e,m in masks),sent,answers,
              complete_up,complete_down,controls,messages,short_up,short_down,wire,net,
              net-8*messages,net-32*messages,root["terminal"],root["updates"]]+root["graph"]
    check(len(counts)==len(RETAIN+GRAPH),"all fields")
    total = [sum(p[j]+p[j+2] for p in phases.values()) for j in range(2)]
    check(total[0]==sum(base)+wire+14+sum(sum(phases[k][::2]) for k in ("open","close")),"ledger")
    return dict(phases=phases,counts=counts,support=list(base),total=total,
                states=root["states"],prices=root["prices"],owners=root["owners"],
                sales=masks,rewards=rewards)
