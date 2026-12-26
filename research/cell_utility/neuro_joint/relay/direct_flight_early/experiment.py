"""Historical paid labels only. Caller does not supply coalitions to a causal buyer."""
from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, digest, fingerprint
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_purchase.buy import buy
from ..direct_flight_retry.policy import path,PRIMARY
from ..direct_flight_visibility.view import Retained,Trace,minimum,INF
from ..direct_flight_visibility.experiment import buy_witness
from ..direct_flight_witness.price import Cell
from ..direct_flight_synergy.links import Request
from ..direct_flight_mesh.model import Work,METHODS
from ..direct_flight_mesh.audit import verify
from ..direct_flight_stream.state import merge
from .workers import launch


def prepare(recorder,paid,retained,prior,waiting):
    source = retained.source
    purchased = {e.q for e,x in zip(recorder.events,paid,strict=True) if x is not None}
    roster = {(retained.airport[u],retained.airport[v]):idx for (u,v),idx in source.roster.items()}
    edges = {slot:pair for pair,slot in roster.items()}
    direct = {}
    for e in recorder.direct:
        direct.setdefault(e.batch,[]).append(e)
    table = {}
    work = [Work(source.initial & sum(7 << (3*j) for j in range(i,128,8)),edges)
            for i in range(8)]
    for j,batch in enumerate(recorder.rounds):
        if j%48==0:
            day = batch[0][0].date
            cells = [Cell(roster) for _ in range(8)]
            previous = set()
        for e in direct.get(j,()):
            u,v = retained.airport[e.q.origin],retained.airport[e.q.dest]
            k = 3*roster[u,v]+e.q.profile
            q = Request(8*j+e.cell,k,u,v,e.primary)
            work[e.cell].direct[j] = q
            own = cells[e.cell]
            value = minimum(own.legs|previous,u,v,e.q.profile)
            table[e.q] = (value,)
            if value<e.primary<=own.price.get(k,INF):
                check(source.selected(e.q,1).price<=value,"prior paid outcome")
                work[e.cell].outcomes[q.event] = True
        for i,(cell,(q,arm,retry)) in enumerate(zip(cells,batch,strict=True)):
            check(q.date==day and not (retry and q in purchased),"paid sequence")
            rows = work[i].legs[j]
            rows.update(retained.legs(q,arm))
            if retry or q in purchased:
                rows.update(retained.legs(q,1-arm))
            cell.add(rows)
            facts = source.selected(q,arm).facts
            if retry:
                facts = merge((facts,source.selected(q,1-arm).facts))
            work[i].facts[j] = facts
        if j%4==3 and j%48!=47:
            previous = set.union(*(c.legs for c in cells))
    before = prior["views"]["full"]
    check(buy_witness(source,recorder.direct,table,0,waiting,before[4],False)==before,"full paid witness")
    return work


def compare(work,reverse,baseline,clock):
    result = {}
    for key in (reversed(METHODS) if reverse else METHODS):
        profiles = {}
        expected = baseline[key]
        for early in ((True,False) if reverse else (False,True)):
            reports,timing = launch(work,(key,early),reverse)
            observed = verify(reports)
            check(observed==expected,"identical mesh replay")
            waits = sorted(w for r in reports for w in r["waits"])
            check([w[0] for w in waits]==[e for e,m in expected["sales"]],"all requests timed")
            mode = "early" if early else "deferred"
            clock.setdefault("ipc",{}).setdefault(key+"_"+mode,[]).append(timing)
            clock.setdefault("waits",{}).setdefault(key+"_"+mode,[]).append(waits)
            profiles[mode] = [[e,n] for e,n,a,b in waits]
        result[key] = dict(history=digest(expected),positions=profiles)
    return result


def perform(src,reverse,clocks,retry,purchase,prior,mesh):
    t = tick()
    retained = Retained(src,clocks.setdefault("replay",{}))
    cases = []
    for i,seed in enumerate(SEEDS):
        _,batches = inputs(src,seed)
        recorder = Trace(src)
        raw,_,_ = path(recorder,batches,4,PRIMARY,reverse,recorder.trigger)
        check(raw==retry["panels"]["4"][i][PRIMARY],"support decisions")
        first,paid = buy(src,recorder.events,10,"first")
        check(first==purchase["panels"][i]["prices"]["10"]["first"],"purchases")
        waiting = recorder.waiting | {e.batch for e,p in zip(recorder.events,paid,strict=True) if p is not None}
        h = tick()
        work = prepare(recorder,paid,retained,prior["panels"][i],waiting)
        clocks.setdefault("prepare",[]).append(elapsed(h))
        cases.append(compare(work,reverse,mesh["panels"][i],clocks))
    check(fingerprint(retained.tool)==src.expected and len(retained.cache)==prior["replay_calls"]
          and retained.scans==prior["replay_scans"],"old paid record")
    clocks["rollout"] = elapsed(t)
    return cases
