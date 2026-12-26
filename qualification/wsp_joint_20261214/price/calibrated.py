"""Additional retrospective PRICE audit. Only six pinned source files and one prior manifest."""
import os
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
import json
from pathlib import Path

import numpy as np
from numpy.linalg import norm
from scipy.optimize import brentq
from scipy.special import expit, log_softmax, softmax

from price import Archive, Pairs, require, sha
from fit import Space
from run import dump

PRIOR_SHA = "21cc42b83a839159d3fbc0be9b682c53b83516384b31b8bd2f836acd4018edfd"


def minimize_line(derivative):
    if derivative(0.) >= 0:
        return 0.
    if derivative(1.) <= 0:
        return 1.
    return brentq(derivative, 0., 1., xtol=1e-13)


def face(g, radius):
    return -radius*g/norm(g) if norm(g) > 0 else np.zeros_like(g)


def order_envelope(pairs, values):
    i, j, a, b = pairs.i, pairs.j, pairs.a, pairs.b
    return values[i, a] + values[i, b] + values[j, a] + values[j, b]


def row_sum(coefficients, features):
    return np.einsum("ij,ijk->k", coefficients, features)


class Panel:
    def __init__(self, a, obs, ref):
        obs = obs & (a.y >= 0)
        self.x = a.Hcur[obs]
        self.y = a.y[obs]
        self.pairs = Pairs(a.day[obs], a.y[obs])
        self.r = a.r3
        self.z = self.x @ a.w + a.bias
        self.yone = np.eye(7)[self.y]
        self.n = len(self.y)
        self.rows = np.arange(self.n)
        self.v0 = a.l - a.p
        self.beta = a.beta
        self.alpha = a.alpha
        self.ix = (self.rows, self.y)
        self.xc = self.x - a.Hcur[ref].mean(0)
        self.zc = self.xc @ a.w
        self.p0 = softmax(self.z, axis=1)
        self.diam = np.zeros(self.n)
        for j in range(7):
            self.diam = np.maximum(self.diam, norm(self.x - self.x[:, j:j+1], axis=-1).max(1))
        self.E = np.exp(self.r*self.diam)
        self.bnds = self.curvature()

    def nll(self, logq):
        return -logq[self.ix].mean()

    def fixed(self, v):
        p = softmax(self.z + self.x @ v, axis=1)
        q = self.beta + self.alpha*p
        return p, q, self.alpha*p/q

    def fixed_value(self, v, metric):
        p, q, rho = self.fixed(v)
        lq = np.log(q)
        if metric == "nll":
            c = -self.yone / self.n
            value = self.nll(lq)
        else:
            m = self.pairs.margin(lq)
            c = self.pairs.transpose(-self.pairs.weights * expit(-m))
            value = self.pairs.loss(lq)
        k = c*rho
        return value, row_sum(k - k.sum(1, keepdims=True)*p, self.x)

    def curvature(self):
        """For each loss, bound negative Hessian of both loss and negative loss on the full ball."""
        p = self.p0
        q = self.beta + self.alpha*p
        residual = self.x - np.einsum("ij,ijk->ik", p, self.x)[:, None]
        ratio = self.E[:, None]
        rho = np.minimum(1., self.alpha*p/q * ratio)
        V = ratio * np.sum(p*norm(residual, axis=-1)**2, axis=1, keepdims=True)
        U = norm(residual, axis=-1) + self.r*V
        self.B = rho*U
        lower = rho*V
        upper = rho*U**2
        self.upper = upper
        # A logit log q has Hessian between -rho Cov_p and +rho(1-rho)uu^T.
        pairs = self.pairs
        slope = order_envelope(pairs, self.B)
        weight = pairs.weights*expit(-pairs.margin(np.log(q)) + self.r*slope)
        signed = pairs.transpose(-weight)
        pos = np.maximum(signed, 0.)
        neg = np.maximum(-signed, 0.)
        # Every contribution to the true label is negative and every other one positive.
        require(np.all(pos[self.ix] == 0) and not np.any(neg[self.yone == 0]), "coefficient signs")
        return {("nll", 1): upper[self.ix].mean(), ("nll", -1): lower[self.ix].mean(),
                ("pair", 1): np.sum(pos*lower + neg*upper),
                ("pair", -1): np.sum(pos*upper + neg*lower) + .25*(pairs.weights@slope**2)}

    def extreme(self, metric, sign):
        """Sign +1 minimizes, -1 maximizes. Optimization here has hindsight labels."""
        v = np.zeros(768)
        for _ in range(60):
            value, grad = self.fixed_value(v, metric)
            next_v = face(sign*grad, self.r)
            if norm(next_v - v) < 1e-15:
                break
            v = next_v
        value, grad = self.fixed_value(v, metric)
        g = sign*grad
        lam = norm(g)/self.r
        K = self.bnds[metric, sign]
        # Minimise g.d - K/2 ||d||² on the translated ball, without assuming lambda>K.
        gap = g@v + .5*K*(self.r**2 + v@v) + self.r*norm(g + K*v)
        # Concave quadratic support: g.d - K/2||d||² = (g+K v).u - g.v - K/2 (||u||²+||v||²).
        require(gap > -1e-12 and norm(v) <= self.r + 1e-13, "extremum gap")
        return dict(feasible=value, bound=value-sign*(max(gap, 0.)+1e-11),
                    gap=max(gap, 0.), multiplier=lam, curvature=K)

    def mix_slope(self, prior):
        # NLL derivative at zero mixing weight. A positive lower bound forces zero mixing.
        return 1 - (self.E*self.p0[self.ix]/prior[self.y]).mean()

    def anchor_range(self, prior):
        # Interval of d NLL / dt at t=0 for all effective rows in the budget.
        d = (prior - self.yone) / self.n
        mid = (d*self.zc).sum()
        rad = self.r * norm(row_sum(d, self.xc))
        return mid-rad, mid+rad

    def anchor_value(self, prior, t, v, metric="nll"):
        s = self.zc + self.xc @ v
        z = np.log(prior) + t*s
        if metric == "nll":
            c = (softmax(z, axis=1)-self.yone)/self.n
            val = self.nll(log_softmax(z, axis=1))
        else:
            c = self.pairs.transpose(-self.pairs.weights*expit(-self.pairs.margin(z)))
            val = self.pairs.loss(z)
        return val, row_sum(c, self.xc), (c*self.zc).sum()

    def oracle(self, prior, metric="nll", tune_row=True):
        # Perspective coordinates u=t*v. Constraints 0<=t<=1 and ||u||<=t*r form a convex set.
        def solve(t):
            v = np.zeros(768) if tune_row else self.v0
            if tune_row:
                for _ in range(40):
                    _, gu, _ = self.anchor_value(prior, t, v, metric)
                    new = face(gu, self.r)
                    if norm(new - v) < 1.e-14:
                        break
                    v = new
            val, gu, gt = self.anchor_value(prior, t, v, metric)
            d = gt + gu@v
            gap = t*d - min(0., gt-self.r*norm(gu) if tune_row else d)
            return val, d, gap
        t = minimize_line(lambda h: solve(h)[1])
        f, _, gap = solve(t)
        require(gap > -1e-12, "oracle bound")
        return dict(t=t, feasible=f, lower=f-max(0., gap)-1e-11, gap=max(0., gap))

    def direct(self, basis):
        # Zeroth-order, signed finite differences. Probe paired endpoints in the frozen fit graph.
        values = []
        for u in basis.T:
            lo = self.nll(np.log(self.fixed(-self.r*u)[1]))
            hi = self.nll(np.log(self.fixed(self.r*u)[1]))
            values.append(hi-lo)
        return face(basis@np.array(values), self.r-1e-7)

    def adam(self, lr=.05):
        u = self.v0/self.r
        m, b = np.zeros_like(u), np.zeros_like(u)
        for k in range(1, 257):
            g = self.r*self.fixed_value(u*self.r, "nll")[1]
            m = .9*m + .1*g
            b = .999*b + .001*g*g
            u = u - lr*(m/(1-.9**k))/(np.sqrt(b/(1-.999**k))+1e-8)
            u = u/max(1., norm(u))
        return u*(self.r-1e-7)


