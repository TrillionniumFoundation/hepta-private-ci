from math import prod

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest
from ..direct_flight_arrival.rollout import ORDERS, reorder
from ..direct_flight_bound.experiment import data, measures
from ..direct_flight_bound.interval import packed, scalar, witness
from ..direct_flight_delay.route import SEEDS, assignment
from ..direct_flight_stream.state import DAYS, schedule
from .solver import solve, check_path
from .persistent import realize

FIELDS = ("witness", "lower", "upper", "withheld", "first_round", "read_records", "peak_states",
          "transitions", "optimal_paths", "minimum_paths", "truncated")


def evaluate(src, case, j, orders, reverse):
    state, rows, scripts = src.initial, [], []
    persistent = {"global": [0], "per_peer": [0]*len(SEEDS), "local": [0]*len(SEEDS)}
    check(j == case["order"], "order")
    for idx, date in enumerate(DAYS):
        qs = reorder(schedule(src.world.held, date), j, date)
        day = data(src, qs)
        cert = packed(day, state, state)
        check(cert == scalar(day, state, state) and cert.low == cert.high, "forced terminal")
        immediate, end = witness(day, state, cert)
        values = measures(day, cert, immediate)
        check(values == case["days"][idx], "previous interval")
        baseline, upper = values[8:10]
        opt, peak, work = solve(day, state, reverse)
        if opt is None:
            rows.append([baseline, baseline, upper, None, None, None, peak, work, None, None, True])
            persistent = {k: [None]*len(v) for k, v in persistent.items()}
            state = end
            continue
        check(baseline <= opt.reward <= upper, "payoff interval")
        reads, first = check_path(day, state, opt, cert)
        rows.append([baseline, opt.reward, opt.reward, opt.withheld, first, reads,
                     peak, work, opt.count, opt.secondary_count, False])
        for mode, records in persistent.items():
            for i, total in enumerate(records):
                if total is None:
                    continue
                n = realize(day, state, opt.path, orders[i][idx],
                            broadcast=mode == "global", local=mode == "local")
                records[i] = None if n is None else total+n
        scripts.append([date, opt.path.hex(), opt.reward, state, end])
        state = end
    columns = dict(zip(FIELDS, zip(*rows, strict=True), strict=True))
    truncated = any(columns["truncated"])
    def joint(k):
        return None if truncated else prod(columns[k])
    return dict(order=j, days=rows, witness=sum(columns["witness"]), old_upper=case["totals"]["upper"],
                lower=sum(columns["lower"]), upper=sum(columns["upper"]),
                withheld=None if truncated else sum(columns["withheld"]),
                truncated=truncated, optimal_paths=joint("optimal_paths"), minimum_paths=joint("minimum_paths"),
                transitions=sum(columns["transitions"]), peak_states=max(columns["peak_states"]),
                path_digest=digest(scripts), records=persistent)


def perform(src, previous, times, reverse):
    t = tick()
    orders = [assignment(s)[0] for s in SEEDS]
    profiles = [evaluate(src, case, j, orders, reverse)
                for j, case in zip(ORDERS, previous["panels"], strict=True)]
    times["solve_verify"] = elapsed(t)
    return dict(fields=list(FIELDS), seeds=list(SEEDS), profiles=profiles)
