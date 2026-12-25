"""All eight gate paths, per-expiry sufficient statistics and convex supports."""

import numpy as np
import torch
from bounded_risk import curve, PRIMARY
from dates_opt import FEES
from debit import UNIT, PRICES
from exchange import exchange, LOT
from exchange_fit import SEEDS, restore
from filtered_data import opening, history, PHYS, probability
from filtered_market import mix
from resource_opt import require
from switching import H, DIM, vertex, receive
from syntax_law import factors

EPS = 1./512.


@torch.inference_mode()
def paths(model, x, colors, width=256):
    base = model.timetable(True)
    matrices, p, v = [], [], []
    for j in range(0, len(x), width):
        current = torch.from_numpy(x[j:j+width])
        on, z, physical, start = model(current, "exchange", True)
        p.append(factors(z.numpy(), colors[j:j+width]))
        v.append(physical.numpy())
        feature = torch.cat((z, (physical-start[:, None])/model.amp), 2).tanh()
        signal = 2.*model.feedback(feature).tanh()
        rows = list(base.expand(len(z), -1, -1).unbind(1))
        plans = [rows]
        for t in range(3):
            grown = []
            for state in plans:
                altered = state.copy()
                altered[t], altered[t+1] = exchange(state[t], state[t+1], signal[:, t], True)
                grown.extend((state, altered))
            plans = grown
        capital = torch.stack([torch.stack(row, 1) for row in plans], 1)
        require(torch.equal(capital[:, -1]/model.prices, on) and
                (capital.sum(2) == base.sum(0)).all() and (capital.sum(3) == base.sum(1)).all(),
                "virtual paths")
        matrices.append((capital/LOT).numpy().astype(np.int64))
    return np.vstack(matrices), np.vstack(p), np.vstack(v), (base/LOT).numpy().astype(np.int64)


class Terms:
    def __init__(self, d, design, start, orders, q, v, base):
        self.lots, self.base = orders, base
        self.uniform, tilt = probability(q[:, None], d["colors"], d["target"])
        self.tilt = tilt[:, 0]
        self.start, self.y = start, d["y"]
        self.amount = LOT*orders/PRICES
        self.increments = v-start[:, None]
        self.scale = np.array(design["scales"])
        self.fee = (base.sum(1).cumsum()*LOT/16.+FEES)/256.
        self.language = self.uniform[:, :, None]+np.einsum("ntu,nau->nta", self.tilt, self.amount[:, :, :, 0])
        self.gram = np.empty((len(start), 4, 3, H, H))
        for j, (a, b) in enumerate(PHYS, 1):
            src = self.increments[:, None, :, a:b]
            add = self.amount[:, :, :, j:j+1]*src
            difference = add.cumsum(2)+(start[:, None, None, a:b]-self.y[:, None, None, a:b])
            diff = difference.swapaxes(1, 2)
            self.gram[:, :, j-1] = (diff @ diff.swapaxes(-1, -2))/((b-a)*self.scale[j])

    def direct(self, order, p):
        payment = order @ PRICES
        mass = self.uniform+np.einsum("ntu,nu->nt", self.tilt, order[..., 0])
        e = [-np.log(mass)/self.scale[0]]
        for j, (a, b) in enumerate(PHYS, 1):
            offset = self.increments[..., a:b]*order[..., j:j+1]
            diff = self.start[:, None, a:b]+offset.cumsum(1)-self.y[:, None, a:b]
            e.append((diff*diff).mean(2)/self.scale[j])
        losses = np.stack(e, 2)
        charge = (payment.cumsum(1)/16.+FEES)/256.
        require(np.max(abs(charge-self.fee)) < 1.e-11, "fixed paid prices")
        y = 1.-losses.sum(2)/8.-losses.max(2)/2.-charge
        u = curve(y, p, PRIMARY)[0]
        return np.column_stack((u.mean(1), losses.mean(1)))

    def evaluate(self, q, p, need):
        mass = np.einsum("nta,na->nt", self.language, q)
        require(mass.min() > 0., "probability")
        z = (self.gram @ q[:, None, None, :, None])[..., 0]
        loss = np.concatenate(((-np.log(mass)/self.scale[0])[:, :, None],
                               np.einsum("ntja,na->ntj", z, q)), 2)
        y = 1.-loss.sum(2)/8.-loss.max(2)/2.-self.fee
        f, slope, _ = curve(y, p, PRIMARY)
        result = np.column_stack((f.mean(1), loss.mean(1)))
        if not need:
            return result
        at = loss == loss.max(2, keepdims=True)
        weight = (.125+.5*at/at.sum(2, keepdims=True))*slope[:, :, None]
        text = -self.language/mass[:, :, None]/self.scale[0]
        grad = np.concatenate((text[:, :, None], 2.*z), 2)
        first = np.einsum("ntj,ntja->na", weight, grad)/4.
        return result, np.concatenate((first[:, None], grad.mean(1)), 1)


