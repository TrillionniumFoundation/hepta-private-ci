"""Use only prior paid replay outcomes. Separate public records before choosing peers."""
from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, fingerprint
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_retry.policy import path, PRIMARY
from ..direct_flight_purchase.buy import buy
from ..direct_flight_visibility.view import Retained, Trace
from ..direct_flight_visibility.experiment import buy_witness
from ..direct_flight_evidence.experiment import freeze
from ..direct_flight_offer.value import ORDERS
from .verify import separate, audit, METHODS

SIGNS = ("positive", "zero", "negative", "unresolved")


def perform(src, reverse, clocks, retry, purchase, prior, previous, evidence):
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
        actual, notices, basic, respond = separate(frames, notices)
        clocks.setdefault("separation", []).append(elapsed(h))
        guide = evidence["panels"][i]
        check(basic == guide["costs"][0], "same buyer notices")
        result = audit(actual, notices, respond, previous["panels"][i], guide, reverse, clocks)
        result.update(basic=basic, before=guide["before"])
        results.append(result)
    check(fingerprint(retained.tool) == src.expected and len(retained.cache) == prior["replay_calls"]
          and retained.scans == prior["replay_scans"], "same paid observations")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results, signs=SIGNS, scale=ORDERS,
                replay_calls=len(retained.cache), replay_scans=retained.scans)


def summarize(panels):
    def report(labels):
        return [[sender.count(k) for k in SIGNS] for sender in zip(*labels, strict=True)]

    old = sum(p["before"] for p in panels)
    basic = sum(p["basic"] for p in panels)
    full = sum(p["full"] for p in panels)
    out = dict(panels=len(panels), before=old, basic=basic, full=full, charged_full=old-basic-full,
               truth=report([p["signs"] for p in panels]))
    for name in METHODS:
        data = [p["methods"][name] for p in panels]
        stages = [p["stages"] for p in data]
        charge = sum(s[-1]["charge"] for s in stages)
        batches = [len(p["order"]) for p in data]
        out[name] = dict(initial=report([s[0]["signs"] for s in stages]),
                         third=report([s[min(3, len(s)-1)]["signs"] for s in stages]),
                         end=report([s[-1]["signs"] for s in stages]),
                         early=sum(x < 7 for x in batches), count=sum(batches), charge=charge,
                         charged=old-basic-charge, savings=full-charge,
                         positive=sum(p["before"] > p["basic"]+s[-1]["charge"]
                                      for p, s in zip(panels, stages, strict=True)),
                         per_sender=[sum(i in p["order"] for p in data) for i in range(1, 8)])
    return out
