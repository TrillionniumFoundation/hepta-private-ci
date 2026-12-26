"""Compare paired live streams to the old per-boundary accounting simulation."""
from ..direct_flight.simulator import check,digest
from ..direct_flight_511.register import buyers,prices
from ..direct_flight_meter.pool import run as reconstruct
from ..direct_flight_ipc.ledger import summarize
from ..direct_flight_join.verify import intervals,compare
from .workers import launch
from .kernel import audit

ARMS = [(k,w,phase) for w in (16,32) for k,phase in (("cycle",0),("offset",4))]


def times(rows,clock,joined):
    observed = intervals(rows,joined)
    return [clock["complete"][0],clock["total_cpu"],clock["forked"][0],clock["root"]["exchange"][0],
            clock["root"]["disclosure"][0],sum(clock["reports"]),
            *[sum(t[k] for t in observed) for k in (3,5,6)]]


def profile(work,frames,notices,reference,baseline,reverse,calls,clocks):
    control,base = launch(work,"support",reverse,False,32,0)
    check(summarize(control,"support") == baseline["support"], "control")
    clocks.setdefault("support",[]).append([base["complete"][0],base["total_cpu"]])
    data = {}
    for rule,width,phase in reversed(ARMS) if reverse else ARMS:
        key = f"{rule}_{width}"
        ref = reference["profiles"][key]
        sent,_ = reconstruct(frames,width,rule,reverse)
        decoded,_ = buyers(notices,prices(sent),True,False)
        target = digest([sent,decoded])
        group = {}
        for joined in ((True,False) if reverse else (False,True)):
            rows,measured = launch(work,"joint",reverse,joined,width,phase)
            check(rows[0]["audit"] == target,"full registered audit")
            check(rows[0]["states"] == control[0]["states"],"support unchanged")
            check(len({r["record"] for r in rows}) == 1,"eight public ledgers")
            check(len(rows[0]["journal"]) == 132,"session boundaries")
            audit(calls,2+width//8,phase,rows[0]["journal"],reverse,clocks.setdefault("native",{}))
            clocks.setdefault(key+("_joined" if joined else "_separate"),[]).append(times(rows,measured,joined))
            group[joined] = rows
        check(group[False][0]["journal"] == group[True][0]["journal"],"same chronological counters")
        merged = compare(group[False],group[True],"joint")
        original = summarize(group[False],"joint")
        expected = [ref["up"],ref["down"]]
        check(original["prices"] == expected and original["owners"] == ref["owners"],"prices and grants")
        check(original["net"] == ref["net"] and original["background"] == ref["background"],"same charges")
        check(merged["wire"] == baseline["support"]["wire"]+original["background"]+original["others"],
              "same base")
        check(group[False][0]["journal"][-1][-1] == ref["counts"][10],"balance")
        data[key] = dict(merged,prior_net=original["adjusted"],background=original["background"],
                         controls=original["others"],delays=original["delays"],prices=original["prices"],
                         balance=ref["counts"][10],journal=group[False][0]["record"])
    return data
