from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check,fingerprint
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_purchase.buy import buy
from ..direct_flight_retry.policy import path,PRIMARY
from ..direct_flight_visibility.view import Retained,Trace
from ..direct_flight_mesh.model import METHODS
from ..direct_flight_early.experiment import prepare
from .replay import trial
from .search import STATS


def perform(src,reverse,clocks,retry,purchase,prior,mesh):
    t = tick()
    retained = Retained(src,clocks.setdefault("replay",{}))
    cases = []
    for i,seed in enumerate(SEEDS):
        _,batches = inputs(src,seed)
        recorder = Trace(src)
        raw,_,_ = path(recorder,batches,4,PRIMARY,reverse,recorder.trigger)
        check(raw==retry["panels"]["4"][i][PRIMARY],"support decisions")
        first,paid = buy(src,recorder.events,10,"first")
        check(first==purchase["panels"][i]["prices"]["10"]["first"],"purchases")
        waiting = recorder.waiting | {e.batch for e,p in zip(recorder.events,paid,strict=True) if p is not None}
        h = tick()
        work = prepare(recorder,paid,retained,prior["panels"][i],waiting)
        clocks.setdefault("prepare",[]).append(elapsed(h))
        results = {}
        for key in (reversed(METHODS) if reverse else METHODS):
            results[key] = trial(work,key,reverse,mesh["panels"][i][key],clocks.setdefault("timings",{}))
        cases.append(results)
    check(fingerprint(retained.tool)==src.expected and len(retained.cache)==prior["replay_calls"]
          and retained.scans==prior["replay_scans"],"old paid record")
    clocks["rollout"] = elapsed(t)
    return dict(panels=cases,fields=list(STATS))
