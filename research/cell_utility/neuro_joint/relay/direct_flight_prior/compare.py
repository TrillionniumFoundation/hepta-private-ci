"""Compare input gating, public authorization and paid outcomes separately."""
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check,digest
from ..direct_flight_meter.pool import run as meter
from ..direct_flight_meter.study import assess,events
from ..direct_flight_511.register import prices,buyers,LOCAL
from .learning import fit,project,RULES,TRAINED


def candidates(requests,table):
    notices = [[] for _ in range(8)]
    for j,i,k,actual,local in requests:
        if local < actual:
            notices[i].append((j,k|LOCAL,actual))
        elif table.get(j//4,{}).get(k,1<<32)<actual:
            notices[i].append((j,k,actual))
    return notices


def market(frames,requests,outcomes,reverse,baseline):
    upstream = candidates(requests,prices(frames))
    before = events(upstream)
    sent,traffic = meter(frames,16,"cycle",reverse)
    direct = candidates(requests,prices(sent))
    by_table = buyers(upstream,prices(sent),False,False)[0]
    check(direct==by_table,"buyer can decide from actual receipts")
    registered = buyers(direct,prices(sent),True,False)[0]
    seen,sales = events(direct),events(registered)
    check(sales<=seen<=before<=set(outcomes),"all previously purchased")
    result = assess(frames,upstream,outcomes,baseline,16,"cycle",reverse)
    check(all(result[k]==v for k,v in traffic.items()),"paired meter")
    owners = dict(zip(sorted(sales),result["owners"],strict=True))
    check(result["background"]<=511 and result["trace"][0]==len(sales),"fixed hold")
    # Quoted all-accepting path. No refused offer in this particular historical replay.
    w = result["wire"]
    check(w[0]%13==0 and w[1]%13==0 and w[2]%5==0 and w[3]%5==0,"grant sizes")
    writes = 3*(w[0]//13+w[1]//13)+2*(w[2]//5+w[3]//5)
    check(writes==5*sum(i%8!=0 for i in sales)+5*sum(bool(v) for v in owners.values()),
          "seller and buyer receipts")
    return dict(pre=len(before),transmitted=len(seen),sales=len(sales),wire=result["wire"],
                up=result["up"],down=result["down"],fee=result["fee"],counts=result["counts"],
                step=result["stopped"],background=result["background"],net=result["net"],
                writes=writes,net8=result["net"]-8*writes,net32=result["net"]-32*writes,
                lost=len(set(baseline)-sales),recovered=len(sales-set(baseline)),
                changed=result["trace"][4],messages=digest(sent),chosen=digest(owners),
                eligibility=digest(upstream)),owners


def compare(days,requests,outcomes,reverse,clock,previous,ipc):
    profiles,learning = {},{}
    # Establish the complete reference baseline before comparing other routing arms.
    empty = [[{} for _ in range(8)] for _ in days]
    reference = previous["profiles"]["cycle_16"]
    keys = RULES[1:]
    baseline = {}
    for rule in ("gate",*(reversed(keys) if reverse else keys)):
        predictions = empty
        if rule in TRAINED:
            predictions,learning[rule] = fit(rule,days,clock.setdefault("fitting",{}))
        start = tick()
        frames,additions = project(rule,days,predictions)
        clock.setdefault("projection",{}).setdefault(rule,[]).append(elapsed(start))
        start = tick()
        entry,owners = market(frames,requests,outcomes,reverse,baseline)
        clock.setdefault("market",{}).setdefault(rule,[]).append(elapsed(start))
        entry.update(extra=additions,candidates=digest(frames))
        if rule=="gate":
            baseline = owners
            entry["recovered"] = 0
            check(list(owners.values())==reference["owners"] and entry["sales"]==reference["trace"][0],
                  "same gate assignments")
            check(all(entry[k]==reference[k] for k in ("up","down","fee","wire","counts","background","net")),
                  "same old activation")
            check([entry[k] for k in ("net","net8","net32")]==ipc["cycle_16"]["adjusted"],"same charges")
        profiles[rule] = entry
    check(learning["mean"]==learning["normalized"],"weighted forecast and exact update")
    check(profiles["mean"]==profiles["normalized"],"same decisions and prices")
    check(profiles["complete"]["pre"]==len(outcomes),"all feasible before quota")
    check(all(e["pre"]>=profiles["gate"]["pre"] for e in profiles.values()),"monotone before quota")
    return dict(learning=learning,profiles=profiles)
