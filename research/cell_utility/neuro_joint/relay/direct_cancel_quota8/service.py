"""Calendar-only start, no pilot label and no status disclosure before a forecast."""
from collections import Counter
from hashlib import sha256
from struct import pack
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import acquire,reason
from ..direct_cancel_shift8.pilot import key,position,sender,CELLS,PANELS,panel as number_side
from ..direct_cancel_shift8.replay import ORDERS,status,Network,merge
from ..direct_cancel_shift8.rows import Z,quantize,add


QUOTAS = (1,2,4,8,16,32)
PRIMARY = 8
PERIODS = ("1","2","3")
CALENDARS = dict(default=((8,0,0),(4,4,0),(0,8,0)),
                 hard=((8,0,0),(0,8,0),(0,8,0)),
                 uniform=((1,1,1),)*3,
                 informed=((7,0,1),(3,1,0),(0,8,0)))
STATIC = {tag:{k:quantize(row) for k,row in zip(PERIODS,cells,strict=True)}
          for tag,cells in CALENDARS.items()}
INITIAL = dict(zip(PERIODS,CALENDARS["default"],strict=True))


def census(fx,reverse,earlier):
    booked = set()
    for k,u in sorted(fx.roster.items(),reverse=reverse):
        case,issue = acquire(fx.tools,u,k,reason(k))
        check(not issue,"reservation")
        booked.update(case.keys)
    catalogue = {(flight,d) for flight,row in fx.tools.db.flights.items() for d in row.dates}
    check(len(booked)==earlier["booked"] and booked<=catalogue,"reservation keys")
    selected = catalogue-booked
    check(len(selected)==earlier["new"] and len(fx.roster)==earlier["details"],"census")
    streams = {k:[[] for c in CELLS] for k in PANELS}
    for pair in sorted(selected,key=position):
        flight,day = pair
        c = sender(flight)
        for name in ("full",str(number_side(flight))):
            streams[name][c].append(pair)
    for name,rows in streams.items():
        check(sha256(encoded(rows)).hexdigest()==earlier["panels"][name]["route"],"key order")
    return streams


def trial(tools,view,quota,sync):
    check(quota in QUOTAS and type(sync) is bool,"contract")
    own = [dict.fromkeys(PERIODS,Z) for c in CELLS]
    link = Network("tree",8,"ok","partial")
    current = Counter()
    attempts = 0
    predictions,settled = sha256(),sha256()
    cases = []
    length = max(map(len,view))
    for i in range(length):
        for c in CELLS:
            if i>=len(view[c]):
                continue
            pair = view[c][i]
            p = key(pair[1],"period")
            local = own[c][p]
            before = add(INITIAL[p],add(local,link.remote[c][p]))
            offered = quantize(before)
            paid = p!="3" and sum(local)<quota
            predictions.update(encoded([c,i,pair]))
            predictions.update(pack(">III?",*offered,paid))
            y = None
            if paid:
                attempts += 1
                y = status(tools,pair)
                settled.update(encoded([c,i,pair,y]))
                own[c][p] = add(local,tuple(int(j==y) for j in range(3)))
                current[p] += 1
            cases.append((pair,c,p,offered,y))
        if sync and (i+1)%8==0:
            link.apply((i+1)//8,own)
            for c in CELLS:
                check(link.remote[c]==merge(own[:c]+own[c+1:]),"remote totals")
    bill = link.finish()
    check(bill.get("wire",0)==(644*(length//8) if sync else 0),"transport")
    check(attempts==sum(current.values())<=16*quota,"purchases")
    check(attempts==sum(sum(row["1"])+sum(row["2"]) for row in own),"training")
    check(all(row["3"]==Z for row in own),"masked period")
    return dict(calls=attempts,tally=dict(current),bytes=bill.get("wire",0),network=bill,
                predictions=predictions.hexdigest(),purchases=settled.hexdigest()),cases


def select(fx,streams):
    receipts = {}
    traces = {}
    for order in ORDERS:
        for panel in PANELS:
            view = [r if order=="fixed" else r[::-1] for r in streams[panel]]
            for quota in QUOTAS:
                a,left = trial(fx.tools,view,quota,False)
                b,right = trial(fx.tools,view,quota,True)
                check(a["tally"]==b["tally"] and a["purchases"]==b["purchases"],"matching")
                records = []
                for v,w in zip(left,right,strict=True):
                    check(v[:3]==w[:3] and v[4]==w[4],"synchronized label")
                    records.append((*v[:3],v[3],w[3],v[4]))
                traces[order,panel,quota] = records
                receipts[f"{order}/{panel}/{quota}"] = dict(local=a,sync=b)
    return receipts,traces
