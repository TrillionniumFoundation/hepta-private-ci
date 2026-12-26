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
from ..direct_flight_half.front import offers
from ..direct_flight_half.root import Router
from ..direct_flight_links.relay import Directed
from ..direct_flight_links.run import RETAIN,GRAPH
from .model import Work,METHODS
from .workers import launch
from .audit import verify
from ..direct_flight_hint.history import Memory,index
from ..direct_flight_credit.replay import update
from ..direct_flight_stream.state import merge
from ..direct_flight_delta.codec import combine


def study(recorder,paid,retained,prior,waiting,reverse,measured,saved,expected,clocks):
    source = retained.source
    purchased = {e.q for e,x in zip(recorder.events,paid,strict=True) if x is not None}
    roster = {(retained.airport[u],retained.airport[v]):idx for (u,v),idx in source.roster.items()}
    edges = {slot:pair for pair,slot in roster.items()}
    direct = {}
    for e in recorder.direct:
        direct.setdefault(e.batch,[]).append(e)
    table = {}
    history = [Memory() for _ in range(8)]
    work = [Work(source.initial & sum(7 << (3*j) for j in range(i,128,8)),edges)
            for i in range(8)]
    states = [source.initial]
    current = [source.initial]*8
    prices = {k:[] for k in METHODS}
    owners = {k:[] for k in METHODS}
    grants = {k:[] for k in METHODS}
    routers = {k:Router(k) if k=='gate' else Directed(k) for k in (reversed(METHODS) if reverse else METHODS)}
    taken,observed = set(),[]
    for j,batch in enumerate(recorder.rounds):
        if j%48 == 0:
            day = batch[0][0].date
            cells = [Cell(roster) for _ in range(8)]
            public,complete = {},{}
            complete_legs = set()
            for service in routers.values():
                service.reset()
        for e in direct.get(j,()):
            u,v = retained.airport[e.q.origin],retained.airport[e.q.dest]
            k = 3*roster[u,v]+e.q.profile
            q = Request(8*j+e.cell,k,u,v,e.primary)
            work[q.buyer].direct[j] = q
            own = cells[q.buyer]
            local = own.price.get(k,INF)
            # A policy receives only the current direct request, own earlier result and its old table.
            sales = {s:routers[s].sale(q,e.allowance,local) for s in METHODS}
            full = minimum(own.legs|complete_legs,u,v,e.q.profile)
            gate = min(local,public.get(k,INF))
            table[e.q] = (local,gate,min(local,complete.get(k,INF)),full)
            for key,s in routers.items():
                check(full <= min(local,s.public.get(k,INF)), "no invented quotes")
            check(bool(sales["gate"]) == (gate < q.price <= local),"gate coverage")
            if full >= q.price:
                check(not any(sales.values()),"no false positives")
                continue
            check(e.allowance not in taken,"one eligible per buyer day")
            taken.add(e.allowance)
            previous = measured["positive"][len(observed)]
            check(previous["gate"] == int(gate < q.price) and previous["buyer"] == q.buyer,
                  "same eligible opportunity")
            if local < q.price:
                check(previous["kind"] == "local" and not any(sales.values()),"local only")
                observed.append(None)
                continue
            check(not sales["gate"] or all(sales.values()),"gate retained")
            found = source.selected(e.q,1)
            check(found.price is not None and found.price<=full,"paid alternative")
            work[q.buyer].outcomes[q.event] = True
            for name,mask in sales.items():
                if mask:
                    grants[name].append([q.event,mask])
                    check(any((m&mask)==m for m in previous["supports"]),"eligible seller")
            observed.append([q.event,sales])
        for i,(cell,(q,arm,retry)) in enumerate(zip(cells,batch,strict=True)):
            check(q.date==day and not (retry and q in purchased),"paid sequence")
            slot = 3*source.roster[q.origin,q.dest]+q.profile
            check(arm==1-((current[i]>>slot)&1),"support decision")
            rows = work[i].legs[j]
            rows.update(retained.legs(q,arm))
            if retry or q in purchased:
                rows.update(retained.legs(q,1-arm))
            cell.add(rows)
            facts = source.selected(q,arm).facts
            if retry:
                facts = merge((facts,source.selected(q,1-arm).facts))
            work[i].facts[j] = facts
            current[i] = update(current[i],facts)
        if j % 4 == 3 and j % 48 != 47:
            proposals = [offers(cell,edges) for cell in cells]
            screened = [m.screen(p[0],edges) for m,p in zip(history,proposals,strict=True)]
            catalogues = [index(c.legs) for c in cells]
            for name,service in routers.items():
                if name=="gate":
                    service.sync(j//4+1,cells,edges,proposals,reverse)
                else:
                    service.sync(j//4+1,cells,edges,proposals,screened,catalogues,reverse)
            complete_legs = set.union(*(c.legs for c in cells))
            for cell in cells:
                public.update(cell.proposals(public,True))
                complete.update(cell.proposals(complete,False))
            check(routers["gate"].public == public,"exact old price path")
        if j%48==47:
            for key,service in routers.items():
                if key!="gate":
                    service.history.close()
            for h,c in zip(history,cells,strict=True):
                h.close(j//48,c)
        if j%4==3:
            for name,service in routers.items():
                prices[name].append(service.public.copy())
                owners[name].append(service.owners.copy())
            base = states[-1]
            new = combine(base,[base^v for v in current])[0]
            states.append(new)
            current = [new]*8
    check(digest([table[e.q] for e in recorder.direct]) == prior["trace"], "paid historical observations")
    for i,name in enumerate(("local","gate","complete","full")):
        old = prior["views"][name]
        new = buy_witness(source,recorder.direct,table,i,waiting,old[4],False)
        check(new == old and new[0] == new[1] and new[2] == 19*new[1],"paid selected outcomes")
    check(len(observed)==len(measured["positive"]),"all positive events")
    row,policies = saved
    result = {}
    for key in (reversed(METHODS) if reverse else METHODS):
        logical = routers[key].finish()
        check([e[1][key] for e in observed if e]==[m[policies.index(key)] for m in row["events"]],
              "earlier external receipts")
        data,timing = launch(work,key,reverse)
        live = verify(data)
        check(live["sales"]==sorted(grants[key]) and logical["rewards"]==live["rewards"],"same grants")
        check(live["prices"]==digest(prices[key]) and live["owners"]==digest(owners[key]),"same price paths")
        check(live["states"]==digest(states),"same support")
        check(live["counts"]==row["values"][key],"same graph, income and incremental wire")
        check(live["support"]==[expected[0],expected[1]-14] and
              live["total"][0]==expected[8]+live["counts"][10],"same complete ledger")
        clocks.setdefault(key,[]).append(timing)
        result[key] = live
    return result


def perform(src,reverse,clocks,retry,purchase,prior,comparison,archive,carry):
    t = tick()
    retained = Retained(src,clocks.setdefault("replay",{}))
    results = []
    check(archive["fields"]==list(RETAIN+GRAPH),"fields")
    for i,seed in enumerate(SEEDS):
        _,batches = inputs(src,seed)
        recorder = Trace(src)
        raw,_,_ = path(recorder,batches,4,PRIMARY,reverse,recorder.trigger)
        check(raw == retry["panels"]["4"][i][PRIMARY],"same routing")
        first,paid = buy(src,recorder.events,10,"first")
        check(first == purchase["panels"][i]["prices"]["10"]["first"],"same prior purchases")
        waiting = recorder.waiting | {e.batch for e,p in zip(recorder.events,paid,strict=True) if p is not None}
        h = tick()
        results.append(study(recorder,paid,retained,prior["panels"][i],waiting,reverse,comparison["panels"][i],
                             (archive["rows"][i],archive["policies"]),carry["panels"][i]["local"],
                             clocks.setdefault("ipc",{})))
        clocks.setdefault("observe_and_publish",[]).append(elapsed(h))
    check(fingerprint(retained.tool) == src.expected and len(retained.cache) == prior["replay_calls"]
          and retained.scans == prior["replay_scans"], "paid observations only")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results,fields=list(RETAIN+GRAPH),rules=list(METHODS),replay_calls=len(retained.cache),
                replay_scans=retained.scans)
