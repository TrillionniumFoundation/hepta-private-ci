"""Run counterfactuals on a common paid observation stream."""
from types import SimpleNamespace
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check,digest,fingerprint
from ..direct_flight_credit.replay import update
from ..direct_flight_delta.codec import combine
from ..direct_flight_stream.state import merge
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_purchase.buy import buy
from ..direct_flight_retry.policy import path,PRIMARY
from ..direct_flight_visibility.view import Retained,Trace,INF,minimum
from ..direct_flight_witness.price import Cell
from ..direct_flight_half.front import offers
from ..direct_flight_hint.history import Memory,index
from ..direct_flight_monotone.match import Stable
from ..direct_flight_adapt.topology import Adaptive,MODES,FEATURES
from .bank import Observation,Ranking,FEATURES as COLUMNS


def replay(retained,recorder,paid,reverse,prior,previous):
    source = retained.source
    bought = {e.q for e,x in zip(recorder.events,paid,strict=True) if x is not None}
    roster = {(retained.airport[u],retained.airport[v]):idx for (u,v),idx in source.roster.items()}
    edges = {k:v for v,k in roster.items()}
    direct = {}
    for e in recorder.direct:
        direct.setdefault(e.batch,[]).append(e)
    methods = MODES[::-1] if reverse else MODES
    bank = Observation(edges)
    topologies = {key:Ranking(bank.additional,edges,key) for key in methods}
    scenarios = {key:Adaptive(topologies[key],edges,255) for key in methods}
    control = Stable("matched",edges,255)
    cases = [*scenarios.values(),control]
    if reverse:
        cases.reverse()
    previously_paid = {e for key in ("gate","learn2") for e,_ in prior[key]["sales"]}
    # Include all earlier paid full witnesses, even if none of the three mesh
    # methods exercised that sale. No undisclosed label is available here.
    historical = set()
    states,current = [source.initial],[source.initial]*8
    memory = [Memory() for _ in range(8)]
    orders = []
    for j,batch in enumerate(recorder.rounds):
        if not j%48:
            for graph in topologies.values():
                graph.plan(j//48)
            cells = [Cell(roster) for _ in range(8)]
            union = set()
        for e in direct.get(j,()):
            u,v = retained.airport[e.q.origin],retained.airport[e.q.dest]
            k = 3*roster[u,v]+e.q.profile
            local = cells[e.cell].price.get(k,INF)
            event = 8*j+e.cell
            paid_check = False
            if local>=e.primary:
                full = minimum(cells[e.cell].legs|union,u,v,e.q.profile)
                if full<e.primary:
                    check(source.selected(e.q,1).price<=full,"existing purchase")
                    paid_check = True
                    historical.add(event)
            orders.append((event,k,e.primary,local,paid_check))
        for i,(q,arm,retry) in enumerate(batch):
            slot = 3*source.roster[q.origin,q.dest]+q.profile
            check(arm==1-((current[i]>>slot)&1) and not (retry and q in bought),"support")
            facts = source.selected(q,arm).facts
            if retry:
                facts = merge((facts,source.selected(q,1-arm).facts))
            current[i] = update(current[i],facts)
            cells[i].add(retained.legs(q,arm))
            if retry or q in bought:
                cells[i].add(retained.legs(q,1-arm))
        if j%4!=3:
            continue
        t = j//4+1
        books = []
        if t%12:
            union = set.union(*(c.legs for c in cells))
            for mem,c in zip(memory,cells,strict=True):
                screened = mem.screen(offers(c,edges)[0],edges)["past"]
                full = {k:v for k,v in c.proposals({},True).items() if v<65536}
                books.append(SimpleNamespace(own=c.price,full=full,parts=screened,index=index(c.legs)))
        else:
            for mem,c in zip(memory,cells,strict=True):
                mem.close(j//48,c)
        base = states[-1]
        up = [base^v for v in current]
        new,_,*down = combine(base,up)
        for c in cases:
            c.step(t,orders,books,cells[0],up,down,reverse)
        bank.update(t,up)
        if not t%12:
            d = t//12-1
            for (i,k),(barrier,row) in control.root.source.items():
                check((barrier-1)//12==d and 0<barrier%12<=10,"eligible assignment")
                bank.inspect(d,i,k,row)
            bank.close(d,cells)
        orders = []
        states.append(new)
        current = [new]*8
    check(previously_paid<=historical,"all old events")
    events = sorted(historical)
    check(events==previous["events"],"same eligible set")
    matched = previous["methods"]["matched"]["records"][255]
    local = previous["methods"]["local"]["records"][255]
    check(control.extract(events)==matched and digest(states)==prior["gate"]["states"],"same queries")
    diagnostic = bank.report()
    check(all(r[0]==matched[3] for r in diagnostic.values()),"each active demand")
    out = {}
    for key,c in scenarios.items():
        row = c.extract(events)
        check(row[3]==matched[3] and not local[0]&~row[0],"unchanged demand and root grants")
        details = c.root.history.details()
        check(details[0]==row[3],"all assignments")
        if not key.endswith("_wrong"):
            check(details[2]==diagnostic["all_"+key][-1],"same active scores")
        out[key] = dict(record=row,details=details,
                        lost=(matched[0]&~row[0]).bit_count(),gain=(row[0]&~matched[0]).bit_count())
    return dict(modes=out,diagnostic=diagnostic,wire=dict(bank.wire),base=matched)


def perform(src,reverse,clocks,retry,purchase,mesh,prior):
    t = tick()
    retained = Retained(src,clocks.setdefault("replay",{}))
    results = []
    for i,seed in enumerate(SEEDS):
        _,batches = inputs(src,seed)
        recorder = Trace(src)
        raw,_,_ = path(recorder,batches,4,PRIMARY,reverse,recorder.trigger)
        check(raw==retry["panels"]["4"][i][PRIMARY],"routing")
        first,paid = buy(src,recorder.events,10,"first")
        check(first==purchase["panels"][i]["prices"]["10"]["first"],"purchase")
        h = tick()
        results.append(replay(retained,recorder,paid,reverse,mesh["panels"][i],prior["panels"][i]))
        clocks.setdefault("panels",[]).append(elapsed(h))
    check(fingerprint(retained.tool)==src.expected and len(retained.cache)==mesh["replay_calls"]
          and retained.scans==mesh["replay_scans"],"same observed legs")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results,fields=list(COLUMNS),features=list(FEATURES))
