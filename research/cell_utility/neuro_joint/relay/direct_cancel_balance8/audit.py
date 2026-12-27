"""Use the same local observations, ordered forecasts and immutable paid receipts."""
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_shift8.rows import TAGS,PRIMARY,Q
from ..direct_cancel_shift8.replay import select,ORDERS,unpacked
from ..direct_cancel_shift8.score import FACTOR
from ..direct_cancel_shift8.pilot import PANELS
from .ledger import BASES,SCHEDULES,path,separate,LIMIT,BYTE,CELLS


SYNCH = TAGS.index(PRIMARY)
LOCAL = TAGS.index("ring/0/8/direct")
CALENDAR = TAGS.index("calendar")


def losses(p,label):
    return FACTOR*sum((v-Q*int(i==label))**2 for i,v in enumerate(p))


def tape(records,count):
    rows = [[None]*8 for i in range(count)]
    for pair,c,i,period,y,data in records:
        options = unpacked(data)
        check(rows[i][c] is None,"overlap")
        rows[i][c] = tuple(losses(options[k],y) for k in (SYNCH,LOCAL,CALENDAR))
    return rows


def expected(old):
    return dict(service=LIMIT*old["groups"]["total"]-old["total_cost"][SYNCH],
                local=old["paid"][LOCAL],calendar=old["free_calendar"])


def compare(rows,summary,ledger):
    target = expected(summary)
    for name in BASES:
        previous = ledger[name]["never"]
        check(previous["total"]==target[name] and previous["extra"]==0,"baseline")
        for mode in SCHEDULES:
            result = ledger[name][mode]
            check(result["total"]==target[name]-result["extra"]*BYTE,"net")
            if mode!="never":
                check(max(result["final"])-min(result["final"])<=1,"fairness")
    for c in CELLS:
        own = [r[c] for r in rows if r[c] is not None]
        check(len(own)==summary["groups"]["cell"+str(c)],"loads")
        for j,k in enumerate((SYNCH,LOCAL,CALENDAR)):
            check(sum(v[j] for v in own)==summary["loss"]["cell"+str(c)][k]*FACTOR,"loss")


def capture(fx,priors,streams,previous):
    choice,records,_ = select(fx,priors,streams)
    check(choice==previous["choice"],"forecast and settlement")
    return {(order,panel):tape(records[order,panel],choice["prices"][order+"/"+panel]["rounds"])
            for order in ORDERS for panel in PANELS}


def analyze(tapes,scored):
    results = {}
    for order in ORDERS:
        parts = {}
        for side in PANELS:
            rows = tapes[order,side]
            group = "full" if side=="full" else "side"+side
            prior = scored["scenarios"][order+"/"+group]
            entries = {base:{mode:path(rows,base,mode) for mode in SCHEDULES} for base in BASES}
            compare(rows,prior,entries)
            parts[side] = entries
            results[order+"/"+group] = dict(tape=sha256(encoded(rows)).hexdigest(),
                                            rounds=len(rows),alternatives=entries)
        combined = {base:{mode:separate([parts[p][base][mode] for p in ("0","1")])
                          for mode in SCHEDULES} for base in BASES}
        for name,target in expected(scored["scenarios"][order+"/combined"]).items():
            check(combined[name]["never"]["total"]==target,"disjoint bills")
        results[order+"/combined"] = dict(alternatives=combined)
    return results
