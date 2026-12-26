"""No retained episode keys. Cell counts and packet comparisons have distinct denominators."""
from collections import Counter, defaultdict

from stream_owner import require
from .model import ARMS, MODELS, PAIRS, decision, rows


def collector():
    return defaultdict(Counter)


def replace(a, b, y):
    if decision(a) == decision(b):
        return 0
    return 1 if decision(b) == int(y > 0) else -1


def group(table):
    return dict(totals=table["total"], arms=[dict(table[k]) for k in ARMS],
                pairs=[dict(table[a, b]) for a, b in PAIRS])


class Ledger:
    def __init__(self):
        self.steps = defaultdict(collector)
        self.trials = defaultdict(collector)

    def add(self, domain, teacher, local, foreign, actual, tables, support, hints, sizes):
        m = len(local)
        require(m == len(foreign), "unequal windows")
        same = sum(map(len, local)) == sum(map(len, foreign))
        labels = ["all", domain, teacher, "warm" if m else "cold"]
        if m:
            labels.extend((domain+"_warm", teacher+"_warm", "same" if same else "different"))
        gains = Counter()
        native = Counter()
        for (state, y), hint in zip(rows(actual), hints, strict=True):
            tags = labels+["state"+str(state)]
            if m:
                tags.extend(("warm_state"+str(state), "covered" if support[state] else "gap"))
            trial = collector()
            trial["total"].update(n=1, host_absent=int(hint == -1), host_error=int((hint == 1) != bool(y)),
                                  parallel=int(y == 2), calls=int(y > 0))
            q = {k: tables[k][state] for k in MODELS}
            for k in MODELS:
                choice = decision(q[k])
                size = 1+int(choice != y)
                trial[k].update(prepared=choice, error=int(choice != bool(y)), bits=size)
                native[k] += size
            trial["plain"].update(bits=2)
            native["plain"] += 2
            for a, b in PAIRS:
                net = replace(q[a], q[b], y)
                trial[a, b].update(changed=int(q[a] != q[b]), gain=int(net == 1), harm=int(net == -1),
                                   parallel_gain=int(y == 2 and net > 0),
                                   parallel_harm=int(y == 2 and net < 0))
                gains[a, b] += net*int(y != 2)
            for key in tags:
                for name, delta in trial.items():
                    self.steps[key][name].update(delta)
        for a, b in PAIRS:
            require(native[a]-native[b] == gains[a, b], "symbol accounting")
        for key in labels:
            trials = self.trials[key]
            trials["total"].update(n=1, inserted=m, local_calls=sum(map(len, local)),
                                   foreign_calls=sum(map(len, foreign)))
            for k in ARMS:
                measured, bits = sizes[k]
                require(bits == native[k] and measured == (bits+7)//8, "payload accounting")
                trials[k].update(octets=measured)
            for a, b in PAIRS:
                x, z = sizes[a][0], sizes[b][0]
                trials[a, b].update(shorter=int(x > z), longer=int(x < z), equal=int(x == z))

    def summary(self):
        def flatten(tables, columns):
            top, arm, pair = columns
            out = dict(columns=columns, groups={})
            for tag, data in tables.items():
                matrix = group(data)
                out["groups"][tag] = [[matrix["totals"][k] for k in top],
                                      [[row.get(k) for k in arm] for row in matrix["arms"]],
                                      [[row[k] for k in pair] for row in matrix["pairs"]]]
            return out
        return dict(arms=ARMS, pairs=PAIRS,
                    steps=flatten(self.steps, (("n", "host_absent", "host_error", "parallel", "calls"),
                                               ("prepared", "error", "bits"),
                                               ("changed", "gain", "harm", "parallel_gain", "parallel_harm"))),
                    trials=flatten(self.trials, (("n", "inserted", "local_calls", "foreign_calls"),
                                                ("octets",), ("shorter", "longer", "equal"))))
