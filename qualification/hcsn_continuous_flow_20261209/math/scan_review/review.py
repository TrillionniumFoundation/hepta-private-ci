"""Independent PenDigits forward, inverse and rank checks. No training imports."""
import os
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
from pathlib import Path
import sys
import json
import argparse
import numpy as np
from scipy.special import expit

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE/"matched_baselines"))
import audit
from interleave_audit import ScalarReference

ARMS = ("Flow", "NoWait", "NoValue", "LastHX", "LastSigmoid", "RBF", "Gate", "Constant")
SEEDS = (123, 456, 789)
GRID = np.linspace(0., 4., 16385)
TIME = np.arange(1, 9)
absmax = lambda arr: float(np.max(np.abs(arr)))


def centers(x, y, seed):
    """Use integer rational centroids on original decimated input bytes."""
    rng = np.random.default_rng(seed)
    centers = []
    nearest_ties = 0
    for c in range(10):
        rows = np.rint((1+x[y == c].reshape(-1, 16))*50).astype(np.int64)
        num = rows[rng.choice(len(rows), 14, replace=False)]
        den = np.ones(14, dtype=np.int64)
        for _ in range(8):
            delta = rows[:, None]*den[:, None]-num
            d2 = (delta**2).sum(-1)/den**2
            win = d2.argmin(axis=1)
            nearest_ties += int(np.sum((d2 == d2.min(1)[:, None]).sum(-1)>1))
            for k in range(14):
                pts = rows[win == k]
                if len(pts):
                    num[k] = pts.sum(0)
                    den[k] = len(pts)
        centers.append(num/den[:, None]/50-1)
    return np.concatenate(centers).reshape(-1, 8, 2), nearest_ties


def scan(a, b):
    """Hillis–Steele scan of scalar affine maps from zero, last axis is time."""
    stride = 1
    while stride < a.shape[-1]:
        aa, bb = a.copy(), b.copy()
        bb[..., stride:] += a[..., stride:] * b[..., :-stride]
        aa[..., stride:] *= a[..., :-stride]
        a, b = aa, bb
        stride *= 2
    return b


def wait(prob, delay):
    """Independent matrix prefix product over refractory countdown states."""
    if not delay:
        return prob
    M = np.zeros(prob.shape+(delay+1, delay+1))
    M[..., 0, 0] = 1.-prob
    M[..., delay, 0] = prob
    i = np.arange(delay)
    M[..., i, i+1] = 1
    r = 1
    while r < prob.shape[-1]:
        M[..., r:, :, :] = M[..., r:, :, :] @ M[..., :-r, :, :]
        r *= 2
    assert np.min(M) >= 0 and absmax(M.sum(-2)-1.) < 1.e-11
    return M[..., delay, 0]


def sequential(prob, value, delay):
    p, h = np.zeros_like(prob), np.zeros_like(prob)
    for i in range(prob.shape[-1]):
        p[..., i] = prob[..., i]*(1.-p[..., max(0, i-delay):i].sum(-1))
        h[..., i] = (1.-p[..., i])*h[..., i-1]+p[..., i]*value[..., i]
    return p, h


def table_verify(tab):
    reference = ScalarReference()
    d = np.linspace(0., 4., len(tab)*2-1)
    a = 2.-6*d
    y, f = reference.cell(a, expit(-a), .25, .25)
    z = np.column_stack([y, f, np.tanh(.5*a), expit(a)])
    err_node = np.max(abs(z[::2]-tab), axis=0)
    err_mid = np.max(abs(z[1::2]-(tab[:-1]+tab[1:])/2), axis=0)
    assert np.all(np.diff(tab, axis=0)<0)
    assert max(err_node)<1.e-9 and max(err_mid)<1.e-7
    assert np.min(tab[:, 1])>.06 and np.max(tab[:, 1])<.7
    return dict(reference_roots=reference.total_roots, root_residual=reference.residual,
                spline_probes_max=reference.spline_error, node_absmax=err_node.tolist(),
                mid_absmax=err_mid.tolist(), min_knot_drop=(-np.diff(tab, axis=0)).min(0).tolist(),
                max_knot_2nd_diff_over_hsq=(abs(np.diff(tab, n=2, axis=0))*4096**2).max(0).tolist(),
                first=tab[0].tolist(), last=tab[-1].tolist())


