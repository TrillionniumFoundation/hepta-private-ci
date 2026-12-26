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
from .audit import RESERVE,COMMON_CASES


def perform(src,reverse,clocks,retry,purchase,mesh,prior,desk,observed,history,all_cases):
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
        policies = MODES if all_cases or i==0 else COMMON_CASES
        for mode in (policies[::-1] if reverse else policies):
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
        for mode in policies:
            active = methods[mode]
            base = methods["full"]
            check(active["fixed"]==base["fixed"] and active["support"]==base["support"],"unchanged service")
        check(methods["single"]["cash"]==methods["separate"]["cash"],"funding")
        check(methods["single"]["total"][0]==methods["separate"]["total"][0] and
              methods["single"]["total"][1]+2==methods["separate"]["total"][1],"writes")
        if "piece" in methods:
            check(methods["piece"]["cash"]==methods["together"]["cash"] and
                  methods["split"]["cash"]==methods["split_drop"]["cash"],"logical recovery")
        results.append(dict(seed=seed,methods=methods))
    check(fingerprint(retained.tool)==src.expected and len(retained.cache)==mesh["replay_calls"]
          and retained.scans==mesh["replay_scans"],"same observed legs")
    clocks["rollout"] = elapsed(t)
    return dict(panels=results)
