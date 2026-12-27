"""Match the pre-label visibility clock to the previously settled paid replay."""
from collections import Counter
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_shift8.pilot import CELLS,PANELS,key
from ..direct_cancel_shift8.replay import ORDERS,packed,unpacked,select


PERIODS = ("1","2","3")


def clock(groups,order):
    sequence = [s if order=="fixed" else s[::-1] for s in groups]
    n = max(map(len,groups))
    raw = {p:[0]*8 for p in PERIODS}
    synced = {p:[0]*8 for p in PERIODS}
    used = {p:[[0]*8 for c in CELLS] for p in PERIODS}
    summary = Counter()
    taps = []
    h = sha256()
    for i in range(n):
        for c,records in enumerate(sequence):
            if i>=len(records):
                continue
            p = key(records[i][1],"period")
            visible = list(synced[p])
            used[p][c] = list(visible)
            used[p][c][c] = 0
            visible[c] = raw[p][c]
            taps.append((p,c,tuple(visible)))
            h.update(encoded([p,c,i,visible]))
            raw[p][c] += 1
        if (i+1)%8==0:
            synced = {p:list(v) for p,v in raw.items()}
            summary["barriers"] += 1
    for p in PERIODS:
        for i in CELLS:
            rows = [used[p][j][i] for j in CELLS if i!=j]
            check(max(rows)<=synced[p][i]<=raw[p][i],"visibility")
            summary["purchases"] += raw[p][i]
            summary["released"] += synced[p][i]
            summary["after_last_barrier"] += raw[p][i]-synced[p][i]
            summary["used_at_least_once"] += max(rows)
            summary["never_used"] += synced[p][i]-max(rows)
            summary["available_pairs"] += 7*synced[p][i]
            summary["used_pairs"] += sum(rows)
    return taps,dict(stats=summary,clock=h.hexdigest())


def audit(fx,streams,priors,previous):
    selection,records,_ = select(fx,priors,streams)
    check(previous["choice"]==selection,"previous decisions")
    summary = {}
    for order in ORDERS:
        for side in PANELS:
            name = order+"/"+side
            taps,receipt = clock(streams[side],order)
            earlier = selection["prices"][name]
            check(receipt["stats"]["barriers"]*644==earlier["network"]["wire"],"network")
            check(len(taps)==earlier["calls"]["queries"],"purchases")
            classes = {p:[[0,0,0] for i in CELLS] for p in PERIODS}
            for (p,c,spread),record in zip(taps,records[order,side],strict=True):
                pair,k,turn,period,y,data = record
                check(c==k and p==period and packed(unpacked(data))==data,"same order")
                check(sum(classes[p][c])==spread[c],"local exposure")
                classes[p][c][y] += 1
            check(sum(sum(v) for rates in classes.values() for v in rates)==len(taps),"histogram")
            if order!="fixed":
                check(summary["fixed/"+side]["classes"]==classes,"same archive")
            summary[name] = dict(classes=classes,**receipt)
    return summary
