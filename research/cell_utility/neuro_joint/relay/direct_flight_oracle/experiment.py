from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON
from ..direct_flight_delay.route import SEEDS, assignment
from ..direct_flight_period.policy import NAMES, ORDER
from ..direct_flight_period.rollout import deploy, round_schedule
from ..direct_flight_stream.state import DAYS, schedule
from .graph import Arc, UNIT, build, solve

RATES = (0, 1, 10)
GROUPS = 64
CALLS = 4860
COMMAND = 12*7*6


def placement(src, tasks, seed, supply, reverse):
    orders, _ = assignment(seed)
    batches = [round_schedule(qs, order, src.roster) for qs, order in zip(tasks, orders, strict=True)]

    def simulate(d, x, k):
        out = deploy(src, (x,)*8 if k else x, batches[d], k, reverse)
        groups = [0]*GROUPS
        for q, arm in zip(tasks[d], out.actions, strict=True):
            groups[src.roster[q.origin, q.dest]//2] += src.truth[q][arm]
        if k:
            check(len(set(out.end)) == 1 and 0 <= out.end[0] < 2**384, "global terminal")
        return Arc(out.end[0] if k else out.end, out.wire, tuple(groups), out.count,
                   out.scans, out.trace)

    graph = build(src.initial, supply, ORDER, simulate, reverse)
    private, current = [], (src.initial,)*8
    for d in range(len(tasks)):
        a = simulate(d, current, 0)
        private.append(a)
        current = a.end
    return graph, private


def replay(graph, private, observed, exact, setup_scans):
    checked, omitted = [], []
    for name in NAMES:
        saved, scored = observed[name], exact[name]
        if name == "private":
            edges = private
        else:
            check(len(saved["periods"]) == len(graph.layers), "recorded horizon")
            x, edges = graph.initial, []
            for layer, k in zip(graph.layers, saved["periods"], strict=True):
                if x not in layer:
                    break
                edge = layer[x][k]
                edges.append(edge)
                x = edge.end
            if len(edges) != len(graph.layers):
                check(graph.omitted, "unexpected pruning")
                omitted.append(name)
                continue
        check(sum(a.wire for a in edges)+COMMON == saved["wire"]
              and sum(a.feasible for a in edges) == saved["feasible"]
              and sum(a.scans for a in edges)+setup_scans == saved["scans"]
              and sum(sum(a.wins) for a in edges) == scored["cheap"]
              and saved["control"]+saved["telemetry"]+saved["wire"] == saved["all_bytes"]
              and saved["calls"] == CALLS+saved["extra"]
              and scored["net"] == UNIT*scored["cheap"]-1000*saved["calls"]-saved["all_bytes"],
              "recorded path "+name)
        checked.append(name)
    return dict(checked=len(checked), pruned=omitted)


def summarize(graph, private, rate, recorded, scored):
    winner, upper = solve(graph, rate)

    def paid(name):
        return UNIT*scored[name]["cheap"]-1000*recorded[name]["calls"]-rate*recorded[name]["all_bytes"]

    best = max(ORDER, key=lambda k: paid(f"k{k}"))
    control = paid(f"k{best}")
    charge = CALLS*1000+rate*COMMON
    net = winner.value-charge
    gap = net-control
    after = gap-rate*COMMAND
    verifier = recorded["verified_live"]
    signal = 1000*verifier["extra"]+rate*(verifier["telemetry"]+verifier["control"])
    check(verifier["control"] == COMMAND and upper-charge >= control, "price or bound")
    baseline = [sum(group) for group in zip(*(a.wins for a in private), strict=True)]
    deltas = [w-b for w, b in zip(winner.wins, baseline, strict=True)]
    net_deltas = [GROUPS*UNIT*v-rate*winner.wire for v in deltas]
    lo = [x-GROUPS*UNIT*b for x, b in zip(winner.low, baseline, strict=True)]
    hi = [x-GROUPS*UNIT*b for x, b in zip(winner.high, baseline, strict=True)]
    check(all(l <= z <= h for l, z, h in zip(lo, net_deltas, hi, strict=True))
          and sum(net_deltas) == GROUPS*(net-paid("private")), "group conservation")
    return dict(path=list(winner.path), ties=winner.count, cheap=sum(winner.wins), wire=winner.wire+COMMON,
                net=net, upper=upper-charge, fixed_period=best, fixed_net=control, gap=gap,
                gain_private=net-paid("private"), gain_k1=net-paid("k1"), gain_k4=net-paid("k4"),
                gain_verified=net-paid("verified_live"), verified_net=paid("verified_live"),
                extra_after_commands=after, strict_call_budget=(after-1)//1000 if after > 0 else -1,
                actual_signal_fee=signal, gap_less_signal=gap-signal, raw_gain=sum(deltas),
                raw_harm=sum(d < 0 for d in deltas), raw_worst=min(deltas),
                harm=sum(d < 0 for d in net_deltas), worst_640000=min(net_deltas),
                harm_min_bound=sum(d < 0 for d in hi), harm_max_bound=sum(d < 0 for d in lo),
                group_digest=digest([deltas, net_deltas, lo, hi]))


def perform(src, reverse, times, selected, report):
    tasks = [schedule(src.world.held, day) for day in DAYS]
    supply = [sum(max(src.truth[q]) for q in qs) for qs in tasks]
    check(selected["seeds"] == list(SEEDS), "seeds")
    rows = []
    for seed, orig, scores in zip(SEEDS, selected["policies"], report["assignments"], strict=True):
        recorded = {k: dict(zip(selected["columns"], row, strict=True)) for k, row in orig.items()}
        exact = {k: dict(zip(report["columns"], row, strict=True)) for k, row in scores.items()}
        t = tick()
        graph, private = placement(src, tasks, seed, supply, reverse)
        times.setdefault("deployment_graph", []).append(elapsed(t))
        t = tick()
        checks = replay(graph, private, recorded, exact, src.setup["scans"])
        metrics = [summarize(graph, private, rate, recorded, exact) for rate in RATES]
        evidence = [[(x, [(k, a.end, a.wire, a.trace, a.wins) for k, a in layer[x].items()])
                     for x in sorted(layer)] for layer in graph.layers]
        rows.append(dict(seed=seed, graph=graph.facts(), replay=checks, rates=metrics,
                         transition_digest=digest(evidence)))
        times.setdefault("solve_check", []).append(elapsed(t))
    return dict(rows=rows, supply=supply, rates=list(RATES), common=COMMON, calls=CALLS)
