"""Separate per-peer public tasks before running the real streams."""
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check,digest,fingerprint
from ..direct_flight_delay.route import SEEDS,assignment
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_purchase.buy import buy
from ..direct_flight_retry.policy import path,PRIMARY
from ..direct_flight_visibility.view import Retained,Trace,INF,minimum
from ..direct_flight_witness.price import Cell
from ..direct_flight_mesh.model import Work
from ..direct_flight_synergy.links import Request
from ..direct_flight_stream.state import merge
from ..direct_flight_deadline.retire import calendar
from ..direct_flight_finalize.address import targets
from .workers import launch
from .audit import MODES,verify


def prepare(retained,recorder,paid,dates,tables,events):
    src = retained.source
    bought = {e.q for e,x in zip(recorder.events,paid,strict=True) if x is not None}
    roster = {(retained.airport[u],retained.airport[v]):idx for (u,v),idx in src.roster.items()}
    edges = {slot:pair for pair,slot in roster.items()}
    tape = [Work(src.initial & sum(7<<(3*j) for j in range(i,128,8)),edges) for i in range(8)]
    for item in tape:
        item.next,item.retired = {},{}
        for t in range(1,145):
            day = dates[(t-1)//12]
            p = 1+(t-1)%12
            item.retired[t] = {k for k,w in day.items() if w<=p}
            item.next[t] = {k for k,w in day.items() if w==p+1}
    tape[1].tables = tables
    direct = {}
    for e in recorder.direct:
        direct.setdefault(e.batch,[]).append(e)
    historical = set()
    for j,batch in enumerate(recorder.rounds):
        if not j%48:
            cells,union = [Cell(roster) for _ in range(8)],set()
        for e in direct.get(j,()):
            u,v = retained.airport[e.q.origin],retained.airport[e.q.dest]
            k = 3*roster[u,v]+e.q.profile
            i = e.cell
            event = 8*j+i
            tape[i].direct[j] = Request(event,k,u,v,e.primary)
            if cells[i].price.get(k,INF)>=e.primary:
                bound = minimum(cells[i].legs|union,u,v,e.q.profile)
                if bound<e.primary:
                    check(src.selected(e.q,1).price<=bound,"historical verification")
                    historical.add(event)
                    tape[i].outcomes[event] = True
        for i,(q,arm,retry) in enumerate(batch):
            slot = 3*src.roster[q.origin,q.dest]+q.profile
            check(tables[j//48][slot]==i and dates[j//48][slot]==1+(j//4)%12,"scheduled path")
            rows = tape[i].legs[j]
            rows.update(retained.legs(q,arm))
            if retry or q in bought:
                rows.update(retained.legs(q,1-arm))
            cells[i].add(rows)
            facts = src.selected(q,arm).facts
            if retry:
                facts = merge((facts,src.selected(q,1-arm).facts))
            tape[i].facts[j] = facts
        if j%4==3:
            union = set.union(*(c.legs for c in cells))
    check(sorted(historical)==events,"paid opportunity set")
    return tape


def perform(src,reverse,clocks,retry,purchase,mesh,prior,desk):
    t = tick()
    retained = Retained(src,clocks.setdefault("replay",{}))
    results = []
    dates = calendar(src.roster,src.world.held)
    for i,seed in enumerate(SEEDS):
        start = tick()
        tasks,batches = inputs(src,seed)
        orders,_ = assignment(seed)
        tables = targets(tasks,orders,src.roster)
        recorder = Trace(src)
        raw,_,_ = path(recorder,batches,4,PRIMARY,reverse,recorder.trigger)
        first,paid = buy(src,recorder.events,10,"first")
        check(raw==retry["panels"]["4"][i][PRIMARY],"same routing")
        check(first==purchase["panels"][i]["prices"]["10"]["first"],"same purchases")
        events = prior["panels"][i]["events"]
        tape = prepare(retained,recorder,paid,dates,tables,events)
        basis = desk["panels"][i]["methods"]["matched"]
        states = mesh["panels"][i]["gate"]["states"]
        clocks.setdefault("build",[]).append(elapsed(start))
        methods = {}
        for mode in (MODES[::-1] if reverse else MODES):
            rows,times = launch(tape,mode,reverse)
            result = verify(rows,mode,events,basis,states)
            methods[mode] = result
            clocks.setdefault(mode,[]).append(times)
        check(len({digest(v["sales"]) for v in methods.values()})==1,"same grants")
        if i==0:
            reject,clock = launch(tape,"abort",reverse)
            clocks["interruption"] = clock
            check(reject=={"incomplete":"missing scheduler confirmation"},"interrupted")
        results.append(dict(seed=seed,methods=methods))
    check(fingerprint(retained.tool)==src.expected and len(retained.cache)==mesh["replay_calls"]
          and retained.scans==mesh["replay_scans"],"same observed legs")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results,interruption=reject)
