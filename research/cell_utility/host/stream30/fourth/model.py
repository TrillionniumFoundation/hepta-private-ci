"""Use a branch's teaching votes even when calibration has no such opportunity."""
from dataclasses import dataclass

from stream_owner import require
from ..connection.model import Rule, ARMS, LEARNED, begin, elapsed
from ..connection.public import prepare, answer, classify
from .archive import scoped, POOLS

ALL = ARMS+"HTV"


def votes(labels):
    # Rows are nonempty first, then empty. Columns count demand and total.
    return [[sum(y for x, y in labels if (x[0] == 0) == empty),
             sum(1 for x, y in labels if (x[0] == 0) == empty)] for empty in (False, True)]


@dataclass
class Branch:
    name: str
    training: list
    validation: list
    joint: Rule
    choice: object

    def choose(self, x, _value):
        empty = int(x[0] == 0)
        hits, count = self.training[empty]
        h, n = self.validation[empty]
        if self.name == "H":
            return bool(empty) if n == 0 else self.joint.choose(x, self.choice)
        if self.name == "V":
            hits, count = hits+h, count+n
        return 2*hits > count


def bind(models, strategy):
    # The old entry point gates M before calling .choose. Preserve that same gate for HTV.
    if strategy in "HTV":
        return "M", {**models, "M": models[strategy]}
    return strategy, models


def fit(root, pool, grants):
    require(grants.learn and grants.audit and grants.direct, "explicit teaching grants")
    costs = {}
    start = begin()
    groups, counts, digest = scoped(root, pool, test=False)
    require(digest is None, "no fourth teacher")
    costs["projection"] = elapsed(start)
    start = begin()
    service, raw = prepare(root)
    costs["load"] = elapsed(start)
    labels = {}
    for stage in ("fit", "dev"):
        start = begin()
        labels[stage] = []
        for _, key, prefix, y in groups[stage]:
            rows = service.search_direct_flight(*key)
            require([f.model_dump() for f in rows] == answer(raw, key, connect=False), "teaching response")
            labels[stage].append((classify(rows)+prefix, y))
        costs[stage] = elapsed(start)
    models, choices, validation = {}, {}, {}
    for name in ARMS:
        start = begin()
        m = Rule(name, labels["fit"] if name in "CKM" else ())
        if name in LEARNED:
            choices[name], validation[name] = m.tune(labels["dev"])
        models[name] = m
        costs[name] = elapsed(start)
    start = begin()
    a = votes(labels["fit"])
    b = votes(labels["dev"])
    for name in "HTV":
        models[name] = Branch(name, a, b, models["M"], choices["M"])
    costs["extra"] = elapsed(start)
    frozen = dict(counts=counts, selected=choices, validation=validation, teaching=a, calibration=b)
    exposed = {x for x, _ in labels["fit"]}
    return models, frozen, costs, exposed


def train(root, grants):
    all_models, registration, times = {}, {}, {}
    for pool in POOLS:
        models, saved, cost, _ = fit(root, pool, grants)
        all_models[pool] = models
        registration[pool] = saved
        times[pool] = cost
    return all_models, dict(frozen=registration, phases=times)
