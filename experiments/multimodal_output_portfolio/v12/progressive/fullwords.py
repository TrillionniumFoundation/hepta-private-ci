"""Optimal six-bit media compiler. MILP proposes, integer prefix search verifies."""
from hashlib import sha256
import json
from operator import mul
import sys

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix

from prefix import (ROOT, torch, Portfolio, train, Decoder, Prefix, MARGIN, PROB,
                    compile_head, measure, verify)
from model import train as spectral

SHIFTS = (4, 2, 0)
DIVISORS = (3, 15, 63)


def scaled(table, denominator):
    def lift(x):
        a, b = float(x).as_integer_ratio()
        if denominator % b:
            raise ArithmeticError("inexact denominator")
        return a*(denominator//b)
    return [[lift(v) for v in row] for row in table]


class ExactWords:
    """Use exact binary values of both input tables and rational reconstruction."""
    def __init__(self, head, fitted, reference):
        if head not in (1, 2, 3) or MARGIN != .12 or fitted.shape != reference.shape:
            raise ValueError("requires the dual .12 media contract")
        self.head = head
        self.width = fitted.shape[1]
        self.den = 315*max(float(v).as_integer_ratio()[1]
                           for t in (fitted, reference) for v in t.flat)
        self.tables = [scaled(t, self.den) for t in (fitted, reference)]
        low = -1 if head == 1 else 0
        self.values = [[low*self.den + (1-low)*(w >> s)*(self.den//d) for w in range(64)]
                       for s, d in zip(SHIFTS, DIVISORS, strict=True)]
        self.floats = [fitted, reference]

    def prepare(self, code):
        self.code = code
        self.cost = [[sum((x-val[w])**2 for val in self.values) for w in range(64)]
                     for x in self.tables[0][code]]
        self.floor = sum(map(min, self.cost))
        constraints = []
        for table in self.tables:
            target = table[code]
            for j, other in enumerate(table):
                if j == code:
                    continue
                d = [a-b for a, b in zip(other, target, strict=True)]
                norm = sum(v*v for v in d)
                if norm == 0:
                    raise ValueError("identical anchors")
                rhs = 11*norm + 25*sum(map(mul, d, target))
                constraints.append(([25*v for v in d], rhs, norm))
        self.constraints = constraints
        self.order = [list(range(len(constraints))) for _ in SHIFTS]
        self.count = [0]*3
        self.survive = [0]*3

    def objective(self, words):
        return sum(row[int(w)] for row, w in zip(self.cost, words, strict=True))

    def check(self, words, stage):
        # A recently violated inequality is a useful first check at nearby nodes.
        y = [self.values[stage][int(w)] for w in words]
        order = self.order[stage]
        for j, k in enumerate(order):
            d, b, _ = self.constraints[k]
            if sum(map(mul, d, y)) > b:
                order[j], order[0] = order[0], order[j]
                return False
        return True

    def margin(self, words):
        if len(words) != self.width or any(w not in range(64) for w in words):
            raise ValueError("invalid word")
        result = []
        for stage in range(3):
            y = [self.values[stage][int(w)] for w in words]
            slacks = [(b-sum(map(mul, d, y)), norm) for d, b, norm in self.constraints]
            if any(a < 0 for a, _ in slacks):
                raise ValueError("infeasible word")
            result.append(min(.12+2*a/(25*n) for a, n in slacks))
        return result

    def cheaper(self, stage, base, upper):
        """Enumerate only refinements whose independent suffix cost can beat upper."""
        step = 1 << SHIFTS[stage]
        groups = []
        start = []
        total = 0
        for j, row in enumerate(self.cost):
            offset = 0 if stage == 0 else (base[j]//(step*4))*(step*4)
            opts = sorted((min((row[w], w) for w in range(a, a+step))
                           for a in range(offset, offset+4*step, step)))
            c, w = opts[0]
            total += c
            start.append(w)
            groups.append((opts[1][0]-c, j, [(v-c, z) for v, z in opts[1:]]))
        groups.sort()
        if total >= upper:
            return

        def visit(pos, price):
            self.count[stage] += 1
            if self.check(start, stage):
                self.survive[stage] += 1
                yield start.copy()
            for idx in range(pos, len(groups)):
                smallest, j, opts = groups[idx]
                if price+smallest >= upper:
                    break
                old = start[j]
                for delta, word in opts:
                    if price+delta >= upper:
                        break
                    start[j] = word
                    yield from visit(idx+1, price+delta)
                start[j] = old

        yield from visit(0, total)

    def improve(self, upper):
        for a in self.cheaper(0, None, upper):
            for b in self.cheaper(1, a, upper):
                yield from self.cheaper(2, b, upper)

    def propose(self, upper):
        """Only used to accelerate search. No numerical solver status proves optimality."""
        extra = [[v-min(row) for v in row] for row in self.cost]
        kept = [(j, w) for j, row in enumerate(extra) for w, c in enumerate(row)
                if self.floor+c <= upper]
        r, s = np.asarray(kept).T
        scaled_cost = np.array([extra[j][w]/self.den**2 for j, w in kept])
        levels = np.array([[n/self.den for n in val] for val in self.values]).T
        A, b = [], []
        for anchors in self.floats:
            d = np.delete(anchors, self.code, axis=0)-anchors[self.code]
            delta = levels[s]-anchors[self.code, r, None]
            A.append(np.einsum("ij,jt->itj", d[:, r], delta).reshape(-1, len(s)))
            b.append(np.repeat(.44*(d*d).sum(1), 3))
        fit = milp(1e4*scaled_cost, integrality=1, bounds=Bounds(0, 1),
                   constraints=[LinearConstraint(csr_matrix(np.eye(self.width)[:, r]), 1, 1),
                                LinearConstraint(csr_matrix(np.vstack(A)), -np.inf, np.concatenate(b))],
                   options={"mip_rel_gap": 0., "time_limit": 30.})
        if fit.x is not None and np.array_equal(r[fit.x > .5], np.arange(self.width)):
            candidate = s[fit.x > .5].tolist()
            if all(self.check(candidate, t) for t in range(3)):
                return candidate
        return None

    def solve(self, code, incumbent):
        self.prepare(code)
        if incumbent is None:
            # The coarse four-word compilation can be infeasible. A bound above
            # the worst possible cost retains every word for the first proposal.
            cap = 1 + sum(map(max, self.cost))
            incumbent = self.propose(cap)
            if incumbent is None:
                incumbent = next(self.improve(cap), None)
            if incumbent is None:
                raise ValueError("infeasible full word problem")
        best = list(map(int, incumbent))
        self.margin(best)
        old = upper = self.objective(best)
        used_milp = False
        if upper > self.floor and next(self.cheaper(0, None, upper), None) is not None:
            used_milp = True
            proposal = self.propose(upper)
            if proposal is not None and self.objective(proposal) < upper:
                best, upper = proposal, self.objective(proposal)
        self.count, self.survive = [0]*3, [0]*3
        while upper > self.floor:
            better = next(self.improve(upper), None)
            if better is None:
                break
            best, upper = better, self.objective(better)
        updates = [[i, int(a), b] for i, (a, b) in enumerate(zip(incumbent, best, strict=True)) if a != b]
        stats = dict(code=code, changed=len(updates), edits=updates,
                     gain=(old-upper)/self.den**2, proposal=used_milp, checked=self.count,
                     survivors=self.survive, margin=self.margin(best))
        return best, stats


def counterexample():
    # For the lower anchor, 001101 has a good middle prefix but overshoots
    # the final margin. Check both rows by a separate, direct distance test.
    anchors = np.array([[.2], [.21]])
    solver = ExactWords(2, anchors, anchors)
    results = []
    for i in range(2):
        def scores(w):
            targets = np.array([w//16/3, (w//4)/15, w/63])
            d = (targets-anchors[i, 0])**2
            advantage = (targets-anchors[1-i, 0])**2-d
            return d.sum(), bool(np.all(advantage >= .12*(.21-.20)**2))
        values = [scores(w) for w in range(64)]
        old = [min(range(k, k+16), key=lambda w: values[w][0]) for k in range(0, 64, 16)]
        feasible = [w for w in range(64) if values[w][1]]
        expected = min(feasible, key=lambda w: values[w][0])
        found, _ = solver.solve(i, [max(feasible, key=lambda w: values[w][0])])
        cold, _ = solver.solve(i, None)
        if found != [expected] or cold != found:
            raise AssertionError("integer search disagrees with full enumeration")
        results.append(dict(code=i, old=old, old_feasible=[w for w in old if w in feasible],
                            best=expected, loss=float(values[expected][0])))
    assert results[0]["best"] == 12 and not results[0]["old_feasible"]
    return results


class Full(Prefix):
    def __init__(self, raw, reference):
        self.layers, self.info = [], []
        for m, t in enumerate(raw):
            table = Decoder.finish(m, t)
            try:
                old, _ = compile_head(m, table, MARGIN, reference[m])
            except ArithmeticError:
                if not m:
                    raise
                old = None
            keys = old.copy() if old is not None else np.empty_like(table, dtype=np.uint8)
            report = dict(old_sha256=None if old is None else sha256(old.tobytes()).hexdigest())
            if m:
                solver = ExactWords(m, table, reference[m])
                rows = []
                base = improved = 0
                for code in range(len(table)):
                    keys[code], item = solver.solve(code, old[code] if old is not None else None)
                    if old is not None:
                        base += solver.objective(old[code])
                    improved += solver.objective(keys[code])
                    rows.append(item)
                    if item["changed"]:
                        print(m, code, item, file=sys.stderr, flush=True)
                report.update(old_sse=base/solver.den**2 if old is not None else None,
                              full_sse=improved/solver.den**2,
                              common_denominator=str(solver.den), objective_numerator=str(improved),
                              checked=np.sum([row["checked"] for row in rows], axis=0).tolist(),
                              exact_unconstrained=sum(not any(row["checked"]) for row in rows),
                              minimum_margin=np.min([row["margin"] for row in rows], axis=0).tolist(),
                              changed=[row for row in rows if row["changed"]],
                              expensive=[row["code"] for row in rows if row["proposal"]])
            report.update(sha256=sha256(keys.tobytes()).hexdigest())
            self.layers.append(tuple((keys >> s) & 3 for s in SHIFTS))
            self.info.append(report)
            print("completed", m, file=sys.stderr, flush=True)


@torch.no_grad()
def run():
    torch.set_num_threads(1)
    net = Portfolio(ROOT.parent/"joint/checkpoint.json")
    raw = [t.double().numpy() for t in net.tables]
    x, y, ids = train.make("train")
    _, refs, _ = spectral([t.double().numpy() for t in x], [t.double().numpy() for t in y], ids.numpy())
    out = dict(counterexample=counterexample(), checkpoint=train.checksum(net.net.state_dict().values()),
               calibration=train.checksum(x+y+[ids]))
    decoder = Full(raw, refs)
    out["compile"] = decoder.info
    tiers = list(decoder.tiers())
    # Only after compilation evaluate against the separate dictionary.
    templates = [t.double().numpy() for t in train.dictionary("cpu")[1]]
    for name, anchors in (("neural", [Decoder.finish(m,t) for m,t in enumerate(raw)]),
                          ("spectral", refs), ("external", templates)):
        out[name] = verify(tiers, anchors)
        if out[name]["all_exits"] != 64:
            raise ArithmeticError("incorrect release semantics")
    for i, split in enumerate(("seen", "heldout")):
        x,y = train.dataset(2048,47492414+i,bool(i),"cpu")
        p = net.net(x, net.tables).double().softmax(1).numpy()
        truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
        out[split] = {}
        for name, prices in (("dual", None), ("repriced", refs)):
            out[split][name] = measure(p, truth, raw, templates, PROB, decoder, prices)
    return out


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
