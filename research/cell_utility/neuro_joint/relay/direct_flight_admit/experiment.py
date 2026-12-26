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
from ..direct_flight_stop.verify import separate
from ..direct_flight_grant.grant import visible, FEES
from ..direct_flight_grant.experiment import measured
from ..direct_flight_float.ledger import TIMES
from .admission import CAPS, HOLD, REWARD, POLICIES, FIELDS
from .study import deployment, compact, STRESS


def perform(src, reverse, clocks, retry, purchase, prior, stop, capital, reference):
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
        submitted, buyer, basic, _ = separate(frames, notices)
        check(basic == stop["panels"][i]["basic"], "buyer notices")
        days = visible(submitted, buyer)
        outcomes = measured(recorder, src, days)
        clocks.setdefault("observations", []).append(elapsed(h))
        h = tick()
        check(all(outcomes.values()), "paid replay anchor")
        result = compact(deployment(submitted, days, reference["panels"][i], capital["panels"][i], reverse))
        clocks.setdefault("admissions_and_oracles", []).append(elapsed(h))
        results.append(result)
    check(fingerprint(retained.tool) == src.expected and len(retained.cache) == prior["replay_calls"]
          and retained.scans == prior["replay_scans"], "same paid observations")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results, fees=list(FEES), times=list(TIMES), caps=list(CAPS), hold=HOLD,
                reward=REWARD, policies=list(POLICIES), fields=list(FIELDS), stress=list(STRESS),
                replay_calls=len(retained.cache), replay_scans=retained.scans)
