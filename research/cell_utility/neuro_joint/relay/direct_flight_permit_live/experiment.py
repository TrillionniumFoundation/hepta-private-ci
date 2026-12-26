"""Separate per-peer public tasks before running the real streams."""
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check,digest,fingerprint
from ..direct_flight_delay.route import SEEDS,assignment
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_purchase.buy import buy
from ..direct_flight_retry.policy import path,PRIMARY
from ..direct_flight_visibility.view import Retained,Trace,INF,minimum
from ..direct_flight_deadline.retire import calendar
from ..direct_flight_finalize.address import targets
from .workers import launch
from .audit import MODES,verify


from ..direct_flight_desk_live.experiment import prepare
from .audit import RESERVE


def perform(src,reverse,clocks,retry,purchase,mesh,prior,desk,observed,history):
    t = tick()
    retained = Retained(src,clocks.setdefault("replay",{}))
    results = []
    dates = calendar(src.roster,src.world.held)
    for i,seed in enumerate(SEEDS):
        start = tick()
        tasks,batches = inputs(src,seed)
        orders,_ = assignment(seed)
        tables = targets(tasks,orders,src.roster)
        recorder = Trace(src)
        raw,_,_ = path(recorder,batches,4,PRIMARY,reverse,recorder.trigger)
        first,paid = buy(src,recorder.events,10,"first")
        check(raw==retry["panels"]["4"][i][PRIMARY],"same routing")
        check(first==purchase["panels"][i]["prices"]["10"]["first"],"same purchases")
        events = prior["panels"][i]["events"]
        tape = prepare(retained,recorder,paid,dates,tables,events)
        basis = desk["panels"][i]["methods"]["matched"]
        states = mesh["panels"][i]["gate"]["states"]
        clocks.setdefault("build",[]).append(elapsed(start))
        methods = {}
        for mode in (MODES[::-1] if reverse else MODES):
            tape[0].credit = RESERVE[mode]
            rows,times = launch(tape,mode,reverse)
            records = observed["panels"][i]["methods"]["matched"]["rows"]
            result = verify(rows,mode,events,basis,states,records)
            ref = history["panels"][i]["methods"]["full"]
            check(result["sales"]==ref["sales"],"previous sales")
            if mode=="full":
                check(all(result[k]==ref[k] for k in ("total","support","prices","fixed","record")),
                      "live control")
            methods[mode] = result
            clocks.setdefault(mode,[]).append(times)
        check(len({digest(v["sales"]) for v in methods.values()})==1,"same grants")
        if i==0:
            faults = {}
            if any(q[1]==6 for q in records):
                for fault in ("abort","interrupt"):
                    tape[0].credit = RESERVE[fault]
                    reject,clock = launch(tape,fault,reverse)
                    clocks[fault] = clock
                    faults[fault] = reject
        results.append(dict(seed=seed,methods=methods))
    check(fingerprint(retained.tool)==src.expected and len(retained.cache)==mesh["replay_calls"]
          and retained.scans==mesh["replay_scans"],"same observed legs")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results,faults=faults)