def synthetic(tab):
    d = np.zeros((2, 8))
    d[0, 1], d[1, 6] = 1., 1.
    d = np.cumsum(d, axis=1)/TIME
    y = np.interp(d, GRID, tab[:, 0])
    f = np.interp(d, GRID, tab[:, 1])
    out = dict(d=d.tolist(), last_hx=y[:, -1].tolist(), by_delay={})
    rng = np.random.default_rng(20261210)
    prob = rng.uniform(.06, .70, (12, 1025))
    val = rng.uniform(-1., 1., prob.shape)
    for delay in [0, 1, 2, 3, 5, 8]:
        p, h = sequential(f, y, delay)
        q = wait(prob, delay)
        u = scan(1.-q, q*val)
        q0, u0 = sequential(prob, val, delay)
        assert max(absmax(q-q0), absmax(u-u0))<1e-11
        assert abs(h[0, -1]-h[1, -1])>1e-6
        out["by_delay"][str(delay)] = dict(h_last=h[:, -1].tolist(), p_last=p[:, -1].tolist(),
                                        random_p_err=absmax(q-q0), random_h_err=absmax(u-u0))
    return out


def condition(mat):
    s = np.linalg.svd(mat, compute_uv=False)
    return dict(rank=int(np.sum(s>max(mat.shape)*np.finfo(float).eps*s[0])),
                largest=float(s[0]), smallest=float(s[-1]), kappa=float(s[0]/s[-1]))


def inversion(p):
    """From a row of ||X-P_j||^2 recover X, provided centered P is full rank."""
    P = p-p.mean(0)
    K = np.linalg.pinv(P).T
    psq = (p**2).sum(1)
    def evaluate(normsq):
        b = .5*(psq-normsq)
        return (b-b.mean(1, keepdims=True)) @ K
    return evaluate, condition(P)


def features(x, proto, tab):
    merged, rank = inversion(proto.reshape(-1, 16))
    split = [inversion(proto[:, t]) for t in range(8)]
    assert rank['rank']==16 and all(r["rank"]==2 for _,r in split)
    n = len(x)
    H = {arm:np.empty((n, len(proto))) for arm in ARMS}
    inv = dict(p_trace=0., LastHX=0., LastSigmoid=0., RBF=0.)
    largest_d = 0.
    for i in range(0, n, 128):
        r = slice(i, i+128)
        X = x[r]
        d = np.cumsum(np.sum((X[:, None]-proto)**2, axis=-1), axis=-1)/(2*TIME)
        assert np.min(d)>=0. and np.max(d)<=4.
        largest_d = max(largest_d, float(np.max(d)))
        j = np.minimum(np.floor(4096*d).astype(int), 16383)
        z = tab[j]+(4096*d-j)[..., None]*(tab[j+1]-tab[j])
        y, f, u, s = z.transpose(3, 0, 1, 2)
        p = scan(-f, f)
        q = scan(-s, s)
        C = np.full_like(f, .3)
        for arm, event, data in [('Flow', p, y), ('NoWait', f, y), ('NoValue', p, u),
                               ('Gate', q, u), ('Constant', scan(-C, C), y)]:
            H[arm][r] = scan(1.-event, event*data)[..., -1]
        H['RBF'][r] = np.exp(-1.5*d[..., -1])
        for name, col in [('LastHX', 0), ('LastSigmoid', 2)]:
            H[name][r] = z[..., -1, col]
            dist = np.interp(H[name][r], tab[::-1, col], GRID[::-1])
            inv[name] = max(inv[name], absmax(merged(16*dist)-X.reshape(-1, 16)))
        inv['RBF'] = max(inv['RBF'], absmax(merged(-16*np.log(H['RBF'][r])/1.5)-X.reshape(-1, 16)))
        fhat = p.copy()
        fhat[..., 1:] /= 1.-p[..., :-1]
        prefix = 2*TIME*np.interp(fhat, tab[::-1, 1], GRID[::-1])
        increments = np.diff(prefix, axis=-1, prepend=0.)
        for t, (invert, _) in enumerate(split):
            inv['p_trace'] = max(inv['p_trace'], absmax(invert(increments[..., t])-X[:, t]))
    return H, dict(full_descriptors=rank, per_frame=[r for _,r in split],
                   inverse_coordinate_absmax=inv, maximum_d=largest_d)