def load(ref):
    a = Archive(ref/"WSP12/review/source")
    raw = (ref/"R13/native/input/sealed.json").read_bytes()
    require(sha(raw) == PRIOR_SHA, "prior digest")
    sealed = json.loads(raw)
    early = np.array(sealed["pi"])
    require(sealed["adapter"] == sha(a.raw) and sealed["n"] == 177, "prior binding")
    require(sealed["tmax"] < int(np.datetime64("2026-12-01", "ms").astype(int)), "chronology")
    require(np.allclose(early, (np.array([0, 15, 39, 71, 44, 8, 0])+.5)/180.5), "early labels")
    fit = (a.day < a.days[2]) & (a.y >= 0)
    counts = np.bincount(a.y[fit], minlength=7)+.5
    priors = dict(early177=early, fit76=counts/counts.sum(), v8_zero=a.beta/(1-a.alpha))
    panels = dict(fit=Panel(a, fit, fit), val=Panel(a, a.day == a.days[2], fit),
                  test=Panel(a, a.day > a.days[2], fit))
    return a, priors, panels


def missing(a, prior, lb):
    """Compare the static early prior to fixed v8 with all six test labels missing in turn."""
    test = a.day > a.days[2]
    ok, miss = test & (a.y >= 0), test & (a.y < 0)
    q = a.beta + a.alpha*softmax(a.z0, axis=1)
    gap = np.log(prior[a.y[ok]]).sum() - np.log(q[ok, a.y[ok]]).sum()
    x = a.Hcur[miss]
    radius = a.r3
    left = softmax(x @ a.w + a.bias, axis=1)
    diam = norm(x[:, :, None] - x[:, None, :], axis=-1).max((1,2))
    up = a.beta + a.alpha*np.minimum(1., left*np.exp(radius*diam[:, None]))
    priorsum = np.log(prior[a.y[ok]]).sum()
    rows = []
    for max_extremes in range(7):
        def adverse(probs):
            delta = np.log(prior)-np.log(probs)
            mid = delta[:,1:6].min(1)
            return mid.sum() + np.sort(delta.min(1)-mid)[:max_extremes].sum()
        rows.append(dict(max_labels_0_or_6=max_extremes,
                         v8_nll_minus_prior_source_worst=(gap+adverse(q[miss]))/test.sum(),
                         lower_all_rows=(ok.sum()*lb+priorsum+adverse(up))/test.sum()))
    return rows