class Risk:
    def __init__(self, d, design, terms):
        self.stats = terms
        h = history(d["x"], design["cuts"])
        self.p, self.h, self.leaf, self.w = mix(h), h[:, :3], h[:, 2], d["w"]
        self.groups = [np.flatnonzero(d["ids"] == i) for i in np.unique(d["ids"])]
        self.members = [np.flatnonzero(self.leaf == i) for i in range(H)]
        self.ref = self.raw(vertex(0), False)
        self.calls = 0

    def raw(self, x, need):
        q = x.reshape(H, H)[self.leaf]
        tmp = [m.evaluate(q, self.p, need) for m in self.stats]
        return tuple(np.mean(z, 0) for z in zip(*tmp)) if need else np.mean(tmp, 0)

    def orders(self, x):
        r = []
        for m in self.stats:
            lots, gap = receive(x, m.lots, m.base, self.h)
            r.append((lots*LOT/PRICES, gap))
        return r

    def deployed(self, x):
        orders = self.orders(x)
        v = np.mean([m.direct(order, self.p) for m, (order, _) in zip(self.stats, orders)], 0)
        report = self.describe(v)
        report["rounding"] = np.max([j[1] for j in orders], 0).tolist()
        return report

    def describe(self, v):
        change = v-self.ref
        nominal = self.w @ change
        worst = change.max(0)
        robust = (1.-EPS)*nominal+EPS*worst
        by_person = [float(change[ids, 0].mean()) for ids in self.groups]
        return dict(nominal=nominal.tolist(), worst=worst.tolist(), robust=robust.tolist(),
                    people=by_person, initial=(self.w @ self.ref).tolist())

    def __call__(self, x, protect):
        self.calls += 1
        values, gradients = self.raw(x, True)
        d = values-self.ref
        eps = EPS if protect else 0.
        terms = np.bincount(self.leaf, (1.-eps)*self.w*d[:, 0], minlength=H)
        a = np.zeros((H, H, H))
        for i, ids in enumerate(self.members):
            a[i, i] = (1.-eps)*(self.w[ids] @ gradients[ids, 0])
        if not protect:
            return terms, np.empty(0), a.reshape(H, DIM), np.empty((0, DIM))
        maximum = d.argmax(0)
        exact = maximum[0]
        terms = np.r_[terms, eps*d[exact, 0]]
        bound = np.zeros((H, H))
        bound[self.leaf[exact]] = eps*gradients[exact, 0]
        cost = np.vstack((a.reshape(H, DIM), bound.ravel()))
        limits = np.r_[(1.-eps)*(self.w @ d[:, 1:])+eps*d[:, 1:].max(0),
                         [d[people, 0].mean() for people in self.groups]]
        b = np.zeros((len(limits), H, H))
        for i, ids in enumerate(self.members):
            b[:4, i] = (1.-eps)*np.einsum("n,nja->ja", self.w[ids], gradients[ids, 1:])
        for j, row in enumerate(maximum[1:]):
            b[j, self.leaf[row]] += eps*gradients[row, j+1]
        for k, people in enumerate(self.groups):
            np.add.at(b[k+4], self.leaf[people], gradients[people, 0]/len(people))
        return terms, limits, cost, b.reshape(len(limits), DIM)


def build(root, d, fit, body):
    items = []
    start = opening(d["x"], fit["stats"]["prior"])
    for seed in SEEDS:
        model = restore(root, f"{body}_exchange_risk_{seed}", fit)
        items.append(Terms(d, fit["design"], start, *paths(model, d["x"], d["colors"])))
    return Risk(d, fit["design"], items)