def ordered_centers(x, y, seed):
    """Reproduce row-major F64 additions and audit rational ties on this path."""
    rng = np.random.default_rng(seed)
    centers = []
    ties = []
    for c in range(10):
        rows = x[y == c].reshape(-1, 16)
        raw = np.rint((1+rows)*50).astype(np.int64)
        idx = rng.choice(len(rows), 14, replace=False)
        mu = rows[idx]
        num = raw[idx]
        den = np.ones(14, dtype=np.int64)
        for iteration in range(8):
            d = np.zeros((len(rows), len(mu)))
            for k in range(16):
                diff = rows[:, None, k]-mu[:, k]
                d += diff*diff
            win = d.argmin(1)
            d2 = ((raw[:, None]*den[:, None]-num)**2).sum(-1)/den**2
            # Non-ties have separations well beyond the rational-distance conversion ULP.
            best = d2 == d2.min(1)[:, None]
            assert np.all(best[np.arange(len(rows)), win])
            for i in np.where(best.sum(1)>1)[0]:
                pair = np.flatnonzero(best[i])
                k0 = pair[0]
                sq = ((raw[i]*den[:, None]-num)**2).sum(1)
                for j in pair:
                    assert int(sq[j])*int(den[k0])**2==int(sq[k0])*int(den[j])**2
                ties.append([c, iteration+1, int(i), pair.tolist(), int(win[i])])
            for k in range(14):
                keep = win == k
                if keep.any():
                    mu[k] = np.add.accumulate(rows[keep], axis=0)[-1]/keep.sum()
                    num[k], den[k] = raw[keep].sum(0), keep.sum()
        centers.append(mu)
    return np.concatenate(centers).reshape(-1, 8, 2), ties


def replay_fit(H, y, split):
    A = H[split == 0]
    center = A.mean(0)
    scale = np.sqrt(np.mean((A-center)**2, axis=0))
    assert min(scale)>0
    Z = (A-center)/scale
    Y = 2*np.eye(10)[y[split == 0]]-1.
    targets = Y.mean(0)
    k = A.shape[1]
    Xaug = np.vstack([Z, np.eye(k)*np.sqrt(len(A)*.001)])
    Yaug = np.vstack([Y-targets, np.zeros((k, 10))])
    slope, _, rank, _ = np.linalg.lstsq(Xaug, Yaug, rcond=None)
    assert rank==k
    W = slope/scale[:, None]
    b = targets-center@W
    return W, b, H@W+b, condition(Z)


def metrics(score, y, split):
    pred = score.argmax(1)
    out = {}
    for k, block in enumerate(['fit','validation','public']):
        yt, yp = y[split==k], pred[split==k]
        f1 = [2.*np.sum((yt==j)&(yp==j))/((yt==j).sum()+(yp==j).sum()) for j in range(10)]
        out[block] = dict(n=len(yt), correct=int(np.sum(yt==yp)), macro_f1=float(np.mean(f1)))
    return out


def cert(score, w, eps):
    """Rows robust to any per-feature error with fixed model slopes."""
    win = score.argmax(1)
    delta = np.abs(w[:, :, None]-w[:, None, :]).sum(axis=0)
    gaps = score[np.arange(len(win)), win, None]-score
    gaps[np.arange(len(win)), win] = np.inf
    return dict(feature_eps=float(eps), guaranteed=int(np.all(gaps>eps*delta[win], axis=1).sum()),
                n=len(win), smallest_score_margin=float(np.min(gaps)))


