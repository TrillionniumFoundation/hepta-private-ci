from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, digest
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_purchase.buy import buy
from ..direct_flight_retry.policy import path, PRIMARY, FIELDS as BASE
from .decision import Both, RULES, FIELDS, MISSED, audit, consider
from .history import historical


def perform(src, reverse, times, retry, purchases, scores=None):
    tables, meta = historical(src, reverse, times.setdefault("historical", {}))
    t = tick()
    panels, verification = [], []
    for i, seed in enumerate(SEEDS):
        _, batches = inputs(src, seed)
        recorder = Both(src)
        raw, _, _ = path(recorder, batches, 4, PRIMARY, reverse, recorder.trigger)
        check(raw == retry["panels"]["4"][i][PRIMARY], "base trajectory")
        base = dict(zip(BASE, raw, strict=True))
        first, paid = buy(src, recorder.events, 10, "first")
        old = purchases["panels"][i]
        check(first == old["prices"]["10"]["first"] and base["path"] == old["base_path"],
              "first purchase path")
        waiting = recorder.waiting | {e.batch for e, got in zip(recorder.events, paid, strict=True)
                                     if got is not None}
        check(len(waiting) == base["rounds"]+first[2], "existing delay")
        events = recorder.direct
        check(len({e.q for e in events}) == len(events) and
              not {e.q for e in events}.intersection(e.q for e in recorder.events), "separate events")
        if scores is not None:
            previous = scores["placements"][i]
            wins = {e.q for e in events if not src.truth[e.q][0]}
            check(len(wins) == previous["outside_feasible_direct"], "all direct losses")
            attainable = len({e.allowance for e in events if e.q in wins})
            record = dict(baseline=previous["base"]+first[1], cap_best=attainable,
                          available=len(wins), missed={})
            verification.append(record)
        row = dict(eligible=len(events), event_path=digest([[e.batch, e.cell, vars(e.q), e.primary]
                                                            for e in events]),
                   fallback=base["extra"], direct_price=first[0], direct_gains=first[1],
                   base_calls=base["calls"]+first[0], base_wire=base["wire"],
                   base_scans=base["first_scans"]+base["extra_scans"]+first[4],
                   base_rounds=len(waiting), policies={})
        for rule in RULES:
            wire = meta["wire"] if rule == "pooled" else 0
            result, trace, why = consider(src, events, rule, tables, waiting, wire)
            if scores is not None:
                record["missed"][rule] = audit(events, trace, why, wins, result)
                check(rule == "all" or result[1] <= attainable, "hindsight bound")
            row["policies"][rule] = result
        panels.append(row)
    times["calendar"] = elapsed(t)
    data = dict(fields=list(FIELDS), seeds=list(SEEDS), panels=panels, meta=meta)
    return data, verification


def summarize(observed, records):
    totals = {}
    for rule in RULES:
        rows = [panel["policies"][rule] for panel in observed["panels"]]
        sums = {k: sum(row[i] for row in rows[1:]) for i, k in enumerate(FIELDS[:-1])}
        h, c, b = sums["gains"], sums["queries"], sums["wire"]
        n = 10000*h-1000*c
        net = [row[9] for row in rows[1:]]
        check(sums["margin"] == n-b and len(net) == 16, "mean accounting")
        misses = [sum(x) for x in zip(*(v["missed"][rule] for v in records[1:]), strict=True)]
        totals[rule] = dict(sums=sums, original=rows[0][9], missed=misses,
                            fees=[10000*h-100*p*c-b for p in (5, 10, 20)],
                            least_reuse=b//n+1 if n > 0 else None,
                            worst=min(net), best=max(net), wins=sum(v > 0 for v in net))
    principal = totals["local"]
    passed = (principal["sums"]["margin"] > max(0, totals["first"]["sums"]["margin"])
              and principal["wins"] >= 12 and principal["worst"] >= 0)
    return dict(passed=passed, placements=records, totals=totals, missed=list(MISSED))
