"""Independent implementation of Yao v4 Appendix A, B.3. No clean network import."""
import os
for env in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[env] = '1'
import numpy as np
from scipy.optimize import minimize

EPS = 1e-8
KEYS = ('w1', 'w2')
SUPERVISED = ('o4', 'nag', 'soft', 'nagsoft', 'hard', 'bp')
METHODS = ('raw', 'mid', 'lower', 'greedy', 'anchor', 'strict') + SUPERVISED


def check(ok, label):
    if not ok:
        raise ValueError(label)


def ratios(w):
    """Rows are matrices, columns are magnitude & row-norm ratios."""
    out = []
    for k in KEYS:
        m = w[k]
        n = np.linalg.norm(m, axis=1)
        out.append([abs(m).max()/max(1e-12, np.median(abs(m))),
                    n.max()/max(1e-12, np.median(n))])
    return np.array(out)


def locate(w, mode, anchor=None):
    r = ratios(w)
    if mode == 'anchor':
        check(anchor is not None and anchor.shape == r.shape, 'missing baseline')
        base = anchor
    elif mode == 'mid':
        base = np.median(r, axis=0)
    else:
        base = np.sort(r, axis=0)[(len(r)-1)//2]
    score = (r / np.maximum(1.e-12, base)).max(axis=1)
    return KEYS[int(score.argmax())], score


def clip(w, k, tau=10., bound=2.5):
    med = np.median(abs(w[k]))
    if med < 1e-12:
        return w.copy()
    v = np.clip(w[k], -tau*med, tau*med)
    row = np.linalg.norm(v, axis=1)
    cap = bound*np.median(row)
    changed = row > cap
    v[changed] *= (cap / row[changed])[:, None]
    return {**w, k: v}


def shift_score(x, moments):
    return float(np.mean((x.std(0)/(moments[1] + EPS) - 1)**2)**.5)


def align(w, x, moments):
    g = moments[1]/(x.std(0) + EPS)
    c = moments[0] - g*x.mean(0)
    return {**w, 'w2': w['w2'] * g, 'b2': w['b2'] + w['w2'] @ c}


def augment(x):
    return np.column_stack((x, np.ones(len(x))))


def stats(x, y, w0, reverse=False):
    """B.3. Fixed-reference residuals and sufficient statistics in stream order."""
    g = np.zeros((x.shape[1], x.shape[1]))
    m = np.zeros_like(w0)
    ids = list(range(0, len(x), 7))
    for i in ids[::-1] if reverse else ids:
        a, b = x[i:i+7], y[i:i+7]
        g += a.T @ a
        m += (b - a @ w0.T).T @ a
    return g / len(x), m / len(x)


def solve(x, y, p, w0, method):
    """Ordinary or protected O4 on a bias-augmented readout."""
    check(method in SUPERVISED[:-1], 'solver')
    n = x.shape[1]
    g, m = stats(x, y, w0)
    g2, m2 = stats(x, y, w0, True)
    joint = (x.T @ x / len(x), (y - x @ w0.T).T @ x / len(x))
    lam = max(1e-5, .02 * np.trace(g) / n)
    eye = np.eye(n)
    reg = eye*lam
    if method in ('soft','nagsoft'):
        reg += p.T @ p / len(p)
    h = g + reg
    info = dict(ridge=float(lam), steps=0, cut_rank=0)
    if method == 'hard':
        _, s, vt = np.linalg.svd(p, full_matrices=False)
        basis = vt[s >= .05*s[0]].T
        proj = eye - basis @ basis.T
        h = proj @ g @ proj + reg
        rhs = m @ proj
        d = np.linalg.solve(h, rhs.T).T @ proj
        alt = np.linalg.solve((g @ proj + reg).T, rhs.T).T
        info.update(cut_rank=int(basis.shape[1]), leak=float(np.linalg.norm(d @ basis)),
                    eq10=float(np.max(abs(d-alt))))
    elif method.startswith('nag'):
        eig = np.linalg.eigvalsh(h)
        a, b = np.sqrt(eig[0]), np.sqrt(eig[-1])
        momentum = (b-a)/(b+a)
        d = np.zeros_like(w0)
        z = d.copy()
        for _ in range(4096):
            new = z - (z @ h - m) / eig[-1]
            z, d = new + momentum*(new-d), new
        # Offline numerical check only. The optimizer sees gradients, not the solution.
        info.update(steps=4096, vs_closed=float(np.max(abs(d-np.linalg.solve(h, m.T).T))),
                    stationarity=float(np.max(abs(d@h - m))))
    else:
        d = np.linalg.solve(h, m.T).T
        direct = np.linalg.solve(joint[0]+reg, joint[1].T).T
        rev = np.linalg.solve(g2+reg, m2.T).T
        info.update(vs_joint=float(np.max(abs(d-direct))), vs_reverse=float(np.max(abs(d-rev))),
                    stationarity=float(np.max(abs(d@h-m))))
    info.update(norm=float(np.linalg.norm(d)), target_rms=float(np.mean((x @ (w0+d).T-y)**2)**.5),
                keep_rms=float(np.mean((p @ d.T)**2)**.5))
    return d, info


def score_term(pred, target, legal):
    resid = (pred[:, :3]-target[:, :3])*legal[:, 1:4]
    a = np.tanh(pred[:, 3]*.5)
    b = np.tanh(target[:, 3]*.5)
    coeff = legal[:, 4:6].sum(1)
    err = a-b
    val = (np.sum(resid**2) + coeff @ (err**2))/(2*len(err))
    grad = np.column_stack((resid, coeff*err*(1-a*a)*.5))/len(err)
    return val, grad


def train(x, y, p, w0, masks):
    """BP through both legal terminal scores and all legal continuation scores."""
    lam = max(1e-5, .02 * (x*x).sum()/x.size)
    base = p @ w0.T
    def loss(flat):
        d = flat.reshape(w0.shape)
        target, g = score_term(x @ (w0+d).T, y, masks[0])
        keep, gk = score_term(p @ (w0+d).T, base, masks[1])
        val = target + keep + .5*lam*(flat @ flat)
        return val, (g.T @ x + gk.T @ p + lam*d).ravel()
    start = np.zeros(w0.size)
    opt = minimize(loss, start, method='L-BFGS-B', jac=True,
                   options=dict(maxiter=256, ftol=1e-14, gtol=1e-10))
    d = opt.x.reshape(w0.shape)
    return d, dict(ridge=float(lam), before=float(loss(start)[0]), after=float(opt.fun),
                   steps=int(opt.nit), success=bool(opt.success), norm=float(np.linalg.norm(d)),
                   grad_inf=float(np.max(abs(opt.jac))),
                   target_rms=float(np.mean((x @ (w0+d).T-y)**2)**.5),
                   keep_rms=float(np.mean((p @ d.T)**2)**.5))


def readout(w, x, y, p, masks, method):
    a, keep = augment(x), augment(p)
    w0 = np.column_stack((w['w2'], w['b2']))
    if method == 'bp':
        d, info = train(a, y, keep, w0, masks)
    else:
        d, info = solve(a, y, keep, w0, method)
    check(np.isfinite(d).all(), 'nonfinite edit')
    return {**w, 'w2': w['w2']+d[:, :-1], 'b2': w['b2']+d[:, -1]}, info


def admit(old, new, minimum, strict=False, start=None):
    """Stage 4 uses validation only. Boolean arrays are correctness indicators."""
    delta = new[0].astype(float) - old[0]
    gain = float(delta.mean())
    z = float(gain / (delta.std(ddof=1)/np.sqrt(len(delta))+EPS))
    retention = float(new[1].mean() - old[1].mean())
    ok = gain >= minimum and z >= 1. and retention >= -.03
    if strict:
        ok = ok and not np.any(old[1] & ~new[1]) and not np.any(start[1] & ~new[1])
    return bool(ok), dict(gain=gain, z=z, retention=retention,
                          lost=int((old[1] & ~new[1]).sum()))


def route(w, method, diagnostic, reference, validate, anchor=None, labels=None, keep=None, masks=None):
    """S2 specialized to no contrast pairs. Optional labels change O3 to O4."""
    check(method in METHODS and (labels is not None) == (method in SUPERVISED), 'method interface')
    k, scores = locate(w, method, anchor)
    anomaly = bool(scores.max() > 4)
    start = validate(w)
    current, metrics = w, start
    trail, accepted = [], []
    out = dict(scores=scores.tolist(), top=k, health=float(start[0].mean()), log=trail)

    def attempt(name, new, minimum):
        nonlocal current, metrics
        values = validate(new)
        ok, info = admit(metrics, values, minimum, method == 'strict', start)
        trail.append(dict(op=name, passed=ok, **info))
        if ok:
            current, metrics = new, values
            accepted.append(name)

    def done():
        out.update(final=float(metrics[0].mean()), keep=float(metrics[1].mean()),
                   accepted=accepted, original_keep=float(start[1].mean()),
                   lost_total=int((start[1] & ~metrics[1]).sum()))
        return current, out

    if method == 'raw':
        return done()
    if anomaly:
        attempt('O1', clip(current, k), .01)
    if metrics[0].mean() >= .95:
        return done()
    x = diagnostic(current)
    shift = shift_score(x, reference)
    out['shift'] = shift
    if labels is None:
        if shift > .08:
            attempt('O3', align(current, x, reference), .005)
    else:
        revised, info = readout(current, x, labels, keep(current), masks, method)
        out['solve'] = info
        attempt('O4' if method != 'bp' else 'BP', revised, .005)
    if metrics[0].mean() < .95 and anomaly and shift > .08 and method != 'greedy':
        c = clip(w, k)
        pairs = [('13', align(c, diagnostic(c), reference)),
                 ('31', clip(align(w, diagnostic(w), reference), k))]
        best = float(metrics[0].mean())
        for name, cand in pairs:
            values = validate(cand)
            ok, info = admit(start, values, .005, method == 'strict', start)
            if method == 'strict' and np.any(metrics[1] & ~values[1]):
                ok = False
            trail.append(dict(op=name, passed=ok, **info))
            if ok and values[0].mean() > best:
                best, winner = float(values[0].mean()), (name, cand, values)
        if best > metrics[0].mean():
            name, current, metrics = winner
            accepted[:] = [name]
    return done()
