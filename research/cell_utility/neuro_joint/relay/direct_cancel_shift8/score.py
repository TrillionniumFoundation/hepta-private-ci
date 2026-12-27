"""Score a previously committed forecast stream using fresh read-only labels."""
from ..direct_cancel_graph.replay import PANELS
from ..direct_cancel_cells.model import key
from ..direct_cancel_context8.ledger import UNIT,BYTE,FACTOR,Q
from ..direct_repeated.study import check
from .rows import TAGS,SETUP,PRIMARY,BASIC,ARMS
from .replay import ORDERS,status,unpacked


READ = UNIT//10
PRIMARY_ID = TAGS.index(PRIMARY)
BASE_IDS = [TAGS.index(k) for k in BASIC]
GROUPS = ("total","period1","period2","period3","cold","warm")+tuple("cell"+str(i) for i in range(8))
SCOPES = dict(full=("full",),side0=("0",),side1=("1",),combined=("0","1"))


def compute(entries):
    losses = {k:[0]*len(TAGS) for k in GROUPS}
    totals = {k:0 for k in GROUPS}
    hits = [0]*len(TAGS)
    changed = [[0,0,0] for k in TAGS]
    for c,i,p,label,data in entries:
        groups = ("total","period"+p,"cold" if i<8 else "warm","cell"+str(c))
        for g in groups:
            totals[g] += 1
        rows = unpacked(data)
        costs = []
        for j,row in enumerate(rows):
            a,b,d = row
            check(min(a,b,d)>=0 and a+b+d==Q,"distribution")
            costs.append(a*a+b*b+d*d+Q*Q-2*Q*row[label])
            hits[j] += int(row.index(max(row))==label)
        value = costs[PRIMARY_ID]
        for j,cost in enumerate(costs):
            for g in groups:
                losses[g][j] += cost
            changed[j][0 if cost>value else 1 if cost==value else 2] += 1
    for start,end in ((1,4),(4,6),(6,14)):
        cells = GROUPS[start:end]
        check(sum(totals[k] for k in cells)==totals["total"],"scope")
        check([sum(v) for v in zip(*(losses[k] for k in cells),strict=True)]==losses["total"],"loss")
    return dict(groups=totals,loss=losses,hits=hits,paired=changed)


def price(row,bills):
    size = len(bills)
    schedule = sum(v["network"]["wire"] for v in bills)
    count = sum(v["calls"]["queries"] for v in bills)
    check(count==row["groups"]["total"],"reads")
    reads = count+size*(2000+3320)
    fees = [size*SETUP[p]+(schedule if period else 0) for p,period,cap,model in ARMS]+[0]
    costs = [x*FACTOR+reads*READ+wire*BYTE for x,wire in zip(row["loss"]["total"],fees,strict=True)]
    current = costs[PRIMARY_ID]
    paid = [v-current for v in costs]
    unit = row["loss"]["total"][PRIMARY_ID]
    matched = [(v-unit)*FACTOR for v in row["loss"]["total"]]
    return dict(bytes=fees,reads=reads,total_cost=costs,paid=paid,free_or_matched=matched,
                paid_min=min(paid[i] for i in BASE_IDS),
                matched_min=min(matched[i] for i in BASE_IDS),
                free_calendar=paid[-1]-READ*reads)


def score(fx,source,records):
    summary = {}
    success = True
    total = 0
    for order in ORDERS:
        audit = {}
        for side in PANELS:
            seen = set()
            rows = []
            for pair,c,i,p,y,data in records[order,side]:
                check(pair not in seen and key(pair[1],"period")==p,"key")
                seen.add(pair)
                outcome = status(fx.tools,pair)
                check(y==outcome,"replayed label")
                rows.append((c,i,p,outcome,data))
                total += 1
            audit[side] = rows
        for name,members in SCOPES.items():
            stats = compute([v for side in members for v in audit[side]])
            prices = price(stats,[source["prices"][order+"/"+s] for s in members])
            success = success and prices["paid_min"]>0
            summary[order+"/"+name] = dict(**stats,**prices)
    check(total==22208,"independent audit")
    return dict(primary=PRIMARY,compared=list(BASIC),success=success,scenarios=summary,observations=total)