def edits(a, priors, panels):
    train, val, test = (panels[k] for k in ("fit","val","test"))
    hist = priors["early177"]
    seed = np.random.default_rng(82619)
    basis = np.linalg.svd(train.xc.reshape(-1, 768), full_matrices=False)[2][:32].T
    basis = np.linalg.qr(np.c_[train.x.mean(0).T, basis], mode="reduced")[0][:,:32]
    fixed = a.L-a.P
    sp = Space(a, "row768", 1)
    plan = {"source":train.v0, "parent_row":np.zeros(768),
            "swap_direct":sp.direct()[1], "forward8":train.direct(basis[:,:8]),
            "forward32":train.direct(basis), "adam_005":train.adam(.005), "adam_05":train.adam(.05)}
    plan["reverse32"] = -plan["forward32"]
    for j in range(8):
        # Same prior and same features as forward32, only labels permuted within each training day.
        old = train.ix
        labels = train.y.copy()
        for day in a.days[:2]:
            active = a.day[(a.day < a.days[2]) & (a.y >= 0)] == day
            labels[active] = seed.permutation(train.y[active])
        try:
            train.ix = (train.rows, labels)
            plan[f"shuffled{j}"] = train.direct(basis)
        finally:
            train.ix = old
        plan[f"random{j}"] = face(seed.normal(size=768), a.r3-1.e-7)
    metrics = []
    for name,v in plan.items():
        z, meta = a.preview(fixed, v, a.r3)
        require(meta["n1"] == 0 and meta["n3"] <= 768 and meta["delta3"]/a.B3 <= 1., "scope")
        raw = softmax(z, axis=1)
        logq = np.log(a.beta + a.alpha*raw)
        fit = (a.day < a.days[2]) & (a.y >= 0)
        tst = (a.day > a.days[2]) & (a.y >= 0)
        fy = z[fit].mean(0)
        # Same calibration and same labels across arms. Also report a fixed positive sensitivity.
        summary = {}
        for key, data in panels.items():
            ds = {"fit":fit, "val":a.day == a.days[2], "test":tst}[key]
            nll = data.nll(logq[ds])
            center = z[ds]-fy
            row = center[data.ix]
            slope = lambda t: np.mean(np.sum(softmax(np.log(hist)+t*center, axis=1)*center, axis=1)-row)
            t = minimize_line(slope)
            require(abs(nll-data.fixed_value(v,"nll")[0]) < 1e-7, "F32 readback")
            summary[key+"_nll"] = nll
            summary[key+"_anchor_t"] = t
        for stage in ("fit", "val"):
            require(summary[stage+"_anchor_t"] == 0., "offline optimization did not choose the prior")
        def anchored(t):
            return test.nll(log_softmax(np.log(hist)+t*(z[tst]-fy), axis=1))
        metrics.append(dict(arm=name, words=meta["n3"], row_norm=meta["norm3"],
                            raw_factor_shift=meta["delta3"]/abs(a.B3), sha=meta["candidate"], **summary,
                            test_pair=test.pairs.loss(logq[tst]),
                            test_anchor_frozen=anchored(summary["val_anchor_t"]),
                            test_anchor_alpha=anchored(a.alpha),
                            test_anchor_oracle=anchored(summary["test_anchor_t"])))
    require(a.nundo == len(metrics), "undo")
    group = [row for row in metrics if row["arm"] in ("source","forward8","forward32","adam_005","adam_05")]
    chosen = min(group, key=lambda row:row["val_nll"])
    for row in metrics:
        row["picked_by_val"] = int(row is chosen)
        row["test_nll_gain"] = metrics[0]["test_nll"] - row["test_nll"]
    return metrics


