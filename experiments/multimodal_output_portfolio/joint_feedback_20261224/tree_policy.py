"""Finite feedback and precommitment on the same four-date integer book.

Fit only on the training panel. No future observation is used in the policy lookup.
All counts and decisions below are about public command and bit histories.
"""
import json
import os
from pathlib import Path
import runpy
import time

from av_data import digest, dump
from tree_risk import (torch, np, itertools, CENTER, WIDTH, DESIGN, CUTOFF, LOT, data, fingerprint,
                       Program, Panel, require)

GRID = np.array(list(itertools.product(range(5), repeat=3)), np.int64)
K = len(GRID)
FLAT = np.arange(0, K, 31)
BASE = .45


def utility(y, b):
    return y-b*(np.hypot(y-CENTER, WIDTH)-WIDTH)


def inverse(z, b):
    v = z-CENTER-b*WIDTH
    d = 1.-b*b
    return CENTER+(v+b*np.sqrt(v*v+d*WIDTH**2))/d


def read(name):
    return json.loads(Path(name).read_bytes())


def check_sources(r):
    require(all(digest(k) == v for k, v in r["sources"].items()), "source identity")


def initialize(dev):
    torch.set_num_threads(1)
    root = Path(os.environ["GRID_ROOT"])
    r = read("tree-cpu.json")
    check_sources(r)
    src = read("tree-source.json")
    check_sources(src)
    require(digest(root/"tree_public.py") == src["program"] and digest(root/"tree-final.pt") == r["checkpoint"],
            "private checkpoint")
    packed = runpy.run_path(str(root/"tree_public.py"))["PUBLIC_NUMBERS"]
    source, _ = data("cpu", packed)
    train = Panel(source, slice(None, CUTOFF), "cpu")
    net = Program(train, "cpu")
    net.load_state_dict(torch.load(root/"tree-final.pt", map_location="cpu", weights_only=True))
    net.eval()
    require(fingerprint(net) == r["final"] and [list(v) for v in DESIGN] == r["fits"], "weights")
    panel = Panel(source, slice(CUTOFF, None), "cpu") if dev else train
    return net, panel, r["dev" if dev else "train"]


def codebook(panel):
    x = panel.features.numpy()
    key = x[:, 0, :4].argmax(1)
    ids = []
    for t in range(3):
        color = (x[:, t, 4:8] @ [1, 2, 4, 8]).astype(np.int64)
        bit = (x[:, t, 12:].sum(1) > 0.).astype(np.int64)
        key = key*32+2*color+bit
        g = panel.tree.raw[t][panel.tree.first]
        _, pos = np.unique(g, return_index=True)
        nodes = key[pos]
        require(len(np.unique(nodes)) == panel.tree.width[t] and np.array_equal(nodes[g], key), "public codes")
        ids.append(nodes.tolist())
    return ids


class Law:
    def __init__(self, tree):
        self.tree = tree
        self.n = len(tree.raw[0])
        self.leaf = tree.raw[-1]
        self.idx, self.head, self.at, self.size, self.parent = [], [], [], [], []
        for t, g in enumerate(tree.raw):
            idx = np.argsort(g, kind="stable")
            count = np.bincount(g)
            head = np.r_[0, count.cumsum()[:-1]]
            at = idx[head]
            self.idx.append(idx)
            self.size.append(count)
            self.head.append(head)
            self.at.append(at)
            if t:
                parent = tree.raw[t-1][at]
                require(np.array_equal(parent[g], tree.raw[t-1]), "refinement")
                self.parent.append(parent)
        self.beta = [.15+.6*b.double().numpy() for b in tree.bits]
        self.root = self.size[0]/self.n

    def means(self, x, t):
        return np.add.reduceat(x[:, self.idx[t]], self.head[t], axis=1)/self.size[t]

    def price(self, y, moving):
        # Scalar policy revaluation, independent of tabulated Bellman candidates.
        v = None
        for t in reversed(range(4)):
            g = self.tree.raw[t]
            b = self.beta[t] if moving else np.full(len(self.size[t]), BASE)
            f = utility(y[:, t], b[g])
            if v is not None:
                f += (3-t)*utility(v, b[g])
            v = inverse(np.bincount(g, f)/((4-t)*self.size[t]), b)[g]
        return float(inverse(utility(v, BASE).mean(), BASE))


