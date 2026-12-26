from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest
from ..direct_flight_arrival.rollout import ORDERS, reorder
from ..direct_flight_stream.state import DAYS, schedule
from .interval import Day, Event, scalar, packed, witness

FIELDS = ("unserviceable", "stale_positive", "stale_negative", "transfer_cheaper",
          "empty_forced", "empty_selected", "witness_gain_after_empty_retry",
          "exact_support", "witness", "upper", "flexible", "end_uncertain", "guaranteed_bits")


def data(src, qs):
    resolved = {}
    events = []
    for q in qs:
        i = src.roster[q.origin, q.dest]
        d, t = [src.selected(q, action) for action in (0, 1)]
        check(list(d.facts) == [i] and d.facts[i] & 8, "direct complete")
        val = d.facts[i] & 7
        check(resolved.setdefault(i, val) == val, "profile agreement")
        check(bool((val >> q.profile) & 1) == (d.price is not None), "direct availability")
        check(all(0 < v < 8 for v in t.facts.values()), "positive transfer")
        transfer = sum(v << (3*j) for j, v in t.facts.items())
        event = Event(3*i+q.profile, (7 << (3*i), transfer), tuple(src.truth[q]),
                      (d.price is not None, t.price is not None))
        events.append(event)
    check(len(resolved) == 128 and sorted(e.slot for e in events) == list(range(384)),
          "complete roster")
    target = sum(v << (3*j) for j, v in resolved.items())
    check(all(not e.coverage[1] & ~target for e in events), "direct and transfer consistency")
    return Day(target, tuple(tuple(events[i:i+8]) for i in range(0, 384, 8)), 384)


def measures(day, cert, played):
    stats = dict.fromkeys(FIELDS, 0)
    stats["end_uncertain"] = (cert.low ^ cert.high).bit_count()
    stats["guaranteed_bits"] = cert.guaranteed.bit_count()
    events = [e for batch in day.rounds for e in batch]
    for e, actions, selected in zip(events, cert.actions, played, strict=True):
        supported = bool(day.target & (1 << e.slot))
        upper = max(e.success[a] for a in (0, 1) if actions & (1 << a))
        found = e.success[selected]
        empty = not e.feasible[selected]
        serviceable = max(e.success)
        check(found <= upper <= serviceable and serviceable == any(e.feasible), "query reward")
        stats["upper"] += upper
        stats["witness"] += found
        stats["exact_support"] += e.success[int(not supported)]
        stats["empty_selected"] += empty
        stats["witness_gain_after_empty_retry"] += empty and serviceable
        stats["flexible"] += actions == 3
        if not serviceable:
            stats["unserviceable"] += 1
        elif not upper:
            check(actions != 3, "forced miss")
            if selected == 0:
                reason = "transfer_cheaper" if supported else "stale_positive"
            else:
                check(supported, "stale transfer")
                reason = "stale_negative"
            stats[reason] += 1
            stats["empty_forced"] += empty
    check(sum(stats[key] for key in FIELDS[:4])+stats["upper"] == len(events), "classification")
    return [stats[k] for k in FIELDS]


def panel(src, j, reference):
    low = high = start = src.initial
    proof, stats = [], []
    for date in DAYS:
        qs = reorder(schedule(src.world.held, date), j, date)
        day = data(src, qs)
        bound = packed(day, low, high)
        check(bound == scalar(day, low, high), "independent checker")
        actions, start = witness(day, start, bound)
        low, high = bound.low, bound.high
        stats.append(measures(day, bound, actions))
        proof.append([date, day.target, bound.actions.hex(), low, high,
                      bound.possible, bound.guaranteed, actions.hex(), start])
    totals = dict(zip(FIELDS, map(sum, zip(*stats, strict=True)), strict=True))
    check(reference is None or all(totals["witness"] == v for v in reference), "K=1 replay")
    return dict(order=j, proof=digest(proof), totals=totals, days=stats,
                gap=totals["upper"]-totals["witness"], checks=len(reference) if reference else 0)


def perform(src, earlier, exchange, times):
    t = tick()
    panels = []
    for i, j in enumerate(ORDERS):
        if exchange:
            ref = [v["k1"][0] for v in earlier["rows"]] if j == -1 else None
        else:
            ref = [v["k1"][0] for v in earlier["rows"][i]]
        panels.append(panel(src, j, ref))
    times["checks"] = elapsed(t)
    return dict(fields=list(FIELDS), panels=panels)
