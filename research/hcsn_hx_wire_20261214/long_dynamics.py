"""Bounded volume, fixed points and zero-feature continuation of dense HX cells.

OPENBLAS_NUM_THREADS=1 python3 long_dynamics.py --audio ../audio > long_dynamics.json
The proof checks use integer intervals. Rollouts and QR are diagnostics only.
"""
from argparse import ArgumentParser
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json

import numpy as np

import flow
from hx_crossing import I, S, check, exp


HERE = Path(__file__).resolve().parent
N, GRID = 16, 1024
D, G, BETA = I(32, 100), I(65, 100), I(8, 10)
H, RATE, DRIVE = I(38, 100), I(4, 10), I(45, 100)
R, F = I(26, 10), I(35, 100)
B = 1 - H*RATE
ONE, ZERO = I(1), I(0)
RADIUS = S // 10**12


def dyadic(v):
    return I(*float(v).as_integer_ratio())


def hull(a, b):
    return I.raw(min(a.lo, b.lo), max(a.hi, b.hi))


def magnitude(x):
    return max(abs(x.hi), abs(x.lo))


@lru_cache(None)
def polynomials(ch, i):
    """Enclose both continuous Hermite and stored cubics, in normalized offsets."""
    spline = (flow._CALL, flow._PANIC)[ch]
    check(spline.x[i] == i/GRID and spline.x[i+1] == (i+1)/GRID, "grid mismatch")
    y, z = (dyadic(q) for q in spline.c[3, i:i+2])
    m, n = (dyadic(q)/GRID for q in spline.c[2, i:i+2])
    ideal = (y, m, 3*(z-y)-2*m-n, 2*(y-z)+m+n)
    actual = tuple(dyadic(spline.c[3-j, i])/GRID**j for j in range(4))
    return tuple(hull(u, v) for u, v in zip(ideal, actual))


def controls(q):
    a, b, c, e = q
    values = [a, a+b/3, a+(2*b+c)/3, a+b+c+e]
    deriv = [GRID*b, GRID*(b+c), GRID*(b+2*c+3*e)]
    return values, deriv


def coefficients(dc, dp):
    return 1 - H*(1+BETA*dc+G*dp), H*RATE*G*dp


