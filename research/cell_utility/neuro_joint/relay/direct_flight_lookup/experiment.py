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
from ..direct_flight_deadline.retire import calendar,price,KEYS
from ..direct_flight_finalize.address import targets
from ..direct_flight_delay.route import assignment as permutations
from .policy import Lookup,resolver,MODES


def replay(retained,recorder,paid,reverse,prior,previous,cube,dates,reference,sinks,clocks):
    source = retained.source
    bought = {e.q for e,x in zip(recorder.events,paid,strict=True) if x is not None}
    roster = {(retained.airport[u],retained.airport[v]):idx for (u,v),idx in source.roster.items()}
    edges = {k:v for v,k in roster.items()}
    direct = {}
    for e in recorder.direct:
        direct.setdefault(e.batch,[]).append(e)
    policies = [(key,mode) for key in KEYS for mode in MODES]
    if reverse:
        policies.reverse()
    methods = {p:Lookup(edges,*p) for p in policies}
    tickets = []
    seen = [set() for _ in range(8)]
    previously_paid = {e for key in ("gate","learn2") for e,_ in prior[key]["sales"]}
    # Include all earlier paid full witnesses, even if none of the three mesh
    # methods exercised that sale. No undisclosed label is available here.
    historical = set()
    states,current = [source.initial],[source.initial]*8
    memory = [Memory() for _ in range(8)]
    orders = []
    for j,batch in enumerate(recorder.rounds):
        if not j%48:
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
            check(dates[j//48][slot]==1+(j//4)%12,"fixed calendar")
            check(sinks[j//48][slot]==i,"actual target")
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
        future = {slot for slot,d in dates[j//48].items() if d==2+(t-1)%12}
        view = {}
        for (key,mode),c in methods.items():
            visible = c.before(t,set().union(*seen))
            check(visible==view.setdefault(key,visible),"broker quotes")
            c.plan(t,seen,future,resolver(mode,t,sinks[j//48]))
            c.step(t,orders,books,cells[0],up,down,reverse)
        tickets.append(view)
        seen = [set() for _ in range(8)]
        orders = []
        states.append(new)
        current = [new]*8
    check(previously_paid<=historical,"all old events")
    events = sorted(historical)
    check(events==previous["events"],"same eligible set")
    check(digest(states)==prior["gate"]["states"] and events==cube["events"],"fixed support")
    out = {}
    for key in KEYS:
        reference_rows = reference["methods"][key]
        baseline = reference_rows["broadcast"]["record"]
        correct = methods[key,"broadcast"].root.sales
        out[key] = {}
        for mode in MODES:
            c = methods[key,mode]
            row = c.record(events)
            if mode in ("broadcast","buyer","wrong"):
                check(row["base"]==reference_rows[mode]["record"],"exact prior")
            if mode=="ask":
                check(row["base"]==reference_rows["buyer"]["record"],"actual lookup")
            if mode in ("stale","late","missing"):
                check(row["base"]==baseline,"full fallback")
            if mode=="wrong":
                check(dict(c.root.sales).items()<=dict(correct).items(),"only authorized recipients")
            else:
                check(c.root.sales==correct,"same controls")
            if mode.startswith("safe"):
                fee = int(mode[4:])
                check(row["record"][1]+fee*row["record"][2]<=baseline[1]+fee*baseline[2],"covered")
            out[key][mode] = row
            clocks.setdefault(key,{}).setdefault(mode,[]).append(dict(c.clock))
    return dict(methods=out,pre_exercise=digest(tickets))


def perform(src,reverse,clocks,retry,purchase,mesh,prior,cube,reference):
    t = tick()
    retained = Retained(src,clocks.setdefault("replay",{}))
    results = []
    dates = calendar(src.roster,src.world.held)
    for i,seed in enumerate(SEEDS):
        tasks,batches = inputs(src,seed)
        orders,_ = permutations(seed)
        assignment = targets(tasks,orders,src.roster)
        recorder = Trace(src)
        raw,_,_ = path(recorder,batches,4,PRIMARY,reverse,recorder.trigger)
        check(raw==retry["panels"]["4"][i][PRIMARY],"routing")
        first,paid = buy(src,recorder.events,10,"first")
        check(first==purchase["panels"][i]["prices"]["10"]["first"],"purchase")
        h = tick()
        results.append(replay(retained,recorder,paid,reverse,mesh["panels"][i],prior["panels"][i],
                              cube["panels"][i],dates,reference["panels"][i],assignment,
                              clocks.setdefault("pricing",{})))
        clocks.setdefault("panels",[]).append(elapsed(h))
    check(fingerprint(retained.tool)==src.expected and len(retained.cache)==mesh["replay_calls"]
          and retained.scans==mesh["replay_scans"],"same observed legs")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results,calendar=price())