def run(inputs, folder):
    x, y, split = audit.load_data(inputs)
    fit = split==0
    archive = audit.read(folder/"RESULT.json")
    bank = folder/"bank.npz"
    assert archive["weights_sha"]==audit.digest(bank)
    data = np.load(bank, allow_pickle=False)
    tab = data['table']
    assert tab.shape==(16385,4)
    out = dict(origin={k:audit.digest(folder/k) for k in ["RESULT.json", "bank.npz", "setup.json"]},
               inputs=audit.FILES, table=table_verify(tab), synthetic=synthetic(tab), seeds={}, arms={})
    for seed in SEEDS:
        p, ties = ordered_centers(x[fit], y[fit], seed)
        err = absmax(p.reshape(-1, 16)-data[f'{seed}_proto'])
        assert err<1e-13, (seed,err)
        rational, nties = centers(x[fit], y[fit], seed)
        changes = np.where(abs(rational-p).max(axis=(1,2))>1e-13)[0]
        H, rank = features(x, p, tab)
        details = dict(center_absmax=err, ordered_ties=ties, rational_path_ties=nties,
                       rational_tiebreak_changed_centers=changes.tolist(),
                       rational_difference_absmax=absmax(rational-p), **rank)
        out["seeds"][str(seed)] = details
        Hsmall = features_selected(x, rational[changes], tab) if changes.size else {}
        for arm in ARMS:
            key = f"{arm}_{seed}"
            W, b, A = [data[key+"_"+field] for field in ('W','b','score')]
            Wa, ba, B, cond = replay_fit(H[arm], y, split)
            F = H[arm]@W+b
            scores = metrics(B, y, split)
            for block, stats in scores.items():
                prior = archive["models"][key][block]
                assert stats['n']==prior['n'] and stats['correct']==prior['correct']
                assert abs(stats['macro_f1']-prior['macro_f1'])<1e-13
            row = dict(standardized_fit=cond, W_absmax=absmax(W-Wa), b_absmax=absmax(b-ba),
                       replay_score_absmax=absmax(A-F), refit_score_absmax=absmax(A-B),
                       replay_changed=int(np.sum(A.argmax(1)!=F.argmax(1))),
                       refit_changed=int(np.sum(A.argmax(1)!=B.argmax(1))), metrics=scores)
            assert row["replay_changed"]==row["refit_changed"]==0
            assert max(row["replay_score_absmax"],row["refit_score_absmax"])<1e-8
            assert cond['rank']==140
            if arm in ['Flow','NoWait','LastHX']:
                # Conditional node-error allowance, separate from the interpolation proof.
                ey = 25./8/4096**2+1e-9
                ef = 13./8/4096**2+1e-9
                eps = ey+16*ef/.3 if arm=='Flow' else (ey+16*ef if arm=='NoWait' else ey)
                row['fixed_W_stability'] = cert(A, W, eps)
            H_alt = H[arm].copy()
            if changes.size:
                H_alt[:, changes] = Hsmall[arm]
            _, _, alt, _ = replay_fit(H_alt, y, split)
            row["alternative_rational_tie_first"] = dict(public=metrics(alt,y,split)["public"],
                changed_public=int((A[split==2].argmax(1)!=alt[split==2].argmax(1)).sum()))
            out["arms"][key] = row
        print(f"seed {seed} all 8 arms verified", flush=True)
    out["n_scores"] = int(len(x)*len(out["arms"])*10)
    out["n_predictions"] = int(len(x)*len(out["arms"]))
    return out


def features_selected(x, proto, tab):
    """Extra sensitivity analysis only on centers altered by exact tie handling."""
    d = np.cumsum(np.sum((x[:, None]-proto)**2, axis=-1), axis=-1)/(2*TIME)
    y, f, u, s = [np.interp(d, GRID, v) for v in tab.T]
    H = dict(RBF=np.exp(-1.5*d[..., -1]), LastHX=y[..., -1], LastSigmoid=u[..., -1])
    for arm, prob, value in [('Flow',f,y),('NoWait',f,y),('NoValue',f,u),('Gate',s,u),
                             ('Constant',np.full_like(f,.3),y)]:
        p = prob if arm=='NoWait' else scan(-prob, prob)
        H[arm] = scan(1.-p, p*value)[..., -1]
    return H


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = run(args.inputs, args.archive)
    with args.output.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)