def global_checks():
    """Bernstein hulls and 2-by-2 weighted Euclidean contraction test."""
    vals, first, second, volume = [], [], [], []
    for i in range(5*GRID//2):
        c, dc = controls(polynomials(0, i))
        p, dp = controls(polynomials(1, i))
        vals.extend(c+p)
        for cx, px in zip(dc, dp):
            a, b = coefficients(cx, px)
            first.append(a)
            second.append(b)
            volume.append(F*(B*a-H*b))
    for seq, lo, hi in [(vals, 0, S),
                        (first, 538*S//1000, 757*S//1000),
                        (second, -156*S//1000, S//10**12),
                        (volume, 160*S//1000, 246*S//1000)]:
        check(min(v.lo for v in seq) >= lo and max(v.hi for v in seq) <= hi, "global bounds")
    q = I(918, 1000)
    for a in [I(538, 1000), I(757, 1000)]:
        for b in [I(-156, 1000), I(1, 10**12)]:
            # q^2 I - M^T M, M = [[a, h/2], [2b, B]]
            u, v, w = q*q-a*a-4*b*b, -a*H/2-2*b*B, q*q-H*H/4-B*B
            check(u.lo > 0 and (u*w-v*v).lo > 0, "weighted block norm")
    return {name: [str(min(v.lo for v in seq)), str(max(v.hi for v in seq))]
            for name, seq in zip(("channels", "A", "B_x", "det_per_cell"),
                                 (vals, first, second, volume))}


def forces_box(x):
    check(x.lo > 0, "fixed point outside positive half-line")
    i = x.lo*GRID//S
    check(i == x.hi*GRID//S and i < 5*GRID//2, "box crosses a knot")
    t = GRID*x-i
    def evaluate(ch):
        a, b, c, e = polynomials(ch, i)
        return a+t*(b+t*(c+t*e)), GRID*(b+t*(2*c+3*t*e))
    (c, dc), (p, dp) = evaluate(0), evaluate(1)
    return c, p, dc, dp


C0, P0, _, _ = forces_box(D)
C0, P0 = hull(C0, dyadic(flow.C0)), hull(P0, dyadic(flow.P0))


def itanh(z):
    # exp(2z) by range reduction. The interval exponential checks its argument.
    w = exp(z/4)
    for _ in range(3):
        w = w*w
    return (w-1)/(w+1)


def real_matrix(x):
    return np.asarray([[I(int(a)) if isinstance(a, int) else dyadic(a) for a in row]
                       for row in x], dtype=object)


def residual(x, wt, b):
    """Reduced fixed-point residual and both its and the full map's Jacobians."""
    t = [itanh(v) for v in wt @ (4*(x-D)) + b]
    z = np.empty(N, dtype=object)
    A = np.empty((N, N), dtype=object)
    J = np.full((3*N, 3*N), ZERO, dtype=object)
    for i in range(N):
        c, _, dc, dp = forces_box(x[i])
        z[i] = x[i]-D+BETA*(c-C0)-DRIVE*t[i]
        gain = DRIVE*(1-t[i]*t[i])
        for j in range(N):
            A[i, j] = -4*gain*wt[i, j]
            J[i, 2*N+j] = H*gain*wt[i, j]
        A[i, i] += 1+BETA*dc
        J[i, i], J[N+i, i] = coefficients(dc, dp)
        J[i, N+i], J[N+i, N+i] = H, B
        J[2*N+i] = J[i]*R
        J[2*N+i, 2*N+i] += F
    return z, A, J


def intervals(A):
    low = np.asarray([[x.lo for x in row] for row in A], dtype=object)
    high = np.asarray([[x.hi for x in row] for row in A], dtype=object)
    mid = (low+high)//2
    return mid, high-mid


def product(X, Y):
    """Center-radius product, using Python integers and one outward rounding."""
    x, e = X
    y, f = Y
    c = x @ y
    r = abs(x) @ f + e @ (abs(y)+f)
    return c//S, (r+S-1)//S+1


def spectral_bounds(J):
    """Trace lower and infinity norm upper bounds using 128th powers."""
    power = intervals(J)
    for _ in range(7):
        power = product(power, power)
    c, e = power
    lower = max(0, abs(c.trace())-e.trace())
    upper = max((abs(c)+e).sum(axis=1))
    # Compare rational 128th powers via exact integer bisection.
    def nth(num, den):
        lo, hi = 0, 100000
        check(hi**128*den > num*10000**128, "spectral search range")
        while hi-lo > 1:
            m = (lo+hi)//2
            if m**128*den <= num*10000**128:
                lo = m
            else:
                hi = m
        return lo
    return (nth(lower, 3*N*S), 1+nth(upper, S)), str(lower), str(upper)


def fixed_point(center, p):
    wt = real_matrix(p["w"].T)
    b = np.asarray([dyadic(x) for x in p["b"]], dtype=object)
    x = np.asarray([dyadic(y) for y in center], dtype=object)
    f, a, _ = residual(x, wt, b)
    _, da, J = residual(x + I.raw(-RADIUS, RADIUS), wt, b)
    approx = np.array([[(v.lo+v.hi)/(2*S) for v in row] for row in a])
    U = real_matrix(np.linalg.inv(approx))
    r = max(magnitude(v) for v in U@f)
    E = real_matrix(np.eye(N))-U@da
    q = max(sum(magnitude(v) for v in row) for row in E)
    check(r*S+q*RADIUS < RADIUS*S, "contraction box inclusion")
    bounds, tr, norm = spectral_bounds(J)
    check(bounds[0] > 10000 or bounds[1] < 10000, "inconclusive spectral test")
    return dict(center=center, inverse_residual_scaled=str(r), contraction_scaled=str(q),
                abs_trace_128_lower_scaled=tr, norm_128_upper_scaled=norm,
                spectral_radius_x10000=bounds)


# Candidate centers, found by scipy.optimize.root on the reduced system.
# Initial draws from default_rng(13).uniform(-.13,.77,(40,16)), rows numbered
# from 1. Root discovery is heuristic. The checks above verify each inclusion.
CENTERS = {
    "audio": [
        [  # draw 2
            0.4779676155376658, 0.08697511592617248, 0.3217384500556619, 0.5515930574810615,
            0.5777174990638506, 0.0691349446280366, 0.5139100085534951, 0.4437628981356108,
            0.3154977084219789, 0.4889984190531135, 0.3307894654821018, 0.1905446438100417,
            0.5183128776252066, 0.5625954385485481, 0.1507822825029627, 0.5257496268066326,
        ],
        [  # draw 8
            0.3102600937788569, 0.07249321668478612, 0.3801223746509761, 0.3447723153241041,
            0.4925480147876046, 0.3663611097533427, 0.02551609172484641, 0.2056420820663145,
            0.1452814137533737, 0.3307829291103405, 0.3537470211982492, 0.03600401766448338,
            0.5940769791641966, 0.1128928724862219, 0.05240212274072459, 0.5844132048508213,
        ],
        [  # draw 16
            0.3523269528402891, 0.08500428930354646, 0.3879079947028915, 0.4185164022128103,
            0.5089275666996473, 0.2916057624596, 0.04441862460818156, 0.2797865754857307,
            0.1366763992001502, 0.3712704648079759, 0.3928536799881078, 0.03954672863747068,
            0.5925034576176431, 0.2108718498378501, 0.06377902913614851, 0.5759116016816546,
        ],
    ],
    "digits": [
        [  # draw 3
            0.3732851992597572, 0.5919658069130836, 0.01817417588270149, 0.1436963648155724,
            0.3624181120281936, 0.5103040445677246, 0.04110517304985061, 0.594825075479312,
            0.016796498206131, 0.1645629893060689, 0.5058646167260495, 0.04954766061404146,
            0.02507786575976206, 0.1651470283385235, 0.1301929870168893, 0.5313639053899054,
        ],
        [  # draw 7
            0.1667588542310713, 0.5941819879564866, 0.3977898998679489, 0.3474083151901881,
            0.5181912115138634, 0.5865953813543647, 0.2686328839285889, 0.5315157554689979,
            0.01599671780718422, 0.5536283433048074, 0.08290399193243954, 0.1469373065314242,
            0.4066157396837297, 0.02258185884121426, 0.03561769485162899, 0.5940743003293407,
        ],
        [  # draw 26
            0.03586684162824403, 0.5927221675541192, 0.5692412509135933, 0.4799159253487724,
            0.5313707482834837, 0.5768486043930781, 0.5373473559533564, 0.2527470019451877,
            0.02024121863752483, 0.5920854013794767, 0.01418308387745268, 0.2264109342147481,
            0.5787411541211691, 0.01903386130145926, 0.02750843673217461, 0.5883003217435735,
        ],
    ],
}


def start(n):
    return np.full((n, N), flow.D), np.zeros((n, N)), np.zeros((n, N))


def update(state, p, feature=None):
    x, a, m = state
    pre = p["b"] if feature is None else feature@p["win"] + p["b"]
    v = np.tanh(pre + m@p["w"])
    c, panic, dc, dp = flow.forces(x)
    g = .65*(panic-flow.P0)
    y = x + .38*(-(x-flow.D)-.8*(c-flow.C0)-g+a+.45*v)
    a = a + .38*.4*(g-a)
    m = (1-.65)*m + .65*(y-flow.D)/.25
    return (y, a, m), (v, dc, dp)


def jacobian(aux, p):
    v, dc, dp = (u[0] for u in aux)
    J = np.zeros((3*N, 3*N))
    i = np.arange(N)
    J[i, i] = .62-.304*dc-.247*dp
    J[i, i+N] = .38
    J[:N, 2*N:] = (.171*(1-v*v))[:, None]*p["w"].T
    J[i+N, i] = .152*.65*dp
    J[i+N, i+N] = .848
    J[2*N:] = 2.6*J[:N]
    J[i+2*N, i+2*N] += .35
    return J


def cold(p):
    """Zero normalized input from rest, including bias and every recurrent edge."""
    burn, block, count = 2048, 2048, 4
    z = start(1)
    tr = np.empty((burn+count*block, 3*N))
    Q = np.eye(3*N)
    total = Q.copy()
    records = {}
    exponents, log_det, samples = [], [], []
    d_in = p["win"].shape[0]
    d_first = np.zeros((3*N, d_in))
    d_sum = np.zeros((N, d_in))
    max_error = 0.
    for t in range(1, len(tr)+1):
        z, aux = update(z, p)
        J = jacobian(aux, p)
        tr[t-1] = np.concatenate(z, axis=1)[0]
        total = J@total
        Q = J@Q
        if t == 1:
            d_first[:N] = (.171*(1-aux[0][0]**2))[:, None]*p["win"].T
            d_first[2*N:] = 2.6*d_first[:N]
        else:
            d_first = J@d_first
        d_sum += d_first[2*N:]
        if t % 4 == 0:
            Q, r = np.linalg.qr(Q)
            if t > burn:
                exponents.append(np.log(np.abs(np.diag(r))))
        if t > burn:
            _, dc, dp = aux
            log_det.append(np.log(.35*(.848*(.62-.304*dc)-.247*dp)).sum())
        if t in (1, 6, 8, 32, 128, 512, 2048, len(tr)):
            read = p["out"].T @ np.vstack([d_sum/t, d_first[2*N:]])
            if t <= 128:
                eye = np.eye(p["out"].shape[1])
                dX = flow.run("hx", p, np.zeros((len(eye), t, d_in)), eye,
                              input_grad=True)[3]["dX"][:, 0]
                max_error = max(max_error, float(abs(read-dX).max()))
            records[t] = dict(state_norm2=float(np.linalg.norm(total, 2)),
                              logits_first_frame_norm2=float(np.linalg.norm(read, 2)))
    check(max_error < 1e-8, "BPTT disagrees with forward tangents")
    blocks = np.array(exponents).reshape(count, block//4, 3*N).sum(axis=1)/block
    means = blocks.mean(axis=0)
    trace_err = float(abs(means.sum() - np.mean(log_det)))
    check(trace_err < 1e-9, "QR sum versus exact determinant")
    late = tr[burn:]
    crossings = (late[:-1, :N] > 0) & (late[1:, :N] <= 0)
    for lag in range(1, 4097):
        diff = late[-512:] - late[-512-lag:-lag]
        samples.append(float(np.sqrt(np.mean(np.sum(diff*diff, axis=1)))))
    best = int(np.argmin(samples)+1)
    return dict(steps=len(tr), burn=burn, block_steps=block, qr_every=4,
                exponents=means.tolist(), leading_three_by_block=blocks[:, :3].tolist(),
                qr_sum_log_determinant_gap=trace_err, first_frame_gradient_max_error=max_error,
                sensitivities=records, down_per_cell_step=float(crossings.mean()),
                late_x_range=[float(late[:, :N].min()), float(late[:, :N].max())],
                step_rms=samples[0], minimum_lag_rms=samples[best-1], best_lag=best)


def after_prefix(name, p, audio):
    from experiment import load_data
    (train, labels, _), _, (test, y, _) = load_data(name, audio)
    split = len(train)
    X = np.concatenate([train, test])
    logits = flow.run("hx", p, test)[0]
    onehot = np.eye(10)[labels]
    base_heads = {}

    def probe(feature, key):
        # Center the training subset, with unpenalized intercept and fixed
        # ridge penalty .01 in the empirical mean-square objective.
        mean = feature[:split].mean(axis=0)
        a = feature[:split]-mean
        coeff = np.linalg.solve(a.T@a + split*.01*np.eye(a.shape[1]),
                                a.T@(onehot-onehot.mean(axis=0)))
        head0, weight0 = base_heads.setdefault(key, (mean, coeff))
        def count(mu, w):
            pred = (feature[split:]-mu)@w + onehot.mean(axis=0)
            return int(np.sum(pred.argmax(1) == y))
        return dict(frozen_t0_correct=count(head0, weight0), refit_correct=count(mean, coeff))
    preds = logits.argmax(1)
    z = start(len(X))
    running = np.zeros_like(z[2])
    for j in range(X.shape[1]):
        z, _ = update(z, p, X[:, j])
        running += z[2]
    refs = []
    for x in np.asarray(CENTERS[name]):
        refs.append(np.r_[x, .65*(flow.forces(x)[1]-flow.P0), 4*(x-flow.D)])
    traces = {}
    down = np.zeros(len(test), dtype=int)
    step_sum = np.zeros(len(test))
    for t in range(513):
        if t:
            prev = z
            z, _ = update(z, p)
            down += ((prev[0][split:] > 0) & (z[0][split:] <= 0)).sum(axis=1)
            running += z[2]
            if t > 448:
                step_sum += sum(np.sum((a[split:]-b[split:])**2, axis=1) for a, b in zip(prev, z))
        if t in [0, 8, 32, 128, 256, 512]:
            feats = np.column_stack((running/(t+X.shape[1]), z[2]))
            result = feats[split:]@p["out"] + p["bias"]
            if t == 0:
                check(np.max(abs(result-logits)) < 1e-10, "prefix rollout mismatch")
            full = np.column_stack(z)
            state = full[split:]
            label = result.argmax(1)
            traces[t] = dict(correct=int((label == y).sum()), same_prediction=int((label == preds).sum()),
                             within_1e_4=[int((abs(state-r).max(axis=1) < 1e-4).sum()) for r in refs],
                             crossings_so_far=int(down.sum()),
                             final_wire=probe(z[2], "wire"), full_state=probe(full, "state"))
    rms = np.sqrt(step_sum / 64)
    return dict(n=len(test), n_train=split, prefix_steps=X.shape[1], extension=traces,
                prefixes_with_crossing=int(np.count_nonzero(down)),
                last64_step_rms_quantiles=np.quantile(rms, [0., .1, .5, .9, 1.]).tolist(),
                last64_step_rms_below_1e_5=int((rms < 1e-5).sum()))


def analyze(name, audio):
    path = HERE/"checkpoints"/(name+"_13_hx.npz")
    digest = sha256(path.read_bytes()).hexdigest()
    meta = json.loads((HERE/"checkpoints/preprocess.json").read_text())[name]
    check(digest == meta["sha256"], "checkpoint hash mismatch")
    with np.load(path, allow_pickle=False) as source:
        p = dict(source)
    centers = CENTERS[name]
    check(all(np.max(abs(np.subtract(x, y))) > 1e-6
              for i, x in enumerate(centers) for y in centers[:i]), "fixed point boxes overlap")
    return dict(sha256=digest, w_norm2=float(np.linalg.norm(p["w"], 2)),
                fixed_points=[fixed_point(x, p) for x in centers],
                zero_from_rest=cold(p), after_real_prefix=after_prefix(name, p, audio))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--audio", type=Path, default=HERE.parent/"audio")
    args = parser.parse_args()
    check((flow.D, flow.DT, flow.RATE, flow.SCALE, flow.DRIVE, flow.RHO) ==
          (.32, .38, .4, .25, .45, .65), "cell settings changed")
    output = dict(interval_denominator=str(S), fixed_point_box_radius="1e-12",
                  bernstein_scaled=global_checks())
    for name in CENTERS:
        output[name] = analyze(name, args.audio)
    print(json.dumps(output, indent=2, allow_nan=False))
