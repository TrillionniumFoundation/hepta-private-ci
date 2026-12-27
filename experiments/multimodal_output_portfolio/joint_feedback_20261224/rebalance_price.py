"""One common viewer coupling for all seeds, dates, topics and output heads."""
import json
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from audience_bank import load
from audience_data import read
from audience_transport import Coupling
from audience_utility import SPANS, noise, rates, check
from av_data import digest, weights
from dates_opt import FEES
from debit import UNIT, PRICES
from resource_opt import require

RISK = (.4, 2.)
INCREMENT = np.diff(FEES, prepend=0.)
ROUTES = np.arange(16)[:, None] >> np.arange(3, -1, -1)


def get(root, stage, body):
    r = json.loads(Path(f"rebalance-{stage}-inputs.json").read_bytes())
    require(r["stage"] == stage and all(digest(k) == v for k, v in r["sources"].items()), "data")
    d = load(root, stage)
    raw = read(root, stage)
    require(np.array_equal(d["ids"], raw["ids"]), "groups")
    source = []
    for seed in (6101, 6102, 6103):
        key = f"{body}_adaptive_joint_{seed}"
        file = root/"rebalance"/f"{stage}-{key}.npz"
        require(digest(file) == r["models"][key]["trace"], "proposal")
        with np.load(file, allow_pickle=False) as item:
            source.append((item["proposals"], item["amounts"]))
    c, q = (np.stack(rows, 1) for rows in zip(*source))
    return dict(history=d["dist"], y=d["y"], prior=d["lookup"][:, 4], c=c, q=q, scale=d["scale"],
                ids=d["ids"], votes=raw["votes"], w=weights(d["ids"]))


def probability(history):
    return (history+.5)/np.array([2., 4., 8., 16.])


def transform(y, p):
    l, h = RISK
    return (1.-p)*np.exp(-l*y)/l+p*np.exp(-h*y)/h


def inverse(x, p):
    return float(brentq(lambda v: transform(v, p)-x, -320., 100., xtol=1.e-14))


def accumulate(a):
    return np.cumsum(a[:, :, ::-1], axis=2)[:, :, ::-1]


class Market:
    def __init__(self, data, neutralize=False):
        self.history = h = data["history"]
        self.leaf = h[:, -1]
        require(np.array_equal(ROUTES[self.leaf], h), "observability")
        self.law = law = Coupling(data["votes"], data["w"])
        self.gamma = data["q"]/UNIT
        self.w = law.w[law.parent]
        self.count = len(law.w)
        self.p = probability(h)
        self.mean = float(law.w @ self.p.mean(1))
        if neutralize:
            self.p = np.full_like(self.p, self.mean)
        self.at = self.p[law.parent, None]
        self.members = self.leaf[law.parent]
        # Precompute Gram matrices per record, seed and modality. Only vote corrections need atom expansion.
        y, prior, c = data["y"], data["prior"], data["c"]
        check(c)
        require(c.shape[:3] == self.gamma.shape[:3] and self.gamma.shape[2:] == (4, 4)
                and self.gamma.min() >= 0. and self.gamma.sum(2).max() <= 1.
                and (self.gamma @ PRICES).sum(2).max() <= 15., "offer")
        delta = c-prior[:, None, None]
        err = np.broadcast_to((prior-y)[:, None, None], c[:, :, :1].shape)
        terms = np.concatenate((delta, err), 2)
        terms *= np.sqrt(rates(data["scale"]))
        gram = []
        corrections = np.zeros((len(self.w), c.shape[1], 4, 4))
        base = noise(y)[law.parent].copy()
        choices = np.unravel_index(law.index % 216, (6, 6, 6))
        for m, (l, r) in enumerate(SPANS):
            t = terms[:, :, :, l:r]
            gram.append(t @ t.swapaxes(-2, -1))
            if not m:
                continue
            i, j = law.parent, choices[m-1]
            z = delta[:, :, :, r-6:r]
            b = prior[:, r-6:r]
            actual = y[:, r-6:r]
            corrections[:, :, :, m] = .5*((z*actual[:, None, None]).sum(-1)[i]-z[i, :, :, j])
            base[:, m] += .5*((b*actual).sum(-1)[i]-b[i, j])
        self.correction = corrections
        self.offset = base[:, None, None]
        gram = np.stack(gram, 2)
        self.initial = gram[:, :, :, 4, 4]
        self.cross = gram[:, :, :, :4, 4]
        self.diagonal = np.diagonal(gram, axis1=-2, axis2=-1)[:, :, :, :4]
        self.low = np.tril(gram[:, :, :, :4, :4], -1)

    def value(self, table, gradient=True, fixed=None):
        """Table indices are complete histories only for scoring. The policy enforces prefix equality."""
        require(table.shape == (16, 4, 6), "book size")
        z = table[self.leaf]
        a = z[:, None, :, :4]+z[:, None, :, 4:5]*self.gamma
        obs = z[:, None, :, 5]*INCREMENT
        fee = np.cumsum(obs+(a @ PRICES)/16., 2)/256.
        i = self.law.parent
        u = a.swapaxes(-1, -2)
        prev = self.cross+(self.low @ u[..., None])[..., 0]
        inc = u*(2.*prev+self.diagonal*u)
        errors = self.initial[:, :, None]+np.cumsum(inc.swapaxes(-1, -2), axis=2)
        loss = errors[i]+self.offset+np.cumsum(self.correction*a[i], axis=2)
        top = loss.max(3)
        y = 1.-loss.sum(3)/8.-top/2.-fee[i]
        low = (1.-self.at)*np.exp(-RISK[0]*y)
        high = self.at*np.exp(-RISK[1]*y)
        moment = (low/RISK[0]+high/RISK[1]).mean((1, 2))
        require(np.isfinite(moment).all(), "criterion")
        if not gradient:
            return moment, y
        if fixed is None:
            bound, law = self.law.maximize(moment)
        else:
            law = fixed
            bound = dict(value=self.law.expected(moment, law))
        weight = self.w*law
        leaf_value = np.bincount(self.members, weight*moment, minlength=16)
        slope = (low+high)*weight[:, None, None]/(4*a.shape[1])
        mask = (loss == top[..., None])
        price = slope[..., None]*(.125+.5*mask/mask.sum(3, keepdims=True))
        def group(x):
            return np.add.reduceat(x, self.law.origin, axis=0)
        g1 = accumulate(group(price)).swapaxes(-1, -2)
        ga = 2.*(g1*(prev+self.diagonal*u)+(self.low.swapaxes(-1, -2) @ (g1*u)[..., None])[..., 0])
        gf = accumulate(group(slope))/256.
        payment = gf[..., None]*np.array(PRICES)/16.
        da = ga.swapaxes(-1, -2)+payment+group(accumulate(price)*self.correction)
        gradient = np.concatenate((da.sum(1), (da*self.gamma).sum((1, 3))[..., None],
                                   (gf.sum(1)*INCREMENT)[..., None]), axis=-1)
        out = np.zeros_like(table)
        np.add.at(out, self.leaf, gradient)
        require(abs(leaf_value.sum()-bound["value"]) < 1.e-10 and np.isfinite(out).all(), "decomposition")
        return leaf_value, out, bound, law
