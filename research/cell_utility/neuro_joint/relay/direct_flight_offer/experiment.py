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
from .value import (INF, Candidate, ALL, ORDERS, choose, trial, enumerate_orders,
                    NAMES, COLUMNS, DROPS)


def freeze(recorder, paid, retained):
    actual = {e.batch: [] for e in recorder.direct}
    for e in recorder.direct:
        actual[e.batch].append(e)
    bought = {e.q for e, x in zip(recorder.events, paid, strict=True) if x is not None}
    src = retained.source
    roster = {(retained.airport[u], retained.airport[v]): slot for (u, v), slot in src.roster.items()}
    prices, candidates, requests, tape = {}, [], [], []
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
            candidates.append(record)
            requests.append(e.q)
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
        if any(changes):
            tape.append((j//48, changes))
    check(len(choose(candidates, ALL)) == len(candidates), "new unobserved requests possible")
    return prices, candidates, requests, tape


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
        frozen = previous["panels"][i]
        waiting = recorder.waiting | {e.batch for e, p in zip(recorder.events, paid, strict=True)
                                      if p is not None}
        check(before["views"]["gate"][0] == before["views"]["gate"][1], "no previously blocked events")
        h = tick()
        prices, events, queries, tape = freeze(recorder, paid, retained)
        clocks.setdefault("preparation", []).append(elapsed(h))
        for j, view in enumerate(("local", "gate")):
            actual = buy_witness(src, recorder.direct, prices, j, waiting, before["views"][view][4], False)
            check(actual == before["views"][view], "same paid decisions")
        check(all((q, 1) in src.cache for q in queries), "only previously purchased transfers")
        scans = [src.cache[q, 1].scans for q in queries]
        h = tick()
        result = trial(events, tape, waiting, scans, reverse)
        clocks.setdefault("enumeration", []).append(elapsed(h))
        complete = result["values"][ALL]
        gate, home = before["views"]["gate"], before["views"]["local"]
        check(complete[1:3] == frozen["omit_gate"][2:4], "paired wire")
        check(complete[0] == gate[1]-home[1] and complete[3] == gate[2]-home[2]
              and complete[4] == gate[3]-home[3], "query costs")
        check(complete[-1] == frozen["omit_gate"][-1]-frozen["local"][-1], "full payoff")
        results.append(result)
    check(fingerprint(retained.tool) == src.expected and len(retained.cache) == prior["replay_calls"]
          and retained.scans == prior["replay_scans"], "identical paid legs")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results, fields=list(NAMES), columns=list(COLUMNS), drop_fields=list(DROPS),
                replay_calls=len(retained.cache), replay_scans=retained.scans)


def total(rows):
    return list(map(sum, zip(*rows, strict=True)))


def summarize(panels):
    totals = [total(r["values"][s] for r in panels) for s in range(256)]
    shares = [total(r["shares"][i] for r in panels) for i in range(8)]
    active = [total(r["drop"][i] for r in panels) for i in range(8)]
    for i in range(8):
        shares[i][7] = min(r["shares"][i][7] for r in panels)
        shares[i][8] = max(r["shares"][i][8] for r in panels)
    check(enumerate_orders(totals) == [row[:3] for row in shares], "all 40320 orders")
    check(sum(row[2] for row in shares) == totals[-1][-1]*ORDERS, "efficiency")
    fixed = max(range(256), key=lambda j: (totals[j][-1], -j.bit_count(), -j))
    adapt = total(r["values"][r["best"]] for r in panels)
    return dict(full=totals[-1], shares=shares, drop=active, coverage=total(r["coverage"] for r in panels),
                best_fixed=fixed, fixed=totals[fixed], separate=adapt,
                profitable=sum(row[-1] > 0 for row in totals), negative=sum(row[-1] < 0 for row in totals))
