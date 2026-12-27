"""Frozen pooled count and near-neighbor rules. No target labels in inference."""
from collections import Counter
from dataclasses import dataclass
from time import perf_counter_ns, process_time_ns

from stream_owner import require
from .archive import load
from .public import prepare, classify, answer

ARMS = "DAEBCKM"
LEARNED = "BCKM"


def begin():
    return perf_counter_ns(), process_time_ns()


def elapsed(start):
    return [perf_counter_ns()-start[0], process_time_ns()-start[1]]


class Rule:
    def __init__(self, name, pairs):
        self.name = name
        self.coarse, self.full = {}, {}
        self.points = pairs if name == "K" else ()
        for x, y in pairs:
            if name in "CM":
                self.coarse.setdefault(x[0], Counter())[int(y)] += 1
            if name == "M":
                self.full.setdefault(x, Counter())[int(y)] += 1

    def counts(self, x):
        if self.name == "K":
            # L1. All ties at the fifth order statistic receive equal weight.
            ordered = sorted((sum(abs(a-b) for a, b in zip(x, z, strict=True)), int(y))
                             for z, y in self.points)
            if not ordered:
                return Counter()
            radius = ordered[min(4, len(ordered)-1)][0]
            return Counter(y for dist, y in ordered if dist <= radius)
        coarse = self.coarse.get(x[0], Counter())
        return self.full.get(x, coarse) if self.name == "M" else coarse

    def choose(self, x, value):
        if self.name in "DAEB":
            mode = self.name if self.name != "B" else value
            return mode == "A" or mode == "E" and x[0] == 0
        if value is None:
            return False
        hist = self.counts(x)
        return 4*(hist[1]+1) >= value*(sum(hist.values())+2)

    def tune(self, dev):
        grid = "DEA" if self.name == "B" else (None, 3, 2, 1)
        trials = []
        for option in grid:
            flags = [y for x, y in dev if self.choose(x, option)]
            trials.append([option, len(flags), sum(flags)])
        choice = max(trials, key=lambda r: (2*r[2]-r[1], -r[1]))[0]
        return choice, trials


@dataclass
class Grants:
    direct: bool = False
    demand: bool = False
    prepare: bool = False
    learn: bool = False
    use: bool = False
    audit: bool = False


def allow():
    return Grants(True, True, True, True, True, True)


def decide(name, model, selected, x, grants):
    if name in LEARNED and not (grants.learn and grants.use):
        name = "E"
    if not grants.prepare:
        return name, False
    return name, model[name].choose(x, selected.get(name))


def fit(root, grants):
    require(grants.learn and grants.direct and grants.audit, "teaching requires explicit approvals")
    costs = {}
    start = begin()
    rows, counts = load(root, testing=False)
    costs["projection"] = elapsed(start)
    start = begin()
    service, raw = prepare(root)
    costs["load"] = elapsed(start)
    labels = {}
    for stage, items in rows.items():
        labels[stage] = []
        start = begin()
        for key, prefix, y in items:
            direct = service.search_direct_flight(*key)
            require([v.model_dump() for v in direct] == answer(raw, key, connect=False), "teaching check")
            labels[stage].append((classify(direct)+prefix, y))
        costs[stage+"_read_check"] = elapsed(start)
    rules, selected, tables = {}, {}, {}
    for name in ARMS:
        start = begin()
        rule = Rule(name, labels["fit"] if name in "CKM" else ())
        costs[name+"_fit"] = elapsed(start)
        if name in LEARNED:
            start = begin()
            selected[name], tables[name] = rule.tune(labels["dev"])
            costs[name+"_select"] = elapsed(start)
        rules[name] = rule
    frozen = dict(counts=counts, selected=selected, validation=tables)
    return rules, frozen, costs
