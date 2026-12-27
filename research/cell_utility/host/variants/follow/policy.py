"""Consumer decisions use just current fields and previously fixed product positions."""
from stream_owner import require

TYPES = ("M", "G", "R")
LABELS = tuple(k+n for k in "MGRF" for n in ("0", "1", "2", "1t", "2t"))+("D", "Dt")


def unique(rows, options):
    out = []
    for i, choices in options:
        x = rows[i][1]
        if not (x[7] and (x[2] or x[3])):
            continue
        good = [k for k, v in enumerate(choices) if v[9] or (v[1] > 0 and not v[10])]
        if len(good) > 1:
            return []
        if good:
            out.append([i, good[0]])
    return out


class Flow:
    def __init__(self, model, method, rows):
        require(method in TYPES, "method")
        self.model, self.method = model, method
        self.indexes = model.order(method, rows, 2)[1]
        self.items = [i for j in self.indexes for i, v in enumerate(rows) if v[0] == j]
        self.active = [k for k in LABELS if k[0] == method or method == "R" and k[0] in "FD"]
        self.first, self.step = None, 0
        self.roster = [i for i, _ in rows]

    def choices(self, view):
        rows, options = view
        scores = self.model.order(self.method, rows, 2)[0]
        # Re-evaluation may change old-item scores. Its suggested product order is never used.
        ordinary = self.model.finish(self.method, rows, scores, options)[1]
        return {self.method: ordinary, "D": unique(rows, options), "F": unique(rows, options)}

    def event(self, k, view):
        require(k == self.step and bool(self.active) and 0 <= k <= 2, "unexpected time")
        if view is None:
            require(k > 0, "missing initial")
            out = {name: [[], False] for name in self.active}
            self.active = []
            return out
        rows, options = view
        require([i for i, _ in rows] == self.roster and [i for i, _ in options] == self.items,
                "no inventory expansion")
        sizes = [len(x) for _, x in options]
        actual = self.choices(view)
        if not k:
            self.first, self.sizes = actual, sizes
        require(sizes == self.sizes, "inventory change")
        decisions = {}
        for name in self.active:
            strategy = name[0]
            pick = (self.first if name.endswith("t") else actual)[strategy]
            ask = k < 2 and (not pick) if strategy == "D" else k < int(name[1])
            decisions[name] = [pick, bool(ask and any(sizes))]
        self.active = [name for name in self.active if decisions[name][1]]
        self.step += 1
        return decisions
