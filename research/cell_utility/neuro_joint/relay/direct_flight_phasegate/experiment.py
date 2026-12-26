"""Run counterfactuals on a common paid observation stream."""
from types import SimpleNamespace
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check,digest,fingerprint
from ..direct_flight_credit.replay import update
from ..direct_flight_delta.codec import combine
from ..direct_flight_stream.state import merge
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_purchase.buy import buy
from ..direct_flight_retry.policy import path,PRIMARY
from ..direct_flight_visibility.view import Retained,Trace,INF
from ..direct_flight_witness.price import Cell
from ..direct_flight_half.front import offers
from ..direct_flight_hint.history import Memory,index
from ..direct_flight_meter.codec import SUPPORT
from .window import Phase,ARMS,calendar,clock_price


def replay(retained,recorder,paid,reverse,layout):
    source = retained.source
    bought = {e.q for e,x in zip(recorder.events,paid,strict=True) if x is not None}
    roster = {(retained.airport[u],retained.airport[v]):idx for (u,v),idx in source.roster.items()}
    edges = {k:v for v,k in roster.items()}
    direct = {}
    for e in recorder.direct:
        direct.setdefault(e.batch,[]).append(e)
    names = ARMS[::-1] if reverse else ARMS
    cases = {k:Phase(edges,k) for k in names}
    seen = [set() for _ in range(8)]
    support = 0
    states,current = [source.initial],[source.initial]*8
    memory = [Memory() for _ in range(8)]
    orders = []
    for j,batch in enumerate(recorder.rounds):
        if not j%48:
            cells = [Cell(roster) for _ in range(8)]
        for e in direct.get(j,()):
            u,v = retained.airport[e.q.origin],retained.airport[e.q.dest]
            k = 3*roster[u,v]+e.q.profile
            local = cells[e.cell].price.get(k,INF)
            event = 8*j+e.cell
            orders.append((event,k,e,local))
        for i,(q,arm,retry) in enumerate(batch):
            slot = 3*source.roster[q.origin,q.dest]+q.profile
            check(layout[j//48][slot]==(j//4%12,j%4),"fixed calendar")
            seen[i].add(slot)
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
        support += sum(len(SUPPORT.encode(t,v[i])) for v in (up,down) for i in range(1,8))
        for agent in cases.values():
            agent.publish(t,layout[j//48],seen,orders,books,cells[0],up,down,reverse,source)
        seen = [set() for _ in range(8)]
        orders = []
        states.append(new)
        current = [new]*8
    # This union is only an index for the published record. It is
    # unavailable during selection and is not an opportunity bound.
    events = sorted({e for c in cases.values() for e,k in c.exercises})
    return dict(methods={k:c.record(events) for k,c in cases.items()},
                union=events,states=digest(states),support=support)


def perform(src,reverse,clock,retry,purchase,mesh,prior,baseline):
    t = tick()
    retained = Retained(src,clock.setdefault("replay",{}))
    outcomes = {}
    for label,seeds in (("old",SEEDS),("new",tuple(range(16)))):
        panels = []
        for i,seed in enumerate(seeds):
            batches,layout,code = calendar(src,seed,label=="new")
            recorder = Trace(src)
            raw,_,_ = path(recorder,batches,4,PRIMARY,reverse,recorder.trigger)
            first,paid = buy(src,recorder.events,10,"first")
            start = tick()
            result = replay(retained,recorder,paid,reverse,layout)
            if label=="old":
                check(raw==retry["panels"]["4"][i][PRIMARY],"routing")
                check(first==purchase["panels"][i]["prices"]["10"]["first"],"purchase")
                check(result["states"]==mesh["panels"][i]["gate"]["states"],"support")
                eligible = prior["panels"][i]["events"]
                for key in ("gate","local","matched"):
                    q = result["methods"][key]
                    old = baseline["panels"][i]["methods"][key]["broadcast"]["record"]
                    check(q["record"][1:]==old[1:] and not q["conflicts"],"old bill")
                    check(sum(1<<eligible.index(e) for e,k in q["events"])==old[0],"same old sales")
            result.update(seed=seed,calendar=code,primary=raw,first=first,
                          common_calls=raw[13]+first[0],common_scans=raw[5]+raw[6]+first[4])
            panels.append(result)
            clock.setdefault("panels",[]).append(elapsed(start))
        if label=="old":
            check(len(retained.cache)==mesh["replay_calls"] and
                  retained.scans==mesh["replay_scans"],"reused static inventory")
        outcomes[label] = panels
    check(fingerprint(retained.tool)==src.expected,"same observed legs")
    clock["rollout"] = elapsed(t)
    return dict(**outcomes,price=clock_price(),replay_calls=len(retained.cache),replay_scans=retained.scans)
