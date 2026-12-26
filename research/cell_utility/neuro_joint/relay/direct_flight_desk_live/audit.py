"""Application writes, status bytes, grant controls and complete end-state checks."""
from ..direct_flight.simulator import check

COMMON = ("open","support","finish","close")
CONTROL = ("buyer","seller","buyer_result","seller_result")
MODES = ("full","next","now","loss")


def verify(rows,mode,events,basis,states):
    root = rows[0]
    check(all(r["states"]==states for r in rows),"same support")
    phases = {k:[0]*4 for k in (*COMMON,*CONTROL,"map")}
    prices = [0,0]
    loads = []
    sales = root["sales"]
    granted = sum(1<<events.index(e) for e,m in sales)
    check(len(set(e//384*8+e%8 for e,_ in sales))==len(sales),"daily right")
    for i,r in enumerate(rows):
        check([e for e,m in sales if m>>i&1]==r["sold"],"seller receipt")
        check([[e,m] for e,m in sales if e%8==i]==r["bought"],"buyer receipt")
        if not i:
            continue
        links = (r["links"]["0"],root["links"][str(i)])
        loads.append([sum(v[j] for v in line["phases"].values()) for line in links for j in (0,1)])
        for d,ch in enumerate(links):
            check(ch["confirmations"]==[144,144,144,0,0],"finalized")
            check(sum(n for n,_ in ch["phases"].values())==links[1-d]["received"],"all bytes")
            check(ch["phases"]["audit"]==[0,0] and ch["phases"]["support"][1]==144,"support frames")
            if i!=1 or mode=="full":
                check(ch["phases"]["map"]==[0,0] and not ch["acks"] and not ch["delivered"],"no directory")
            prices[d] += ch["price"]
            for field,counts in phases.items():
                for j,v in enumerate(ch["phases"][field]):
                    counts[2*d+j] += v
        for field,n in (("buyer",len(r["bought"])),("seller",len(r["sold"]))):
            totals = [sum(ch["phases"][k][j] for k in (field,field+"_result") for ch in links)
                      for j in range(2)]
            check(totals==[18*n,5*n],"controls")
    desk,link = rows[1]["links"]["0"],root["links"]["1"]
    statuses = desk["delivered"]
    check(link["queries"]==link["acks"]==statuses==phases["map"][1],"status delivery")
    check(desk["confirmed"]==(0 if mode=="loss" else statuses),"positive or negative")
    check(phases["map"][2:]==([statuses,statuses] if mode=="now" else [0,0]),"immediate receipt")
    control,writes = (sum(phases[k][j]+phases[k][j+2] for k in CONTROL) for j in (0,1))
    support = [phases["support"][0]-prices[0],
               phases["support"][2]-prices[1]-(statuses if mode!="now" else 0)]
    money = sum(prices)+control+phases["map"][0]+statuses
    invitations = sum(v["invitations"] for v in root["links"].values())
    invoice = [granted,money,writes+sum(phases["map"][1::2]),invitations,0]
    expected = (basis["full"] if mode=="full" else
                basis["methods"]["late" if mode=="loss" else mode][0][:5])
    check(invoice==expected,"same authorized exercises and fees")
    check(phases["finish"]==[14,7,0,0],"terminal charge")
    total = [sum(p[j]+p[j+2] for p in phases.values()) for j in range(2)]
    fixed = [sum(phases[k][j]+phases[k][j+2] for k in ("open","finish","close")) for j in (0,1)]
    check(total==[sum(support)+money+fixed[0],2016+invoice[2]+fixed[1]],"every charge")
    return dict(record=invoice,loads=loads,prices=prices,support=support,fixed=fixed,total=total,
                phases=phases,sales=sales,states=states,statuses=statuses,positive=desk["confirmed"])