def audit(ref, out):
    a, priors, panels = load(ref)
    out.mkdir(parents=True, exist_ok=True)
    rows, sweeps = [], []
    for phase, panel in panels.items():
        for metric in ("nll", "pair"):
            lo, hi = [panel.extreme(metric, sign) for sign in (1,-1)]
            source = panel.fixed_value(panel.v0, metric)[0]
            rows.append(dict(phase=phase, metric=metric, source=source, lower=lo["bound"],
                             upper=hi["bound"], max_gain=source-lo["bound"], loss_increase=hi["bound"]-source,
                             gap_low=lo["gap"], gap_high=hi["gap"], K_low=lo["curvature"],
                             K_high=hi["curvature"], lm_low=lo["multiplier"], lm_high=hi["multiplier"]))
        for name, prior in priors.items():
            left, right = panel.anchor_range(prior)
            src = panel.oracle(prior, tune_row=False)
            both = panel.oracle(prior, tune_row=True)
            sweeps.append(dict(phase=phase, prior=name, n=panel.n,
                               fixed_prior_nll=-np.log(prior[panel.y]).mean(), mix_slope_min=panel.mix_slope(prior),
                               anchor_slope_min=left, anchor_slope_max=right, t_cal_only=src["t"],
                               optimum_cal_only=src["feasible"], t_joint=both["t"],
                               optimum_joint=both["feasible"], bound_joint=both["lower"],
                               extra_row_gain_max=src["feasible"]-both["lower"]))
    lb = next(r["lower"] for r in rows if r["phase"]=="test" and r["metric"]=="nll")
    missing_rows = missing(a, priors["early177"], lb)
    candidates = edits(a, priors, panels)
    for key, data in [("range", rows), ("oracle", sweeps), ("missing", missing_rows), ("edits", candidates)]:
        dump(out/f"calibrated_{key}.csv",data)
    print("Previews restored",a.nundo)
    print("Chosen on validation",next(row for row in candidates if row["picked_by_val"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("r14", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    audit(args.r14, args.out)
