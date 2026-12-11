"""Post-fit score replay and independent top-1 comparisons. No model updates."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys

import numpy as np
import scipy
from scipy.special import expit, erfc, logit


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SPLITS = ("training", "validation", "public")
ARMS = ("STATIC", "FREE", "DYNAMIC", "DIRECT")
PINS = {
    "label_geometry/RESULT.json": "565211b8dd5ebc648fcbb63914d0d91f1e310d0313e81fd6bae1ae3eb9008be4",
    "label_geometry/SOURCE_MANIFEST.json": "335734627a9dd2a3e0fa7c6a3d4856ac41ff70471175e8762221914ef3465bf8",
    "label_geometry/geometry.npz": "a33bf976b9b7e354805cbb005084a09c7d6b473ea207f6da7a6922c20d597e17",
}
INPUTS = {
    "training/inputs.bin": "d4866dc8681193e065c25e065059455cf07fa7c78d6165668d9b2602acb23bc8",
    "training/labels.u8": "05ba508605b9900deff899fc2589107537449f7f4c091cbdf868cf77725603b7",
    "public_test/inputs.bin": "6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81",
    "public_test/labels.u8": "d7e93d40cd885e86e38e52c18499fb2395f5eb870f49e91b56ab48a0e73c6bb1",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(rel):
    return json.loads((ROOT / rel).read_text())


def require(ok, name):
    if not ok:
        raise ValueError(name)


def maximum(a):
    return float(np.max(np.abs(a)))


def raw_data(folder):
    for name, h in {**PINS, **load("label_geometry/SOURCE_MANIFEST.json")["files"]}.items():
        require(sha(ROOT / name) == h, name)
    for name, h in INPUTS.items():
        require(sha(folder / name) == h, name)
    records = [folder / s for s in ("training", "public_test")]
    x = np.vstack([np.fromfile(r / "inputs.bin", np.uint8, offset=12).reshape(-1, 16) for r in records])
    y = np.concatenate([np.fromfile(r / "labels.u8", np.uint8) for r in records])
    split = np.concatenate([(np.arange(7494) % 5 == 0).astype(int), np.full(3498, 2)])
    require(x.shape == (10992, 16) and y.shape == split.shape, "data shape")
    return x.astype(np.int64), y.astype(int), split


def class_codes(x, y, fit):
    values, counts, sums = [], [], []
    for j in range(10):
        keep = fit & (y == j)
        count = int(keep.sum())
        counts.append(count)
        total = x[keep].sum(0)
        sums.append(total)
        m = (count-keep.astype(int))[:, None]
        excluded = total[None, :]-x*keep[:, None]
        num = np.sum((m*x-excluded)**2, axis=1)
        d = num.astype(np.longdouble)/(160000*m[:, 0]**2)
        values.append(100*np.exp(-6*d))
    v = np.stack(values, axis=1)
    code = np.rint(v).astype(int)
    return code, dict(counts=counts, raw_sums=np.array(sums).tolist(),
                      min_rounding_distance=float(np.min(0.5-np.abs(v-code))),
                      minimum_code=int(code.min()), maximum_code=int(code.max()))


def dictionaries(x, fit, expected):
    centers = np.random.Generator(np.random.PCG64(20261210)).choice(np.where(fit)[0], 192, replace=False)
    require(np.array_equal(centers, expected) and np.all(fit[centers]), "fit-only centers")
    X = x/100
    yield "raw", X
    d = np.empty((len(x), len(centers)))
    for offset in range(0, len(x), 128):
        block = slice(offset, offset+128)
        d[block] = ((x[block, None, :]-x[centers][None, :, :])**2).sum(axis=2)/160000
    yield "rbf", np.column_stack((X, np.exp(-6*d)))
    cdf = np.zeros_like(d)
    for i in range(5):
        gap, time = d+(1+5*i)/25, (5-i)/10
        sd = math.sqrt(2*time)/4
        cdf += (erfc((gap-time/64)/sd)+np.exp(gap/2)*erfc((gap+time/64)/sd))/2
        if i == 0:
            yield "hit", np.column_stack((X, cdf))
    yield "renewal", np.column_stack((X, cdf))


class Reference:
    def __init__(self):
        sys.path.insert(0, str(ROOT))
        from hx_exact_reference import Parameters, boundary, equity
        spec = load("hx_direct_gain_edit/ROSTER.json")["frozen_cost_cell"]
        cases = load("hx_cost_boundary/cases.json")
        cfg = next(row for row in cases["configurations"] if row["name"] == spec["configuration_name"])
        p = Parameters(**dict(cases["base_parameters"], r=3/32, delta=5/64, sigma=.25, recovery=.1,
                              maturity=cfg["maturity"], liquidity=cfg["liquidity"]))
        require((p.gamma, p.eta) == (1.5, 2.), "physical family")
        self.boundary = b = boundary(p)
        self.C = (p.recovery*b/p.maturity-(1-p.tax)*p.coupon-p.p)/p.r
        self.A = (-b-2*self.C)/3.5
        self.D = (-2.5*b-1.5*self.C)/3.5
        disc = math.exp(-p.r*cfg["delay"])
        self.decay = disc*math.exp(-1.5*cfg["reset_gap"])
        self.reset = disc*equity(cfg["reset_gap"], p, b)
        self.left, self.right = spec["cost_threshold_interval"]
        wl, wh = spec["padded_bound_threshold_interval"]
        self.lo = self.fields(self.right)[0]
        self.width = self.fields(self.left)[0]-self.lo
        rho_min = self.fields(wh)[3]
        q_min = 2.5*b*math.exp(wl)/2
        nmax = 2*math.exp(-1.5*(.03-wh))/rho_min
        mmax = 2*2.25*nmax/(q_min*rho_min**2)
        self.ae = 3/(self.width*nmax)
        self.an = 3/(self.width*mmax)
        self.X = .03+.001*np.arange(101)
        self.E = np.array([equity(x, p, b) for x in self.X])
        self.H = np.exp(-1.5*self.X)
        self.grid = np.linspace(0., 1., 4097)
        self.cs = self.invert(self.grid)
        self.d = self.signed_cost(self.cs)
        Q = self.Q(wl)
        P = self.width*self.ae/rho_min
        R = self.an/self.ae*2.25/(rho_min**2*Q)
        lam = self.width*2.25/(rho_min**2*Q)
        self.m2 = P*lam*15/16
        require(self.D > 0 and Q > 1360 and R < .057 and self.m2 < .107
                and np.min(np.diff(self.E)) > 0, "geometry bounds")
        self.info = dict(gamma=p.gamma, eta=p.eta, boundary=b, D=self.D, lo=self.lo, width=self.width,
                         alpha_E=self.ae, alpha_N=self.an, Q_floor=Q, rho_floor=rho_min, R_cap=R,
                         second_derivative_cap=self.m2, table_error_cap=self.m2/(8*4096**2),
                         min_adjacent_E=float(np.min(np.diff(self.E))),
                         H_span=float(np.ptp(self.H)), tau_components_at_0_half_1=self.d[:, ::2048].tolist())

    def fields(self, c):
        B = self.boundary*np.exp(c)
        M = self.A*np.exp(-1.5*c)
        P = self.D*np.exp(2*c)
        rho = 1-self.decay*np.exp(1.5*c)
        derivative = B-1.5*M+2*P
        cost = self.reset-(self.C+B+M+P)-derivative*rho/1.5
        return cost, derivative*np.exp(1.5*c)/1.5, np.exp(1.5*c)/rho, rho

    def Q(self, c):
        return 2.5*self.boundary*np.exp(c)+7*self.D*np.exp(2*c)

    def signed_cost(self, c):
        _, z, n, _ = self.fields(c)
        return np.stack((-self.ae*z, self.an*n))

    def invert(self, v):
        target = self.lo+self.width*v
        lower, upper = np.full_like(v, self.left), np.full_like(v, self.right)
        for _ in range(45):
            mid = (lower+upper)/2
            higher = self.fields(mid)[0] > target
            lower, upper = np.where(higher, mid, lower), np.where(higher, upper, mid)
        return (lower+upper)/2

    def actual(self, A, H, u):
        # Both sides evaluated independently from the fitted optimizer and its lookup table.
        lo, hi = np.full_like(A, self.left), np.full_like(A, self.right)
        for _ in range(45):
            c = (lo+hi)/2
            cost, z, n, _ = self.fields(c)
            v = expit(A+H*(self.ae*u[0]*z-self.an*u[1]*n))
            higher = cost > self.lo+self.width*v
            lo, hi = np.where(higher, c, lo), np.where(higher, hi, c)
        c = (lo+hi)/2
        Z = A-H*(u[:, None, :]*self.signed_cost(c)).sum(axis=0)
        v = expit(Z)
        return c, v, Z, maximum(self.fields(c)[0]-self.lo-self.width*v)

    def midpoint(self, E, H):
        return np.stack((self.ae*E-H*self.d[0, 2048], -H*self.d[1, 2048]))


def compare_rows(Ai, Aj, Hi, Hj, tau, grid):
    # No feedback root, stored threshold or predicted probability is consulted.
    da, dh = Ai-Aj, Hi-Hj
    left, right = da-dh*tau[0], da-dh*tau[-1]
    near = (np.minimum(left, right) <= 1e-10) & (np.maximum(left, right) >= -1e-10) & (dh != 0)
    margin = np.where(abs(left) < abs(right), left, right)
    if np.any(near):
        pivot = Aj[near]-Hj[near]*da[near]/dh[near]
        margin[near] = da[near]-dh[near]*np.interp(expit(pivot), grid, tau)
    return margin, near


def top1(ref, A, H, u):
    require(np.all(u == u[:, :1]), "shortcut needs shared gains")
    tau = u[:, 0]@ref.d
    require(np.min(np.diff(tau)) > 0, "increasing response")
    idx = np.arange(len(A))
    best = np.zeros(len(A), dtype=int)
    count = np.zeros(len(A), dtype=int)
    min_margin = np.full(len(A), np.inf)
    for j in range(1, A.shape[1]):
        diff, near = compare_rows(A[idx, best], A[:, j], H[idx, best], H[:, j], tau, ref.grid)
        best[diff < 0] = j
        count += near
        min_margin = np.minimum(min_margin, np.abs(diff))
    return best, count, min_margin, tau


def ranking(ref, A, H, u, score, v, saved, mid, split, y, codes):
    best, lookups, margin, tau = top1(ref, A, H, u)
    rows = {}
    for k, name in enumerate(SPLITS):
        sel = np.where(split == k)[0]
        stats = dict(rows=len(sel), tournament_pairs=9*len(sel), table_lookups=int(lookups[sel].sum()),
                     tournament_min_margin=float(margin[sel].min()),
                     winner_mismatches=int((best[sel] != v[sel].argmax(1)).sum()),
                     saved_winner_mismatches=int((best[sel] != saved[sel].argmax(1)).sum()),
                     full_pairs=45*len(sel), pair_mismatches=0, pair_ties=0,
                     midpoint_pair_disagreements=0, interior_queries=0, min_margin=float("inf"))
        for i, j in zip(*np.triu_indices(A.shape[1], 1)):
            diff, interior = compare_rows(A[sel, i], A[sel, j], H[sel, i], H[sel, j], tau, ref.grid)
            actual = np.sign(score[sel, i]-score[sel, j])
            stats["pair_mismatches"] += int((np.sign(diff) != actual).sum())
            stats["pair_ties"] += int((actual == 0).sum())
            stats["midpoint_pair_disagreements"] += int((np.sign(mid[sel, i]-mid[sel, j]) != actual).sum())
            stats["interior_queries"] += int(interior.sum())
            stats["min_margin"] = min(stats["min_margin"], float(np.min(abs(diff))))
        stats["midpoint_top1_cases"] = []
        for i in sel[best[sel] != mid[sel].argmax(1)]:
            pair = [int(best[i]), int(mid[i].argmax())]
            stats["midpoint_top1_cases"].append(dict(row=int(i), truth=int(y[i]), true_then_mid=pair,
                root=v[i, pair].tolist(), midpoint=mid[i, pair].tolist(), codes=codes[i, pair].tolist(),
                adjusted=A[i, pair].tolist()))
        stats["pass"] = (stats["winner_mismatches"] == stats["saved_winner_mismatches"] ==
                         stats["pair_mismatches"] == stats["pair_ties"] == 0 and stats["min_margin"] > 1e-9)
        rows[name] = stats
    delta = np.ptp(ref.H)
    return dict(shared_gain=u[:, 0].tolist(), tau_at_0_half_1=tau[::2048].tolist(),
                max_midpoint_logit_error_bound=float(delta*max(tau[-1]-tau[2048], tau[2048]-tau[0])),
                splits=rows, passed=all(x["pass"] for x in rows.values()))


def stationarity(ref, arm, X, W, u, a, v, E, H, c, Y):
    lam = .001
    err = v-Y
    mid_fields = ref.midpoint(E, H)
    if arm == "DIRECT":
        target = 2*Y-1
        cuts = ref.invert(expit(np.array([-1., 1.])))
        B = -H*ref.signed_cost(cuts[Y.astype(int)])
        B[0] += ref.ae*E
        err = a+(u[:, None, :]*B).sum(axis=0)-target
        gu = (B*err).mean(1)+lam*u
        vertices = np.array([[1., 1.], [1., 14.], [14., 1.]])/16
        g = max(0., float(np.max(((u-vertices[:, :, None])*gu).sum(axis=1))))
    else:
        if arm == "DYNAMIC":
            yy = np.where(Y > 0, ref.left, ref.right)
            half, center = (c-yy)/2, (c+yy)/2
            gu = lam*u
            for node, wt in zip(*np.polynomial.legendre.leggauss(10)):
                t = center+node*half
                B = -H*ref.signed_cost(t)
                B[0] += ref.ae*E
                dv = -ref.fields(t)[3]*ref.Q(t)*half/(1.5*ref.width)
                gu += wt*(B*dv).mean(1)
        else:
            gu = (mid_fields*err).mean(1)+lam*u
        g = maximum(gu if arm == "FREE" else u-np.clip(u-gu, 1/16, 7/16))
    return dict(weight_max=maximum(X.T@err/len(Y)+lam*W), gain_diagnostic=g)


def metrics(y, scores, competitors, expected):
    win = scores.argmax(axis=1)
    correct = win == y
    hits = np.bincount(y[correct], minlength=10)
    denom = np.bincount(y, minlength=10)+np.bincount(win, minlength=10)
    f1 = (2*hits/denom).mean()
    brier = np.square(scores-np.eye(10)[y]).sum(axis=1).mean()
    pairs = {}
    for name, alt_scores in competitors.items():
        other = alt_scores.argmax(1)
        disagree = win != other
        pairs[name] = dict(differ=int(disagree.sum()), won=int((correct & disagree).sum()),
                           lost=int(((other == y) & disagree).sum()))
    same = (pairs == expected["pairs"] and len(y) == expected["n"]
            and int(correct.sum()) == expected["correct"]
            and pairs["middle"]["differ"] == expected["middle_disagree"]
            and pairs["affine"]["differ"] == expected["affine_disagree"]
            and abs(f1-expected["macro_f1"]) < 1e-8 and abs(brier-expected["brier"]) < 1e-8)
    return dict(n=len(y), correct=int(correct.sum()), macro_f1=float(f1), raw_brier=float(brier),
                pairs=pairs, passed=bool(same))


def constructions(ref):
    z = np.array([0., 0., 1., 1.]*4)
    centers = np.array([1-z, z, .5*z, .7*z])
    codes = np.rint(100*np.exp(-6*np.square(z-centers).mean(1))).astype(int)
    require(codes[:2].tolist() == [0, 100], "prototype endpoints")
    H = ref.H[codes]
    results = []
    for shift in (-2., 2.):
        h = H[:2][None, :]
        u = np.full((2, 2), .25)
        A = .65*h+shift
        _, v, _, residual = ref.actual(A, h, u)
        mid = A-h*(u[:, 0]@ref.d[:, 2048])
        win = top1(ref, A, h, u)[0]
        results.append(dict(shift=shift, codes=codes[:2].tolist(),
                            raw_logit=(A-.25*ref.ae*ref.E[codes[:2]])[0].tolist(),
                            root=v[0].tolist(), midpoint=mid[0].tolist(),
                            max_residual=residual, shortcut_winner=int(win[0]),
                            passed=bool(win[0] == v.argmax() == int(shift > 0)
                                        and mid.argmax() == 0 and residual < 1e-10)))
    p = np.array([.301, .300, .2, .199])
    u = np.full((2, 4), .25)
    A = logit(p)+H*np.sum(u*ref.signed_cost(ref.invert(p)), axis=0)
    _, v, _, residual = ref.actual(A[None, :], H[None, :], u)
    mid = A-H*(u[:, 0]@ref.d[:, 2048])
    win = top1(ref, A[None, :], H[None, :], u)[0]
    results.append(dict(case="calibrated", codes=codes.tolist(), p=p.tolist(),
                        raw_logit=(A-.25*ref.ae*ref.E[codes]).tolist(), root=v[0].tolist(),
                        midpoint=mid.tolist(), max_residual=residual, shortcut_winner=int(win[0]),
                        passed=bool(maximum(v-p) < 1e-10 and win[0] == v.argmax() == 0 and mid.argmax() == 1)))
    return results


def run(folder):
    x, y, split = raw_data(folder)
    claim = load("label_geometry/RESULT.json")
    require(claim["freeze"] == PINS["label_geometry/SOURCE_MANIFEST.json"] and
            claim["saved_sha256"] == PINS["label_geometry/geometry.npz"], "manifest anchors")
    ref = Reference()
    old = np.load(ROOT/"label_boundary/saved.npz", allow_pickle=False)
    archive = np.load(ROOT/"label_geometry/geometry.npz", allow_pickle=False)
    fit = split == 0
    Y = np.eye(10)[y[fit]]
    codes, prototypes = class_codes(x, y, fit)
    require(np.array_equal(y, old["y"]) and np.array_equal(split, old["split"]), "prior ordering")
    require(np.array_equal(codes, archive["codes"]) and
            [int(codes.min()), int(codes.max())] == claim["range_codes"], "class states")
    E, H = ref.E[codes], ref.H[codes]
    midcols = ref.midpoint(E, H)
    diagnostics, models, previous = {}, {}, {}
    baselines = dict(zip(old["names"], old["v"], strict=True))
    for name, X in dictionaries(x, fit, claim["centers"]):
        xm = X[fit].astype(np.longdouble)
        mean, sd = np.mean(xm, axis=0).astype(float), np.std(xm, axis=0).astype(float)
        require(np.all(sd > 0), "feature rank")
        diagnostics[name] = dict(mean_error=maximum(mean-old["mean_"+name]),
                                 sd_error=maximum(sd-old["sd_"+name]))
        X = np.column_stack(((X-mean)/sd, np.ones(len(X))))
        competitors = {}
        for arm in ("RIDGE", "BCE"):
            tag = name+"_"+arm
            v = expit(np.einsum("ij,jk->ik", X, old["W_"+tag], optimize=False))
            previous[tag] = dict(max_error=maximum(v-baselines[tag]),
                                 top_diff=int((v.argmax(1) != baselines[tag].argmax(1)).sum()))
            competitors[arm] = v
        for arm in ARMS:
            tag = name+"_"+arm
            report = claim["models"][tag]
            W, u, saved = (archive[t+"_"+tag] for t in ("W", "u", "v"))
            require(np.array_equal(u, report["gains"]) and np.isfinite(W).all(), tag+" gains")
            if arm in ("STATIC", "DYNAMIC"):
                require(u.min() >= 1/16 and u.max() <= 7/16, tag+" box")
            if arm == "DIRECT":
                require(u.min() >= 1/16 and u.sum(axis=0).max() <= 15/16, tag+" triangle")
            a = np.einsum("ij,jk->ik", X, W, optimize=False)
            A = a+ref.ae*E*u[0]
            mid = a+(u[:, None, :]*midcols).sum(axis=0)
            row = {"gains": u.tolist()}
            if arm in ("DYNAMIC", "DIRECT"):
                c, v, Z, res = ref.actual(A, H, u)
                row.update(max_threshold_error=maximum(c-archive["c_"+tag]), max_cost_residual=res)
                if np.all(u == u[:, :1]):
                    row["comparison"] = ranking(ref, A, H, u, Z, v, saved, mid, split, y, codes)
                else:
                    require(arm != "DYNAMIC", tag+" heterogeneous")
            else:
                v, c = expit(mid), np.zeros_like(a)
            row["stationarity"] = stationarity(ref, arm, X[fit], W, u, a[fit], v[fit],
                                                E[fit], H[fit], c[fit], Y)
            row["max_response_error"] = maximum(v-saved)
            row["top1_mismatches"] = int((v.argmax(1) != saved.argmax(1)).sum())
            rows = row["splits"] = {}
            for k, part in enumerate(SPLITS):
                sel = split == k
                rivals = {key: arr[sel] for key, arr in dict(competitors, affine=a, middle=mid).items()}
                rows[part] = metrics(y[sel], v[sel], rivals, report[part])
            competitors[arm] = v
            row["passed"] = bool(max(row["stationarity"].values()) < 1e-5
                and row["max_response_error"] < 1e-8 and row["top1_mismatches"] == 0
                and row.get("max_threshold_error", 0) < 1e-8 and row.get("max_cost_residual", 0) < 1e-8
                and row.get("comparison", {}).get("passed", True) and all(s["passed"] for s in rows.values()))
            models[tag] = row
    examples = constructions(ref)
    good = (set(models) == set(claim["models"]) and len(models) == 16
            and all(row["passed"] for row in models.values())
            and all(v["max_error"] < 1e-8 and v["top_diff"] == 0 for v in previous.values())
            and all(max(v.values()) < 1e-10 for v in diagnostics.values())
            and all(v["passed"] for v in examples))
    return dict(schema="hepta.hcsn.geometry_review.v1", passed=good, script_sha256=sha(Path(__file__)),
                protocol_sha256=sha(HERE/"PROTOCOL.md"), input_pins=PINS, data_pins=INPUTS,
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                prototypes=prototypes, matching_codes=int(codes.size), matching_fit_centers=len(claim["centers"]),
                physics=ref.info, design_errors=diagnostics, prior=previous, models=models,
                counterexamples=examples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--out")
    args = parser.parse_args()
    if args.out and (Path(args.out).name != args.out or (HERE / args.out).exists()):
        raise ValueError("use an unused local filename")
    result = run(args.data_dir)
    payload = json.dumps(result, indent=2, allow_nan=False)
    if args.out:
        with (HERE / args.out).open("x") as f:
            f.write(payload+"\n")
    else:
        print(payload)
    if not result["passed"]:
        raise SystemExit(1)
