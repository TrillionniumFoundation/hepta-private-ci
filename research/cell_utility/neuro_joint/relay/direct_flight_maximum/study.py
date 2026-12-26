from ..direct_flight.simulator import check
from ..direct_flight_511.register import register,prices,buyers,HOLD
from ..direct_flight_short.transfer import history,directories,reports
from ..direct_flight_grant.grant import visible,run as negotiate
from ..direct_flight_admit.admission import describe,account
from .pool import run
from ..direct_flight_meter.codec import WIDTHS
from .envelope import MODES

TRACE = ("sales","lost_unlimited","lost_both","restored_both","changed_owner","after_stop")
CASES = tuple((width,rule,mode) for width in WIDTHS for rule in ("cycle","offset") for mode in MODES)


def events(rows):
    return {8*j+i for i,cell in enumerate(rows) for j,k,_ in cell if not k & 32768}


def assess(frames,notices,outcomes,baseline,width,rule,reverse,mode):
    sent,row = run(frames,width,rule,reverse,mode)
    selected,counts = buyers(notices,prices(sent),True,False)
    idx = directories(history(sent))
    hidden = {i:[] for i in range(1,8)}
    _,_,amounts,seen,lost = reports("context",selected,hidden,idx,{})
    check(seen == selected and lost == hidden,"scope")
    days = visible(sent,seen)
    subset = events(seen)
    check(subset <= set(outcomes),"all checks previously paid")
    successful = {k:outcomes[k] for k in subset}
    route = negotiate(days,successful,"first")
    rights = [r for items,_ in days for r in items]
    chosen = {r.number:w for r,w in zip(rights,route["owners"],strict=True)}
    check(set(chosen) == subset and sum(route["wins"]) == len(subset),"same requests")
    fee = sum(amounts)
    wire = row["up"]+row["down"]
    background = wire+fee+route["wire"][0]
    check(fee <= 84 and background <= HOLD,"protected fees")
    items = [describe(e) for e in rights]
    fit = account(items,(3,)*len(items),20001,"instant","visible",wire,fee)
    net = 1000*len(subset)-wire-sum(route["wire"])-fee
    check(fit[8] == len(subset) and fit[16] == net, "admitted")
    all_lost = set(outcomes)-subset
    post = sum(row["stopped"] is not None and e//32 >= row["stopped"] for e in all_lost)
    moved = sum(chosen[x] != baseline[x] for x in subset.intersection(baseline))
    initial = set(baseline)
    transfer = [len(subset),len(all_lost),len(initial-subset),len(subset-initial),moved,post]
    return dict(row,trace=transfer,fee=fee,wire=route["wire"],background=background,net=net,
                owners=route["owners"],registered_local=sum(x[-2] for x in counts))


def compare(frames,notices,outcomes,reverse,reference,prior):
    check(len(outcomes) == reference["free"]["tool"]//1000, "old unrestricted")
    _,old,_,_ = register(frames,notices,"both")
    baseline = dict(zip(sorted(events(old)),reference["both"]["route"]["owners"],strict=True))
    anchor = {a:[reference[a]["tool"]//1000,reference[a]["details"]["context"]["net"]]
              for a in ("free","both")}
    results = {}
    for width,rule,mode in (reversed(CASES) if reverse else CASES):
        key = f"{rule}_{width}"
        new = assess(frames,notices,outcomes,baseline,width,rule,reverse,mode)
        if mode == "previous":
            check(dict(new,counts=new["counts"][:14]) == prior["profiles"][key],"reference replay")
        results[key+"_"+mode] = new
    check(anchor == prior["prior"], "same anchor")
    return dict(prior=anchor,profiles=results)
