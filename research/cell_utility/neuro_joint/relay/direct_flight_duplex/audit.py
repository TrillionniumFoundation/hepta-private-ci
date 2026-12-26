"""Application writes, status bytes, grant controls and complete end-state checks."""
from ..direct_flight.simulator import check

COMMON = ("open","support","finish","close")
CONTROL = ("buyer","seller","buyer_result","seller_result")
from .stream import COST,PAIR,TWO

MODES = tuple(COST)
COMMON_CASES = ("full","separate","single")
RESERVE = {k:30 if k!="full" else 0 for k in MODES}


def oracle(items,mode):
    credit = minimum = RESERVE[mode]
    fee = COST[mode]
    attempts = failure = rejected = savings = 0
    continued = False
    steps = []
    for t,width,reply,gross in (() if mode=="full" else items):
        check(reply==2,"shape")
        candidate = width==6 or continued
        active = candidate and credit>=fee
        steps.append([t,width,candidate,active])
        if not active:
            rejected += int(candidate)
            continue
        credit -= fee
        attempts += 1
        minimum = min(minimum,credit)
        if mode in ("lost","write","outage"):
            failure += 1
            continued = False
        else:
            credit += gross
            savings += gross
            continued = True
    return steps,credit,minimum,attempts,failure,rejected,savings


def verify(rows,mode,events,basis,states,records):
    root = rows[0]
    check(all(r["states"]==states for r in rows),"same support")
    phases = {k:[0]*4 for k in (*COMMON,*CONTROL,"map","funds","signal","resend")}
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
    steps,credit,minimum,n,fails,denied,saved = oracle(records,mode)
    retry = n if mode=="retry" else 0
    charge = int(mode!="full")
    pig = int(mode not in ("full","separate"))
    extra = n if mode in PAIR+TWO else retry
    repeated = n if mode in TWO else retry
    discarded = n if mode in ("piece","split_drop","lost","write","outage","retry") else 0
    check(desk["confirmed"]==n-fails and n==statuses,"purchases")
    check(link["dropped"]==discarded,"drops")
    check(desk["history"]==link["history"]==steps,"observable history")
    check(desk["refused"]==link["refused"]==denied,"denials")
    check(desk["asks"]==link["asks"]==n and link["gross"]==saved,"cash receipts")
    if mode!="full":
        check(link["credit"]==credit and link["minimum"]==minimum,"balance")
        check(link["authorized"]==desk["authorized"]==(credit>=COST[mode]),
              "next permit")
    check(desk["credit"] is None,"balance visibility")
    check(phases["map"]==[2*n+2*(extra-repeated),n,0,0],"initial copies")
    check(phases["resend"]==[2*repeated,repeated,0,0],"distinct second writes")
    check(phases["signal"]==[0,0,retry,retry],"retry command")
    handshake = [int(mode=="separate")]*4
    check(phases["funds"]==handshake,"credit activation")
    control,writes = (sum(phases[k][j]+phases[k][j+2] for k in CONTROL) for j in (0,1))
    support = [phases["support"][0]-prices[0],phases["support"][2]-prices[1]-n]
    money = sum(prices)+control+3*n+2*extra+retry
    invitations = sum(v["invitations"] for v in root["links"].values())
    invoice = [granted,money,writes+n+repeated+retry,invitations,0]
    expected = basis["full"].copy()
    expected[1] += 3*n+2*extra+retry-saved
    expected[2] += n+repeated+retry
    check(invoice==expected,"matched invoice")
    check(phases["finish"]==[14,7,0,0],"terminal charge")
    total = [sum(p[j]+p[j+2] for p in phases.values()) for j in range(2)]
    fixed = [sum(phases[k][j]+phases[k][j+2] for k in ("open","finish","close")) for j in range(2)]
    fixed[0] -= 2*pig
    check(total==[sum(support)+money+fixed[0]+2*charge,
                  2016+invoice[2]+fixed[1]+2*int(mode=="separate")],"full bill")
    cash = [RESERVE[mode],credit,minimum,n,denied,fails,retry,saved]
    return dict(record=invoice,prices=prices,support=support,fixed=fixed,total=total,
                endpoint=loads[0],cash=cash,sales=sales,
                drops=discarded*(2 if mode in ("write","outage") else 1),
                repeated=repeated,copies=extra,setup=[2*charge,2*int(mode=="separate")])