def lattice(on, off, permute):
    require(on.dtype == off.dtype == np.int64, "integer lots")
    d = (on-off).cumsum(1)
    require(not d[:, -1].any() and not d.sum(2).any(), "margins")
    for t, ix in enumerate(permute):
        pair = d[:, t, ix].reshape(-1, 2, 2)
        require(not pair.sum(2).any() and (d[:, t] <= off[:, t+1]).all(), "pair and reset")
    shift = np.zeros((K, *on.shape), np.int64)
    shift[:, :, :3] = np.sign(d[:, :3])*((abs(d[:, :3])*GRID[:, None, :, None])//4)
    cap = off+shift
    cap[:, :, 1:] -= shift[:, :, :-1]
    require(np.array_equal(cap[0], off) and np.array_equal(cap[-1], on) and
            (cap.sum(3) == off.sum(2)).all() and (cap.sum(2) == off.sum(1)).all(), "book identity")
    valid = (cap >= 0).all(3)
    require(valid[FLAT].all(), "fixed feasibility")
    return cap, valid


class Book:
    def __init__(self, net, panel, law):
        buy, self.z, self.phys = net.deliver(panel, True, "on")
        old = net.deliver(panel, True, "off")[0]
        self.ord = net.prices.double().numpy()/LOT
        self.on, self.off = [(v.numpy()*self.ord).astype(np.int64) for v in (buy, old)]
        require((self.on/self.ord == buy.numpy()).all() and (self.off/self.ord == old.numpy()).all(), "Q24")
        self.net, self.p, self.law = net, panel, law
        self.init = net.start.double().numpy()
        self.scale = net.scale.double().numpy()
        self.base = panel.base.double().numpy()
        self.y = panel.y.double().numpy()

    def select(self, i):
        p = self.p
        self.cap, self.good = lattice(self.on[i], self.off[i], self.net.permute)
        self.cost = ((self.off[i].sum(2).cumsum(1)*LOT)/16.+self.net.fee.numpy())/256.
        self.delta = (self.phys[i]-self.net.start).double().numpy()
        z = self.z[i]
        idx = p.tree.groups[-1]
        offer = z[:, None, :, :4].masked_fill(p.command[:, :, None] == 0., -torch.inf).softmax(-1)
        mass = (offer[idx]*p.labels[:, None, None, :4]).sum(-1)
        for a, b in ((4, 8), (8, 33), (33, 43)):
            prob = z[..., a:b].softmax(-1)[idx]
            mass = mass*(prob*p.labels[:, None, a:b]).sum(-1).unsqueeze(1)
        self.tilt = (mass-p.base[:, :, None]).double().numpy()*np.tri(4)
        self.i = i

    def rewards(self, cap):
        qty = cap/self.ord
        leaf = self.law.leaf
        pos = self.init+(qty[..., 1:]*self.delta).cumsum(2)
        prob = self.base+(63./64.)*np.einsum("nuv,knv->knu", self.tilt, qty[..., 0][:, leaf])
        require(prob.min() > 0. and prob.max() <= 1.00001, "positive mass")
        text = -np.log(prob)
        err = np.concatenate((text[..., None], (pos[:, leaf]-self.y[:, None])**2), -1)/self.scale
        fee = self.cost[leaf]
        y = 1.-err.sum(-1)/8.-err.max(-1)/2.-fee
        return y, err, fee, qty[:, leaf]

    def all_rewards(self, block=8):
        # A bad future trade must never change any earlier attainable reward.
        out = np.empty((K, self.law.n, 4))
        valid = np.logical_and.accumulate(self.good, axis=2)
        for i in range(0, K, block):
            j = slice(i, i+block)
            safe = np.where(valid[j, :, :, None], self.cap[j], 0)
            out[j] = self.rewards(safe)[0]
        require(np.isfinite(out).all(), "finite")
        return out

    def replay(self, ix, fixed_start=None):
        q = np.broadcast_to(ix, len(self.good[0]))
        g = np.arange(len(q))
        cap = self.cap[q, g]
        require((cap >= 0).all(), "legal")
        if fixed_start is not None:
            for t in range(3):
                group = self.p.tree.raw[t][self.p.tree.first]
                require(np.array_equal(GRID[q, t], np.asarray(fixed_start[t])[group]), "causal")
        ys, errors, fee, qty = self.rewards(cap[None])
        y = ys[0]
        law = self.law
        constant = float(inverse(utility(y, BASE).mean(), BASE))
        b = np.stack([a[i] for a, i in zip(law.beta, self.p.tree.raw)], 1)
        require(abs(constant-law.price(y, False)) < 2.e-12, "constant root")
        metrics = [float(y.mean()), constant, float(utility(y, b).mean()), law.price(y, True),
                   float(fee.mean()), *errors.mean((0, 1, 2)).tolist(), *qty.sum(2).mean((0, 1)).tolist()]
        movement = float(abs((cap-self.off[self.i])/self.ord)[law.leaf].sum((1, 2)).mean())
        return dict(metrics=metrics, movement=movement)

def solve(law, y, good, moving):
    # Dimension 0 indexes chronological action prefixes in lexicographic order.
    # The 125 precommitted schedules never maximize inside a conditional expectation.
    locked = best = feasible = reachable = None
    policies, counts = [None]*3, [None]*4
    inv_err = prefix_err = 0.
    for t in (3, 2, 1, 0):
        width = min(K, 5**(t+1))
        step = K//width
        loc = law.at[t]
        g = law.tree.raw[t]
        ok = good[:, law.leaf[loc], t]
        require(np.array_equal(ok[:, g], good[:, law.leaf, t]), "predictable feasibility")
        b = law.beta[t] if moving else np.full(len(loc), BASE)
        r = law.means(utility(y[:, :, t], b[g]), t)
        if step > 1:
            valid = np.logical_and.reduce(good[:, law.leaf[loc], :t+1], axis=2)
            same = abs(r-r[::step].repeat(step, 0))
            prefix_err = max(prefix_err, float(same[valid].max(initial=0.)))
            require(prefix_err < 1.e-12 and np.array_equal(ok, ok[::step].repeat(step, 0)), "future")
        def roll(v, mask, stride):
            reward = r[::stride]
            fit = ok[::stride].copy()
            if t != 3:
                # Zero weights on invalid or unrelated children do not hide infeasibility.
                child = law.tree.raw[t+1]
                active = law.means(utility(v, b[law.parent[t]])[:, child], t)
                fit &= (law.means((~mask[:, child]).astype(float), t) == 0.)
                reward = (reward+(3-t)*active)/(4-t)
            price = inverse(reward, b)
            residual = float(abs(utility(price, b)-reward).max())
            return price, fit, residual
        locked, feasible, e = roll(locked, feasible, 1)
        score, available, e2 = roll(best, reachable, step)
        inv_err = max(inv_err, e, e2)
        require(np.isfinite(score).all() and inv_err < 5.e-12, "inverse")
        counts[t] = dict(candidates=int(score.size), feasible=int(available.sum()))
        if t == 3:
            best, reachable = score, available
        else:
            bshape = (width//5, 5, len(loc))
            c = np.where(available, score, -np.inf).reshape(bshape)
            policies[t] = c.argmax(axis=1)
            reachable = available.reshape(bshape).any(axis=1)
            best = np.where(reachable, c.max(axis=1), 0.)
            counts[t].update(states=int(reachable.size), viable=int(reachable.sum()))
    require(reachable.all(), "solvable")
    def root(v):
        return inverse(utility(v, BASE)@law.root, BASE)
    valid = feasible.all(1)
    schedules = np.where(valid, root(locked), -np.inf)
    fixed = int(FLAT[schedules[FLAT].argmax()])
    calendar = int(schedules.argmax())
    value = float(root(best)[0])
    require(valid[FLAT].all() and value+1.e-12 >= schedules[calendar] >= schedules[fixed], "dominance")
    # The reachable policy takes as input only an observed public prefix.
    actions = []
    prior = np.zeros(len(law.size[0]), np.int64)
    for t in range(3):
        q = policies[t][prior, np.arange(len(prior))]
        actions.append(q.tolist())
        prior = (5*prior+q)[law.parent[t]]
    require((good[prior, np.arange(len(prior))]).all(), "reachable margins")
    return dict(value=value, calendar=calendar, fixed=fixed, choices=actions,
                calendar_value=float(schedules[calendar]), fixed_value=float(schedules[fixed]),
                count=int(valid.sum()), states=counts, inverse_error=inv_err, prefix_error=prefix_err)


def indices(plan, law):
    return sum((25, 5, 1)[t]*np.asarray(q)[law.tree.raw[t][law.tree.first]]
               for t, q in enumerate(plan))


def score(book, plan):
    out = dict(off=book.replay(0), on=book.replay(124))
    for name in ("recursive", "constant"):
        f = plan[name]
        out[name+"_calendar"] = book.replay(f["calendar"])
        out[name+"_fixed"] = book.replay(f["fixed"])
        out[name] = book.replay(indices(f["choices"], book.law), f["choices"])
    require(all(r["metrics"][4] == out["on"]["metrics"][4] and
                r["metrics"][9:] == out["on"]["metrics"][9:] for r in out.values()), "held and fees")
    return out


def parity(i, rows, ref):
    residual = max(abs(x-y) for k in ("on", "off") for x, y in zip(rows[k]["metrics"], ref[k][i]))
    require(residual < 1.e-5, "reference parity")
    return residual


@torch.no_grad()
def fit():
    start = time.monotonic()
    net, panel, ref = initialize(False)
    law = Law(panel.tree)
    book = Book(net, panel, law)
    reports, plans = [], []
    for i in range(len(DESIGN)):
        book.select(i)
        y = book.all_rewards()
        plan = {key: solve(law, y, book.good, key == "recursive") for key in ("recursive", "constant")}
        rows = score(book, plan)
        residual = max(abs(rows[key+suffix]["metrics"][col]-plan[key][attr])
                       for key, col in (("recursive", 3), ("constant", 1))
                       for suffix, attr in (("", "value"), ("_calendar", "calendar_value"),
                                            ("_fixed", "fixed_value")))
        require(residual < 2.e-12, "policy replay")
        plans.append(plan)
        reports.append(dict(rows=rows, replay=residual, endpoints=parity(i, rows, ref)))
        print("fit", i, round(time.monotonic()-start, 3), residual, plan["recursive"]["value"], flush=True)
    files = ["TREE_POLICY.md", "tree_policy.py", "tree-cpu.json", "tree_risk.py", "pooled.py"]
    dest = Path("tree-policy-plans.json")
    require(not dest.exists(), "immutable")
    dump(dest, dict(sources={k:digest(k) for k in files}, codes=codebook(panel), plans=plans,
                    reports=reports, seconds=time.monotonic()-start, n=law.n))


if __name__ == "__main__":
    fit()
