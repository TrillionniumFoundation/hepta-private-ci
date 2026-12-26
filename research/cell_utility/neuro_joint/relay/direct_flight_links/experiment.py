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
from ..direct_flight_half.front import offers,relax
from ..direct_flight_half.root import Router,FIELDS
from .relay import Directed,COLUMNS,RULES
from ..direct_flight_hint.history import Memory,index


def study(recorder,paid,retained,prior,waiting,reverse,measured):
    source = retained.source
    purchased = {e.q for e,x in zip(recorder.events,paid,strict=True) if x is not None}
    roster = {(retained.airport[u],retained.airport[v]):idx for (u,v),idx in source.roster.items()}
    edges = {slot:pair for pair,slot in roster.items()}
    direct = {}
    for e in recorder.direct:
        direct.setdefault(e.batch,[]).append(e)
    table = {}
    history = [Memory() for _ in range(8)]
    sizes = []
    candidates = [0,0]
    routers = {k:Router(k) if k=='gate' else Directed(k) for k in (reversed(RULES) if reverse else RULES)}
    taken,observed = set(),[]
    for j,batch in enumerate(recorder.rounds):
        if j%48 == 0:
            day = batch[0][0].date
            cells = [Cell(roster) for _ in range(8)]
            past = [(set(),{}) for _ in range(8)]
            public,complete = {},{}
            complete_legs = set()
            for service in routers.values():
                service.reset()
        for e in direct.get(j,()):
            u,v = retained.airport[e.q.origin],retained.airport[e.q.dest]
            k = 3*roster[u,v]+e.q.profile
            q = Request(8*j+e.cell,k,u,v,e.primary)
            own = cells[q.buyer]
            local = own.price.get(k,INF)
            # A policy receives only the current direct request, own earlier result and its old table.
            sales = {s:routers[s].sale(q,e.allowance,local) for s in RULES}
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
            conditions = relax(q,own,past)
            check(conditions[0] or not any(sales.values()),"necessary evidence")
            for s in sales.values():
                if s:
                    check(any((m & s) == m for m in previous["supports"]),
                          "paid supplier set")
            check(not sales["gate"] or all(sales.values()),"gate retained")
            observed.append([previous["kind"],list(conditions),[sales[k] for k in RULES]])
        for cell,(q,arm,retry) in zip(cells,batch,strict=True):
            check(q.date == day and not (retry and q in purchased),"paid sequence")
            cell.add(retained.legs(q,arm))
            if retry or q in purchased:
                cell.add(retained.legs(q,1-arm))
        if j % 4 == 3 and j % 48 != 47:
            proposals = [offers(cell,edges) for cell in cells]
            screened = [m.screen(p[0],edges) for m,p in zip(history,proposals,strict=True)]
            catalogues = [index(c.legs) for c in cells]
            candidates[0] += sum(len(p[0]) for p in proposals)
            candidates[1] += sum(reject for _,reject in proposals)
            for name,service in routers.items():
                if name=="gate":
                    service.sync(j//4+1,cells,edges,proposals,reverse)
                else:
                    service.sync(j//4+1,cells,edges,proposals,screened,catalogues,reverse)
            past = [(cell.legs.copy(),cell.direct.copy()) for cell in cells]
            complete_legs = set.union(*(p[0] for p in past))
            for cell in cells:
                public.update(cell.proposals(public,True))
                complete.update(cell.proposals(complete,False))
            check(routers["gate"].public == public,"exact old price path")
        if j%48==47:
            for key,service in routers.items():
                if key!="gate":
                    service.history.close()
            sizes.append([h.close(j//48,c) for h,c in zip(history,cells,strict=True)])
    check(digest([table[e.q] for e in recorder.direct]) == prior["trace"], "paid historical observations")
    for i,name in enumerate(("local","gate","complete","full")):
        old = prior["views"][name]
        new = buy_witness(source,recorder.direct,table,i,waiting,old[4],False)
        check(new == old and new[0] == new[1] and new[2] == 19*new[1],"paid selected outcomes")
    check(len(observed)==len(measured["positive"]),"all positive events")
    results = {k:v.finish() for k,v in routers.items()}
    results["gate"]["counts"].extend([0]*(len(COLUMNS)-len(FIELDS)))
    return dict(observed=observed,methods=results,sizes=sizes,candidates=candidates)


def perform(src,reverse,clocks,retry,purchase,prior,comparison):
    t = tick()
    retained = Retained(src,clocks.setdefault("replay",{}))
    results = []
    for i,seed in enumerate(SEEDS):
        _,batches = inputs(src,seed)
        recorder = Trace(src)
        raw,_,_ = path(recorder,batches,4,PRIMARY,reverse,recorder.trigger)
        check(raw == retry["panels"]["4"][i][PRIMARY],"same routing")
        first,paid = buy(src,recorder.events,10,"first")
        check(first == purchase["panels"][i]["prices"]["10"]["first"],"same prior purchases")
        waiting = recorder.waiting | {e.batch for e,p in zip(recorder.events,paid,strict=True) if p is not None}
        h = tick()
        results.append(study(recorder,paid,retained,prior["panels"][i],waiting,reverse,comparison["panels"][i]))
        clocks.setdefault("observe_and_publish",[]).append(elapsed(h))
    check(fingerprint(retained.tool) == src.expected and len(retained.cache) == prior["replay_calls"]
          and retained.scans == prior["replay_scans"], "paid observations only")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results,fields=list(COLUMNS),rules=list(RULES),replay_calls=len(retained.cache),
                replay_scans=retained.scans)
