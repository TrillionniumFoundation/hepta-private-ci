"""Finite-horizon schedule graph, prefix bounds and independent Bellman pass."""
from collections import defaultdict
from dataclasses import dataclass
from ..direct_flight.simulator import check

UNIT = 10000
FLOOR = 70


@dataclass(frozen=True, slots=True)
class Arc:
    end: int
    wire: int
    wins: tuple
    feasible: int = 0
    scans: int = 0
    trace: str = ""

    def value(self, rate):
        return UNIT*sum(self.wins)-rate*self.wire


@dataclass(slots=True)
class Graph:
    initial: int
    layers: list
    terminal: dict
    supply: tuple
    pruned: list
    omitted: int
    total: int
    width: int
    limit: int

    def facts(self):
        steps = [sum(map(len, row.values())) for row in self.layers]
        return dict(nodes=[len(row) for row in self.layers]+[len(self.terminal)],
                    transitions=steps, transitions_total=sum(steps), cap=self.limit,
                    width=self.width, omitted_paths=self.omitted, cut_prefixes=self.pruned,
                    retained_paths=sum(self.terminal.values()), all_paths=self.total,
                    exact=not self.omitted)


def build(initial, supply, options, simulate, reverse, width=64, limit=4096):
    depth, size = len(supply), len(options)
    check(depth and width > 0 and size > 0 and size == len(set(options))
          and depth*size <= limit, "minimum graph capacity")
    frontier = {initial: 1}
    used = omitted = 0
    layers, cuts = [], []
    for d in range(depth):
        remaining = depth-d-1
        layer, children = {}, defaultdict(int)
        for state in sorted(frontier, reverse=reverse):
            arcs = {}
            for k in (reversed(options) if reverse else options):
                a = simulate(d, state, k)
                check(0 <= sum(a.wins) <= supply[d] and a.wire >= FLOOR, "arc bounds")
                children[a.end] += frontier[state]
                arcs[k] = a
                used += 1
            layer[state] = {k: arcs[k] for k in options}
        layers.append(layer)
        # One expandable state per later date must always fit.
        cap = min(width, (limit-used)//size-(remaining-1)) if remaining else width
        check(used <= limit and cap > 0, "graph capacity")
        frontier = {x: children[x] for x in sorted(children)[:cap]}
        cuts.append(sum(children.values())-sum(frontier.values()))
        omitted += cuts[-1]*size**remaining
    total = size**depth
    check(sum(frontier.values())+omitted == total, "path accounting")
    return Graph(initial, layers, frontier, tuple(supply), cuts, omitted, total, width, limit)


def forward(graph, rate):
    check(rate >= 0, "fee")
    prefix = {graph.initial: (0, 1)}
    upper = None
    for d, layer in enumerate(graph.layers):
        check(layer.keys() == prefix.keys(), "reachable layer")
        active = graph.layers[d+1] if d+1 < len(graph.layers) else graph.terminal
        rest = sum(UNIT*n-FLOOR*rate for n in graph.supply[d+1:])
        nxt = {}
        for x, edges in layer.items():
            start, count = prefix[x]
            for a in edges.values():
                proposal = start+a.value(rate)
                if a.end not in active:
                    if upper is None or proposal+rest > upper:
                        upper = proposal+rest
                    continue
                if a.end not in nxt or proposal > nxt[a.end][0]:
                    nxt[a.end] = proposal, count
                elif proposal == nxt[a.end][0]:
                    nxt[a.end] = proposal, count+nxt[a.end][1]
        prefix = nxt
    best = max(v for v, _ in prefix.values())
    tied = sum(n for v, n in prefix.values() if v == best)
    check((upper is None) == (graph.omitted == 0), "pruning accounting")
    return best, tied, max(best, upper) if upper is not None else best


@dataclass(frozen=True, slots=True)
class Outcome:
    value: int
    count: int
    path: tuple
    wins: tuple
    wire: int
    low: tuple
    high: tuple


def backward(graph, rate):
    groups = len(next(iter(graph.layers[0][graph.initial].values())).wins)
    zero = (0,)*groups
    answer = {x: Outcome(0, 1, (), zero, 0, zero, zero) for x in graph.terminal}
    for layer in reversed(graph.layers):
        prev = {}
        for state, choices in layer.items():
            candidates = []
            for k, a in choices.items():
                tail = answer.get(a.end)
                if tail is None:
                    continue
                wins = tuple(x+y for x, y in zip(a.wins, tail.wins, strict=True))
                wire = tail.wire+a.wire
                margin = tuple(groups*UNIT*w-rate*a.wire for w in a.wins)
                lo = tuple(x+y for x, y in zip(margin, tail.low, strict=True))
                hi = tuple(x+y for x, y in zip(margin, tail.high, strict=True))
                candidates.append(Outcome(sum(wins)*UNIT-rate*wire, tail.count,
                                          (k,)+tail.path, wins, wire, lo, hi))
            if not candidates:
                continue
            lead = max(candidates, key=lambda c: c.value)
            tied = [v for v in candidates if v.value == lead.value]
            prev[state] = Outcome(lead.value, sum(v.count for v in tied), lead.path, lead.wins, lead.wire,
                                  tuple(map(min, zip(*(v.low for v in tied), strict=True))),
                                  tuple(map(max, zip(*(v.high for v in tied), strict=True))))
        answer = prev
    return answer[graph.initial]


def solve(graph, rate):
    best, count, bound = forward(graph, rate)
    winner = backward(graph, rate)
    check((best, count) == (winner.value, winner.count), "DP agreement")
    return winner, bound
