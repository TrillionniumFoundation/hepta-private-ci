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
from .links import Request,send,relevant,front,cheapest
from .coverage import exact,suppliers,TYPES
from .solicit import Service,PLANS,FIELDS,label


def observe(q,own,past):
    local = front(relevant(q,own))
    replies = {}
    for i in suppliers(q):
        replies[i] = send(q,past[i])
    combined = set(local)
    for r in replies.values():
        combined.update(r.sent)
    return local,replies,cheapest(combined,q.price)


def solve(q,own,past,local,answers):
    parts = [local if j == q.buyer else answers[j].sent for j in range(8)]
    return exact(q,own,past,parts)


def cheapest_support(q,answers,solution):
    def key(mask):
        return (sum(answers[i].wire+18 for i in answers if mask >> i & 1),mask)
    selected = min(solution["supports"],key=key)
    return [i for i in answers if selected >> i & 1]


def study(recorder,paid,retained,prior,waiting,reverse):
    source = retained.source
    purchased = {e.q for e,x in zip(recorder.events,paid,strict=True) if x is not None}
    roster = {(retained.airport[u],retained.airport[v]):idx for (u,v),idx in source.roster.items()}
    direct = {}
    for e in recorder.direct:
        direct.setdefault(e.batch,[]).append(e)
    table = {}
    order = reversed(PLANS) if reverse else PLANS
    policies = {label(k):Service(k) for k in order}
    oracle = Service(None)
    consumed = {k:set() for k in policies}
    taken,positives = set(),[]
    attempts = 0
    for j,batch in enumerate(recorder.rounds):
        if j%48 == 0:
            day = batch[0][0].date
            cells = [Cell(roster) for _ in range(8)]
            earlier = [set() for _ in range(8)]
            public,complete = {},{}
            all_legs = set()
        for e in direct.get(j,()):
            u,v = retained.airport[e.q.origin],retained.airport[e.q.dest]
            k = 3*roster[u,v]+e.q.profile
            q = Request(8*j+e.cell,k,u,v,e.primary)
            own = cells[e.cell].legs
            personal = cells[e.cell].price.get(k,INF)
            answer = minimum(own|all_legs,u,v,e.q.profile)
            table[e.q] = (personal,min(personal,public.get(k,INF)),min(personal,complete.get(k,INF)),answer)
            if e.allowance in taken:
                check(answer >= q.price, "later positive would compete")
            local,answers,projected = observe(q,own,earlier)
            check(projected == (answer if answer < q.price else INF),"frontier exact")
            if personal >= q.price:
                attempts += 1
                # No policy receives future, paid outcomes or the other peers' private state.
                selected = {}
                for key,service in policies.items():
                    if e.allowance not in consumed[key]:
                        selected[key] = service.order(q,local,answers.__getitem__)
                        if selected[key]:
                            consumed[key].add(e.allowance)
                if projected == INF:
                    check(not any(selected.values()),"no false positives")
                    continue
            else:
                check(cheapest(local,q.price) == personal,"own")
                selected = {}
                for used in consumed.values():
                    used.add(e.allowance)
            check(answer < q.price,"paid")
            taken.add(e.allowance)
            solution = solve(q,own,earlier,local,answers)
            solution["gate"] = int(table[e.q][1] < q.price)
            has_individual = int(table[e.q][2] < q.price)
            check(has_individual == int(personal < q.price or bool(solution["complete"])), "old complete coverage")
            check(all(s in solution["supports"] for s in selected.values() if s),"one minimal support")
            positives.append(solution)
            if personal >= q.price:
                ideal = cheapest_support(q,answers,solution)
                check(oracle.order(q,local,answers.__getitem__,ideal) == sum(1<<i for i in ideal), "oracle")
        for cell,(q,arm,retry) in zip(cells,batch,strict=True):
            check(q.date == day and not (retry and q in purchased),"paid sequence")
            cell.add(retained.legs(q,arm))
            if retry or q in purchased:
                cell.add(retained.legs(q,1-arm))
        if j % 4 == 3 and j % 48 != 47:
            earlier = [cell.legs.copy() for cell in cells]
            all_legs = set.union(*earlier)
            for cell in cells:
                public.update(cell.proposals(public,True))
                complete.update(cell.proposals(complete,False))
    check(digest([table[e.q] for e in recorder.direct]) == prior["trace"], "all four historical price views")
    for i,name in enumerate(("local","gate","complete","full")):
        old = prior["views"][name]
        new = buy_witness(source,recorder.direct,table,i,waiting,old[4],False)
        check(new == old and new[0] == new[1] and new[2] == 19*new[1],"known observed outcomes")
    local_count = prior["views"]["local"][0]
    available = len(positives)-local_count
    check(available == oracle.counts["hit"],"all incremental rights")
    for key in PLANS:
        if key[1]==7 and not key[2]:
            check(policies[label(key)].counts["hit"] == available,"ungated full collection")
    return dict(old=[prior["views"][k][0] for k in ("local","gate","complete","full")],
                direct=len(recorder.direct),attempts=attempts,positive=positives,oracle=oracle.finish(),
                methods={k:v.finish() for k,v in policies.items()})


def perform(src,reverse,clocks,retry,purchase,prior):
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
        results.append(study(recorder,paid,retained,prior["panels"][i],waiting,reverse))
        clocks.setdefault("projection_and_coverage",[]).append(elapsed(h))
    check(fingerprint(retained.tool) == src.expected and len(retained.cache) == prior["replay_calls"]
          and retained.scans == prior["replay_scans"], "paid observations only")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results,fields=list(FIELDS),types=list(TYPES),replay_calls=len(retained.cache),
                replay_scans=retained.scans)
