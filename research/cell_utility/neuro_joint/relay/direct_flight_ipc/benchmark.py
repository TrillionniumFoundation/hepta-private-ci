"""Own observations only. Compare to the prior, single-process unrolled tape."""
from ..direct_flight.simulator import check,digest
from ..direct_flight_stream.state import merge
from ..direct_flight_511.register import register, CAPS
from .market import Work, PROFILES, DENIED
from .workers import launch
from .ledger import summarize


def prepare(src, recorder, frames, prices, outcomes):
    work = []
    for i in range(8):
        seed = src.initial & sum(7 << 3*j for j in range(i,128,8))
        proposals = {t: rows[i] for t,rows in frames.items()}
        work.append(Work(seed,[[] for _ in range(144)],proposals,{},{}))
    for j,batch in enumerate(recorder.rounds):
        for i,(q,a,retried) in enumerate(batch):
            facts = src.cache[q,a].facts
            if retried:
                facts = merge((facts,src.cache[q,1-a].facts))
            work[i].facts[j//4].append(facts)
    for e in recorder.direct:
        slot = 3*src.roster[e.q.origin,e.q.dest]+e.q.profile
        # Use the local alternative only, no shared price.
        work[e.cell].direct.setdefault(e.batch//4+1,[]).append((e.batch,slot,e.primary,prices[e.q][0]))
    for e,value in outcomes.items():
        work[e%8].outcomes[e] = value
    return work


def verify(rows, profile, frames, notices, anchor, base):
    arm,mode,initial = PROFILES[profile]
    observed = summarize(rows,profile)
    table = observed["phases"]
    u,_,d,_ = table["support"]
    check([u-observed["prices"][0],d+14-observed["prices"][1]] == base[:2], "support directions")
    check(observed["wire"] == base[8]+observed["background"]+observed["others"], "overall wire")
    if arm == "none":
        check(not observed["owners"] and observed["net"] == 0, "support only")
        return observed
    prereg, selected, _, _ = register(frames, notices, arm)
    check(rows[0]["audit"] == digest([prereg,selected]), "full disclosure")
    record = anchor[arm]
    details = record["details"][mode]
    check(observed["prices"] == [record["up"],record["down"]], "directional prices")
    check(table["audit"][0]+table["audit"][2] == record["fees"][mode], "audit frames")
    check(observed["background"] == details["background"], "same hold charge")
    route = record["route"]
    owners = route["owners"] if profile != "deny" else [DENIED]*len(route["owners"])
    check(observed["owners"] == owners, "same winning owners")
    if arm == "free":
        check(observed["net"] == details["net"], "same free net")
    else:
        active = details["funding"]["instant"][CAPS.index(initial)]
        check([observed["tools"],observed["sales"],observed["others"],observed["net"]] ==
              [active[j] for j in (8,9,13,16)], "admission")
    wire = route["wire"] if profile != "deny" else [route["wire"][0],0,0,0]
    check([table[k][0]+table[k][2] for k in ("buyer","seller","buyer_result","seller_result")] == wire,
          "negotiation prices")
    return observed


def measure(work, frames, notices, anchor, base, reverse, clocks):
    output = {}
    states = set()
    for key in (reversed(PROFILES) if reverse else PROFILES):
        rows,timing = launch(work,key,reverse)
        output[key] = verify(rows,key,frames,notices,anchor,base)
        states.add(rows[0]["states"])
        clocks.setdefault(key,[]).append(timing)
    check(len(states) == 1, "same support states across arms")
    return output
