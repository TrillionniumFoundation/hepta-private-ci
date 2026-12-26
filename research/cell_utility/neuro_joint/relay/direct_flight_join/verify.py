from copy import deepcopy
from ..direct_flight.simulator import check
from ..direct_flight_ipc.market import PROFILES
from ..direct_flight_ipc.ledger import summarize,SURCHARGES

STEPS = ("reply_read","request_read","report_start","terminal_read","report_read","ack_read","close_read")


def intervals(rows,merged):
    links = []
    for i,peer in enumerate(rows[1:],1):
        marks = rows[0]["markers"][str(i)] | peer["markers"]["0"]
        order = STEPS if merged else ("reply_read","terminal_read","request_read","report_start",
                                       "report_read","ack_read","close_read")
        times = [marks["reply_start"]]+[marks[k] for k in order]
        check(sorted(times) == times, "causal observation times")
        links.append([marks[k]-times[0] for k in STEPS])
    return links


def compare(rows,joined,profile):
    check(profile != "support", "no disclosure")
    separate = summarize(rows,profile)
    counter = deepcopy(joined)
    for i in range(1,8):
        for owner,other,logical in ((i,0,1),(0,i,2)):
            lane = counter[owner]["links"][str(other)]
            expected = rows[owner]["links"][str(other)]
            check(lane["phases"]["audit"][1] == 0, "no separate audit writes")
            lane["phases"]["audit"][1] = logical
            check(lane == expected, "matched actual bytes and confirmations")
    for x,y in zip(rows,counter,strict=True):
        for field in ("receipts","states","prices","audit","free"):
            check(x[field] == y[field], "same installed result")
    check(summarize(counter,profile) == separate,"logical equivalent")
    sends = sum(k[1] for node in joined for lane in node["links"].values() for k in lane["phases"].values())
    check(sends == separate["writes"]-21, "physical writes")
    return dict(wire=separate["wire"],sales=separate["sales"],net=separate["net"],writes=sends,
                adjusted=[separate["net"]-h*(sends-2079) for h in SURCHARGES])


def paired(work, reverse, reference, clocks, launch):
    result = {}
    separate = reference["support"]
    report,times = launch(work,"support",reverse,False)
    check(summarize(report,"support") == separate,"same support")
    clocks.setdefault("support",[]).append(times)
    result["support"] = {k:separate[k] for k in ("wire","sales","net","writes","adjusted")}
    for profile in (reversed(PROFILES) if reverse else PROFILES):
        if profile == "support":
            continue
        group = {}
        for merged in ((True,False) if reverse else (False,True)):
            report,times = launch(work,profile,reverse,merged)
            times["delays"] = intervals(report,merged)
            clocks.setdefault(profile+("_joined" if merged else "_prior"),[]).append(times)
            group[merged] = report
        check(summarize(group[False],profile) == reference[profile],"prior profile")
        result[profile] = compare(group[False],group[True],profile)
    return result
