"""Prior paid legs only. No independent paired inventory table."""
from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, fingerprint
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_retry.policy import path, PRIMARY
from ..direct_flight_purchase.buy import buy
from ..direct_flight_visibility.view import Retained, Trace
from ..direct_flight_visibility.experiment import buy_witness
from ..direct_flight_witness.price import Cell
from ..direct_flight_offer.value import INF, Candidate, ALL, choose
from .evidence import audit, SCALE, COSTS, NAMES, sign


def freeze(recorder, paid, retained):
    frames, notices = {}, [[] for _ in range(8)]
    actual = {e.batch: [] for e in recorder.direct}
    for e in recorder.direct:
        actual[e.batch].append(e)
    bought = {e.q for e, x in zip(recorder.events, paid, strict=True) if x is not None}
    src = retained.source
    roster = {(retained.airport[u], retained.airport[v]): slot for (u, v), slot in src.roster.items()}
    prices, candidates = {}, []
    for j, batch in enumerate(recorder.rounds):
        if j % 48 == 0:
            cells = [Cell(roster) for _ in range(8)]
            visible, submitted, public = [{} for _ in range(8)], [{} for _ in range(8)], {}
            date = batch[0][0].date
        for e in actual.get(j, ()):
            k = 3*src.roster[e.q.origin, e.q.dest]+e.q.profile
            local = cells[e.cell].price.get(k, INF)
            known = min(public.get(k, INF), local)
            prices[e.q] = (local, known)
            if known >= e.primary:
                continue

            def affordable(books):
                return tuple(book[k] if book.get(k, INF) < e.primary else INF for book in books)

            record = Candidate(8*(j//48)+e.cell, j, local < e.primary, affordable(visible), affordable(submitted))
            check(record.eligible(ALL) and record.eligible(ALL, True), "paid event")
            check(record.minimum(ALL) == record.minimum(ALL, True), "reconstructed public quote")
            notices[e.cell].append((j, k | (32768 if record.local else 0), e.primary))
            candidates.append(record)
        for i, (q, arm, retry) in enumerate(batch):
            check(q.date == date and not (retry and q in bought), "same date")
            cells[i].add(retained.legs(q, arm))
            if retry or q in bought:
                cells[i].add(retained.legs(q, 1-arm))
        if j % 4 != 3 or j % 48 == 47:
            continue
        changes = []
        for i, cell in enumerate(cells):
            offers = cell.proposals({}, True)
            check(all(offers[k] <= price for k, price in visible[i].items()), "nonincreasing")
            changes.append({k: v for k, v in offers.items() if v < visible[i].get(k, INF)})
            visible[i] = offers
            submitted[i].update(cell.proposals(public, True))
        for row in changes:
            for k, v in row.items():
                public[k] = min(v, public.get(k, INF))
        frames[(j+1)//4] = changes
    check(len(choose(candidates, ALL)) == len(candidates), "new unobserved requests possible")
    return prices, frames, notices


def perform(src, reverse, clocks, retry, purchase, prior, previous):
    t = tick()
    retained = Retained(src, clocks.setdefault("replay", {}))
    results = []
    for i, seed in enumerate(SEEDS):
        _, batches = inputs(src, seed)
        recorder = Trace(src)
        raw, _, _ = path(recorder, batches, 4, PRIMARY, reverse, recorder.trigger)
        check(raw == retry["panels"]["4"][i][PRIMARY], "same support decisions")
        first, paid = buy(src, recorder.events, 10, "first")
        check(first == purchase["panels"][i]["prices"]["10"]["first"], "same prior direct checks")
        before = prior["panels"][i]
        waiting = recorder.waiting | {e.batch for e, p in zip(recorder.events, paid, strict=True)
                                      if p is not None}
        check(before["views"]["gate"][0] == before["views"]["gate"][1], "no previously blocked events")
        h = tick()
        prices, frames, notices = freeze(recorder, paid, retained)
        clocks.setdefault("preparation", []).append(elapsed(h))
        for j, view in enumerate(("local", "gate")):
            actual = buy_witness(src, recorder.direct, prices, j, waiting, before["views"][view][4], False)
            check(actual == before["views"][view], "same paid decisions")
        check(len(frames) == 132, "date cutoffs")
        h = tick()
        result = audit(frames, notices, previous["panels"][i], reverse)
        clocks.setdefault("audit", []).append(elapsed(h))
        results.append(result)
    check(fingerprint(retained.tool) == src.expected and len(retained.cache) == prior["replay_calls"]
          and retained.scans == prior["replay_scans"], "same paid observations")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results, fields=list(COSTS), columns=list(NAMES), scale=SCALE,
                replay_calls=len(retained.cache), replay_scans=retained.scans)


def total(rows):
    return list(map(sum, zip(*rows, strict=True)))


def summarize(panels):
    endpoints = [[total(p["intervals"][i][j] for p in panels) for j in range(len(NAMES))] for i in range(8)]
    per = {}
    for j, key in enumerate(NAMES):
        signs = [sign(published[j]) for r in panels for published in r["intervals"]]
        per[key] = [signs.count(k) for k in ("positive", "zero", "negative", "unresolved")]
    resolved = {}
    for j, k in ((0, 1), (2, 3), (4, 5), (5, 6)):
        counts = [sum(sign(p["intervals"][i][j]) == "unresolved" and
                      sign(p["intervals"][i][k]) != "unresolved" for p in panels) for i in range(8)]
        resolved[NAMES[j]+"_to_"+NAMES[k]] = counts
    return dict(costs=total(p["costs"] for p in panels), before=sum(p["before"] for p in panels),
                after=total(p["after"] for p in panels), endpoints=endpoints, signs=per, resolved=resolved,
                positive=[sum(p["after"][i] > 0 for p in panels) for i in range(3)])
