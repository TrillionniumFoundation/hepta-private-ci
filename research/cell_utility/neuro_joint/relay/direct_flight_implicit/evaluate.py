"""Paired offline evaluator used only after every causal schedule is frozen."""
from fractions import Fraction
from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_oracle.experiment import CALLS, GROUPS, placement
from ..direct_flight_oracle.graph import UNIT
from ..direct_flight_period.policy import ORDER
from ..direct_flight_period.rollout import deploy
from ..direct_flight_stream.state import DAYS
from .rule import NAMES, SHAMS, permutations
from .selection import inputs

CONTROL = ("private", "k1", "k2", "k4", "k8", "own_live", "verified_live")
BASE = CALLS*1000+COMMON
FIELDS = ("cheap", "wire", "net", "harm", "raw_harm", "worst_group_640000")
DIFF = ("actions", "success_flags", "cheap_delta", "wire_delta", "end_bit_delta")


def audit(src, seed, reverse, prior):
    tasks, batches = inputs(src, seed)
    supply = [sum(max(src.truth[q]) for q in qs) for qs in tasks]
    graph, private = placement(src, tasks, seed, supply, reverse)
    check(graph.facts() == prior["graph"] and graph.facts()["nodes"] == [1]*(1+len(DAYS))
          and graph.omitted == 0, "permutation requires one reachable state")
    evidence = [[(x, [(k, a.end, a.wire, a.trace, a.wins) for k, a in layer[x].items()])
                 for x in sorted(layer)] for layer in graph.layers]
    check(digest(evidence) == prior["transition_digest"], "previous graph")
    layers, contrasts = [], []
    for d, layer in enumerate(graph.layers):
        x, arcs = next(iter(layer.items()))
        labels, actions = {}, {}
        for k in ORDER:
            result = deploy(src, (x,)*8, batches[d], k, reverse)
            check(result.trace == arcs[k].trace and result.end == (arcs[k].end,)*8,
                  "replayed actions")
            actions[k] = result.actions
            labels[k] = [src.truth[q][arm] for q, arm in zip(tasks[d], actions[k], strict=True)]
        daily = []
        for k in ORDER:
            changes = sum(a != b for a, b in zip(actions[k], actions[1], strict=True))
            outcomes = sum(a != b for a, b in zip(labels[k], labels[1], strict=True))
            dwin = sum(labels[k])-sum(labels[1])
            dwire = arcs[k].wire-arcs[1].wire
            bits = (arcs[k].end ^ arcs[1].end).bit_count()
            check(not bits and abs(dwin) <= outcomes <= changes, "boundary and outcomes")
            daily.append([changes, outcomes, dwin, dwire, bits])
        contrasts.append(daily)
        layers.append(arcs)
    return layers, private, contrasts


def describe(row, layers, baseline, src):
    edges = [layer[k] for layer, k in zip(layers, row["periods"], strict=True)]
    current = src.initial
    changes = []
    for edge in edges:
        changes.append((current ^ edge.end).bit_count())
        current = edge.end
    wire = COMMON+sum(a.wire for a in edges)
    check(row["changes"] == changes and row["trace"] == digest([e.trace for e in edges])
          and row["wire"] == wire and row["scans"] == src.setup["scans"]+sum(a.scans for a in edges)
          and row["feasible"] == sum(a.feasible for a in edges), "observed deployment")
    wins = [sum(g) for g in zip(*(a.wins for a in edges), strict=True)]
    delta = [u-v for u, v in zip(wins, baseline, strict=True)]
    margins = [GROUPS*UNIT*v-wire+COMMON for v in delta]
    return [sum(wins), wire, sum(wins)*UNIT-CALLS*1000-wire,
            sum(v < 0 for v in margins), sum(v < 0 for v in delta), min(margins)]


def evaluate(src, selected, previous, oracle, reverse, times):
    start = tick()
    rows, ratios = [], []
    for seed, observed, old, bound in zip(SEEDS, selected["panels"], previous["assignments"],
                                          oracle["rows"], strict=True):
        check(bound["seed"] == seed, "assignment order")
        layers, private, contrasts = audit(src, seed, reverse, bound)
        baseline = [sum(g) for g in zip(*(a.wins for a in private), strict=True)]
        policies = {name: describe(observed[name], layers, baseline, src) for name in NAMES}
        controls = {name: old[name][previous["columns"].index("net")] for name in CONTROL}
        check(sum(baseline)*UNIT-BASE == controls["private"], "private")
        values = [{k: a.value(1) for k, a in layer.items()} for layer in layers]
        ceiling = sum(max(v.values()) for v in values)-BASE
        check(ceiling == bound["rates"][oracle["rates"].index(1)]["net"], "oracle")
        for k in ORDER:
            check(sum(v[k] for v in values)-BASE == old["k"+str(k)][previous["columns"].index("net")],
                  "fixed")
        diagnostic = permutations(values, observed["primary"]["periods"])
        diagnostic["minimum"] -= BASE
        diagnostic["maximum"] -= BASE
        diagnostic["numerator"] -= BASE*diagnostic["count"]
        primary = policies["primary"][FIELDS.index("net")]
        check(diagnostic["minimum"] <= primary <= diagnostic["maximum"] <= ceiling, "range")
        means = {name: row[FIELDS.index("net")] for name, row in policies.items() if name not in SHAMS}
        means.update(controls)
        means["hindsight"] = ceiling
        means["sham"] = Fraction(sum(policies[s][2] for s in SHAMS), len(SHAMS))
        means["same_frequency"] = Fraction(diagnostic["numerator"], diagnostic["count"])
        rows.append(dict(seed=seed, policies=policies, controls=controls, oracle=ceiling,
                         orders=diagnostic, daily=contrasts))
        ratios.append({k: primary-v for k, v in means.items()})
    summary = {}
    for key in ratios[0]:
        values = [v[key] for v in ratios[1:]]
        summary[key] = dict(original=float(ratios[0][key]), mean=float(sum(values)/len(values)),
                            minimum=float(min(values)), maximum=float(max(values)),
                            wins=sum(x > 0 for x in values), ties=sum(x == 0 for x in values))
    passed = all(sum(row[key] for row in ratios[1:]) > 0
                 for key in ("k4", "verified_live", "own_live", "sham", "same_frequency"))
    times["score"] = elapsed(start)
    return dict(rows=rows, fields=list(FIELDS), diff=list(DIFF), order=list(ORDER),
                margins=summary, passed=passed and summary["private"]["minimum"] >= 0)
