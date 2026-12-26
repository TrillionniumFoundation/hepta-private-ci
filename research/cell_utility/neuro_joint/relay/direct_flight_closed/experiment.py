"""Prior paid legs only. No independent paired inventory table."""
from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, fingerprint
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_retry.policy import path, PRIMARY
from ..direct_flight_purchase.buy import buy
from ..direct_flight_visibility.view import Retained, Trace
from ..direct_flight_visibility.experiment import buy_witness
from math import factorial

from ..direct_flight_offer.value import ALL, coverage, delivery, choose
from ..direct_flight_offer.experiment import freeze, total
from .formula import direct, METRICS, BITS, share
from .kernel import Native


def enumerate_subsets(events, tape, reverse):
    """Same three outputs. Do not time the old scans, waits, best-subset or drop tests."""
    check(len(choose(events, ALL)) == len(events), "unobserved replacement risk")
    groups = coverage(events)
    table = [(sum(bool(m & s) for m in groups), *delivery(tape, s, reverse)) for s in range(256)]
    shares = []
    for flag in BITS:
        g = u = d = 0
        for s in range(256):
            if not s & flag:
                v, w = table[s], table[s | flag]
                n = s.bit_count()
                weight = factorial(n)*factorial(7-n)
                g += (w[0]-v[0])*weight
                u += (w[1]-v[1])*weight
                d += (w[2]-v[2])*weight
        shares.append([g, u, d])
    return shares


def measure(events, tape, clocks, reverse, i, calls, frozen):
    kernels = dict(python=share, hia=Native(calls["hia"]), c=Native(calls["c"]))
    names = list(kernels)+["subsets"]
    cut = i % len(names)
    names = names[cut:]+names[:cut]
    answers = {}
    for method in (reversed(names) if reverse else names):
        t = tick()
        if method == "subsets":
            answers[method] = enumerate_subsets(events, tape, reverse)
        else:
            result = direct(events, tape, kernels[method])
            answers[method] = result.shares
        clocks.setdefault(method, []).append(elapsed(t))
    t = tick()
    check(all(s == answers["subsets"] for s in answers.values()), "independent direction totals")
    check(result.collapsed() == [r[:3] for r in frozen["shares"]], "stored signed shares")
    check(len(frozen["values"]) == 256, "subsets")
    for s, row in enumerate(frozen["values"]):
        check(result.value(s) == [*row[:3], row[-1]], "stored subset bytes and gain")
    clocks.setdefault("independent_reconstruction", []).append(elapsed(t))
    return dict(stats=result.stats, shares=result.shares, full=result.value(ALL))


def perform(src, reverse, clocks, retry, purchase, prior, previous, calls):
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
        results.append(measure(events, tape, clocks, reverse, i, calls, frozen))
    check(fingerprint(retained.tool) == src.expected and len(retained.cache) == prior["replay_calls"]
          and retained.scans == prior["replay_scans"], "identical paid legs")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results, fields=list(METRICS), columns=["hits_n", "up_n", "down_n"],
                replay_calls=len(retained.cache), replay_scans=retained.scans)


def summarize(panels):
    return dict(stats=total(p["stats"] for p in panels), full=total(p["full"] for p in panels),
                shares=[total(p["shares"][i] for p in panels) for i in range(8)])
