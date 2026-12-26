"""One round trip per deployment, using prices previously paid for."""
from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, fingerprint
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_retry.policy import path, PRIMARY
from ..direct_flight_purchase.buy import buy
from ..direct_flight_visibility.view import Retained, Trace
from ..direct_flight_visibility.experiment import buy_witness
from ..direct_flight_offer.experiment import freeze, total
from ..direct_flight_closed.formula import direct
from .adapter import prepare, allocate, python, Native
from .timing import BACKENDS, measure


def perform(src, reverse, clocks, retry, purchase, prior, previous, calls, closed):
    start = tick()
    kernels = {k: Native(calls, k) for k in BACKENDS}
    clocks["buffers"] = elapsed(start)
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
        h = tick()
        prepared = prepare(events, tape)
        old = direct(events, tape)
        check(prepared.stats == old.stats == closed["panels"][i]["stats"], "same event reduction")
        check(prepared.terms == old.terms and prepared.tails == old.tails, "same input coefficients")
        check(allocate(prepared, python) == old.shares == closed["panels"][i]["shares"], "host reference")
        check(old.collapsed() == [v[:3] for v in frozen["shares"]], "same signed allocation")
        for s, row in enumerate(frozen["values"]):
            check(prepared.value(s) == [*row[:3], row[-1]], "stored coalition values")
        clocks.setdefault("verify", []).append(elapsed(h))
        clocks.setdefault("samples", []).append(measure(events, tape, prepared, old.shares, calls,
                                                      kernels, reverse, i))
        n = len(prepared.terms)
        results.append([n, n*16, n*64, len(prepared.tails)])
    check(fingerprint(retained.tool) == src.expected and len(retained.cache) == prior["replay_calls"]
          and retained.scans == prior["replay_scans"], "identical paid legs")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results, fields=["pairs", "input_bytes", "output_bytes", "tails"],
                replay_calls=len(retained.cache), replay_scans=retained.scans)


def summarize(panels):
    return dict(counts=total(panels), sizes=[p[0] for p in panels])
