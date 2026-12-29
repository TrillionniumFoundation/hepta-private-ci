"""Independent CPU NumPy/SciPy replay of the public joint-clock qualification.

No framework import, no execution of the files under test, no parameter updates.
"""
import os
for _key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[_key] = "1"
import csv
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq
from scipy.special import softmax

PORTFOLIO = Path("experiments/multimodal_output_portfolio/joint_clock_hcsn_20261228")
MANIFEST = "f9a8684f5e422ca6d1ac7a71ac6b9f65a12b202ed23a4e7455fd80e1c53d1aeb"
QUALIFICATION = "50645c0f2432a6f49d810057932f6b871a92855594227d96cfd4999172019b3f"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(path, dependency_root):
    manifest = (path/"ARTIFACTS_SHA256.json").read_bytes()
    assert sha(manifest) == MANIFEST
    files = json.loads(manifest)["files"]
    for name, meta in files.items():
        buf = (path/name).read_bytes()
        assert len(buf) == meta["bytes"] and sha(buf) == meta["sha256"], name
    assert files["QUALIFICATION.json"]["sha256"] == QUALIFICATION
    q = json.loads((path/"QUALIFICATION.json").read_bytes())
    for name, digest in q["source_sha256"].items():
        assert files[name]["sha256"] == digest
    for name, digest in q["dependency_sha256"].items():
        assert sha((dependency_root/name).read_bytes()) == digest
    public = path.parents[2]/"research/ndu_portfolio_audit_20261228/JOINT_CLOCK_PUBLIC_EXECUTION_RECEIPT.json"
    raw = public.read_bytes()
    assert sha(raw) == "0cbe40f6f7914cfe7e7a5d8a9babb4331926c997b624d396d81bbaaea2f2b59d"
    receipt = json.loads(raw)
    run, = receipt["qualification_steps"]
    assert run["exit_code"] == 0 and not run["timed_out"] and not run["missing_expected_files"]
    for stream in ("stdout", "stderr"):
        assert run[stream+"_sha256"] == files["qualification_"+stream+".log"]["sha256"]
    for base, refs in ((PORTFOLIO, q["source_sha256"]), (Path("."), q["dependency_sha256"])):
        for name, dig in refs.items():
            assert receipt["scientific_source_sha256"][(Path("science_repo")/base/name).as_posix()] == dig
    return q, dict(files_checked=len(files), receipt_sha256=sha(raw), verified_source_and_log_pins=6,
                   manifest_sha256=MANIFEST, qualification_sha256=QUALIFICATION,
                   dependency_sha256=q["dependency_sha256"])


class Seed:
    """Reconstruct pinned CPU random initialization, not a general RNG adapter."""
    def __init__(self, seed):
        self.r = np.random.RandomState(seed)
        self.saved = None

    def word(self, n):
        return self.r.randint(0, 2**32, int(n), dtype=np.uint32)

    def uniform64(self, n):
        x, y = self.word(2*n).reshape(-1, 2).T.astype(np.uint64)
        return (((x << 32) | y) % 2**53).astype(np.float64)/2**53

    def linear(self, shape, inputs):
        u = (self.word(np.prod(shape)) % 2**24).astype(float)/2**24
        bound = float(np.float32(1/math.sqrt(inputs)))
        return ((2*u-1)*bound).astype(np.float32).astype(float).reshape(shape)

    def normal(self, shape):
        n = int(np.prod(shape))
        if n < 16:
            values = []
            for _ in range(n):
                if self.saved is None:
                    turn, radius = self.uniform64(2)
                    size = math.sqrt(-2*math.log1p(-radius))
                    values.append(size*math.cos(2*math.pi*turn))
                    self.saved = size*math.sin(2*math.pi*turn)
                else:
                    values.append(self.saved)
                    self.saved = None
            return np.array(values).reshape(shape)
        u = self.uniform64(n)
        def pair(block):
            size = np.sqrt(-2*np.log(1-block[:8]))
            angle = 2*math.pi*block[8:]
            return np.r_[size*np.cos(angle), size*np.sin(angle)]
        for i in range(0, n-15, 16):
            u[i:i+16] = pair(u[i:i+16])
        if n % 16:
            u[-16:] = pair(self.uniform64(16))
        return u.reshape(shape)


def data():
    g = Seed(281602)
    features = np.tanh(np.einsum("bi,mid->bmd", g.normal((15, 3)), g.normal((4, 3, 3))))
    mask = (np.arange(1, 16)[:, None] & (1 << np.arange(4))) != 0
    return features, mask


def parameters(seed=281601, w=3, d=3, zero=False):
    g = Seed(seed)
    p = {"mode_embedding": np.zeros((4, w))}
    def layer(name, inputs, outputs):
        if zero:
            p[name+".weight"] = np.zeros((outputs, inputs))
            p[name+".bias"] = np.zeros(outputs)
            return
        p[name+".weight"] = g.linear((outputs, inputs), inputs)
        p[name+".bias"] = g.linear((outputs,), inputs)
    for i in range(4):
        layer(f"encoders.{i}", d, w)
    layer("initializer", w+4, 8*w)
    for i in range(4):
        layer(f"rates.{i}", 9*w+6, 2*w)
    layer("actor", 9*w+6, 5)
    for i in range(4):
        layer(f"readouts.{i}", 2*w, d)
    return p


def channels(drive):
    x = .825-drive
    y = np.where(x.real > 0, x, 0)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = gap**2 * ((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
    call += (640/3711)*(y*z**4-gap)
    put = (1+3*y)*np.exp(-3*y)
    hit = np.where(x.real >= 0, (.625+.5*y)*z*z, 1-.375*np.exp(2*np.where(x.real < 0, x, 0)))
    def clip(a):
        return np.where(a.real > 1, 1, np.where(a.real < 0, 0, a))
    return clip(call), clip(put), clip(hit)


def update(b, a, drive, dt, matrix=False):
    call, put, hit = channels(drive)
    lam = .5+hit
    if matrix:
        gen = np.zeros(dt.shape+(3, 3), dtype=dt.dtype)
        gen[..., 0, 0] = -.75
        gen[..., 0, 1] = .1875*hit
        gen[..., 0, 2] = .75*(3*call+9*put)/16
        gen[..., 1, 1] = -lam
        gen[..., 1, 2] = .5
        value = expm(gen*dt[..., None, None]) @ np.stack([b, a, np.ones_like(b)], -1)[..., None]
        return value[..., 0, 0], value[..., 1, 0]
    base = .5/lam
    limit = (3*call+9*put+4*base*hit)/16
    v = (lam-.75)*dt
    close = np.abs(v) < 1e-4
    blend = np.where(close, 1+v*(-.5+v*(1/6-v/24)), -np.expm1(-v)/np.where(close, 1, v))
    db = np.exp(-.75*dt)
    cross = .1875*hit*dt*db*blend
    rb = -np.expm1(-.75*dt)*limit-cross*base
    ra = -np.expm1(-lam*dt)*base
    return db*b+cross*a+rb, np.exp(-lam*dt)*a+ra


def forward(p, x, mask, H, B=1., forced=None, matrix=False):
    w = p["mode_embedding"].shape[1]
    n = len(x)
    def affine(key, arg):
        return arg @ p[key+".weight"].T+p[key+".bias"]
    def modes(key, arg):
        return np.stack([affine(f"{key}.{m}", arg[:, m]) for m in range(4)], axis=1)
    def sigmoid(z):
        return 1/(1+np.exp(-z))
    safe = np.where(mask[..., None], x, 0)
    encoded = np.tanh(modes("encoders", safe)+p["mode_embedding"])
    ctx = (encoded*mask[..., None]).sum(1)/mask.sum(1, keepdims=True)
    s = sigmoid(affine("initializer", np.c_[ctx, mask])).reshape(n, 4, 2, w)
    remain = [np.full(n, B)]
    overhead = np.zeros(n)
    trace, fractions = [s], []
    for i in range(H):
        args = np.c_[ctx, s.reshape(n, -1), mask, np.full(n, i/H), remain[-1]/B]
        q = softmax(affine("actor", args), axis=1) if forced is None else forced[:, i]
        rates = np.stack([affine(f"rates.{m}", args) for m in range(4)], axis=1)
        drive, t = np.split(rates, 2, axis=-1)
        service = (B/H)*q[:, :4, None]
        dt = service*(.05+.75*sigmoid(t))
        s = np.stack(update(s[:, :, 0], s[:, :, 1], drive, dt, matrix), 2)
        trace.append(s)
        fractions.append(q)
        overhead = overhead+q[:, 4]
        remain.append((B/H)*(H-i-1+overhead))
    frac = np.stack(fractions, 1)
    return dict(prediction=modes("readouts", s.reshape(n, 4, -1)), states=np.stack(trace, 1),
                shares=frac, remaining=np.stack(remain, 1), spent=(B/H)*frac[:, :, :4].sum((1, 2)))


def root(run, x, eta):
    loss = ((run["prediction"]-x)**2).mean((1, 2))+.07*run["spent"]
    if eta == 0:
        return loss.mean()
    offset = np.max(loss.real)
    return offset+np.log1p(np.expm1(eta*(loss-offset)).mean())/eta


def structure(q):
    x, mask = data()
    p = parameters()
    rows = []
    for published in q["structural"]["profiles"]:
        H, B = published["horizon"], published["service_budget"]
        a, b = [forward(p, x, mask, H, B, matrix=f) for f in (False, True)]
        def diff(key):
            return float(np.abs(a[key]-b[key]).max())
        s = a["states"]
        delta = max(abs(float(s.min())-published["state_minimum"]),
                    abs(float(s.max())-published["state_maximum"]))
        ledger_error = float(np.max(np.abs(a["spent"]+a["remaining"][:, -1]-B)))
        assert 0 <= s.min() <= s.max() <= 1
        assert (a["remaining"] >= 0).all() and (np.diff(a["remaining"], axis=1) <= 2e-14).all()
        assert max(diff("states"), diff("shares"), ledger_error, delta) < 2e-12
        for fill in (np.nan, 1e6):
            hidden = np.where(mask[..., None], x, fill)
            alt = forward(p, hidden, mask, H, B)
            assert all(np.array_equal(a[k], alt[k]) for k in a)
        for mode in range(5):
            force = np.broadcast_to(np.eye(5)[mode], (len(x), H, 5))
            replay = forward(p, x, mask, H, B, forced=force)
            unchanged = np.arange(4) != mode
            fixed = replay["states"][:, :, unchanged]
            assert (fixed == fixed[:, :1]).all()
            assert np.max(np.abs(replay["spent"]-B*int(mode != 4))) < 2e-12
        rows.append(dict(H=H, B=B, masks=len(x), min_state=float(s.min()), max_state=float(s.max()),
                         max_extrema_error_vs_published=delta, max_state_error_vs_expm=diff("states"),
                         max_share_error_vs_expm=diff("shares"), max_ledger_error=ledger_error,
                         hidden_nan_and_large_exact=True, all_five_vertices_checked=True))
    return rows


def derivatives(q):
    """Read-only complex-step at fixed parameters, no optimization step."""
    x, mask = data()
    p = parameters(seed=281603)
    fixed = forward(p, x, mask, 3)
    forced = fixed["shares"]
    assert np.array_equal(fixed["prediction"], forward(p, x, mask, 3, forced=forced)["prediction"])
    records = q["gradient"]["finite_difference"]
    etas = [j["eta"] for j in records]
    assert etas == [0., 1e-8, 1.] and len(p) == 29
    exact_roots = np.array([root(fixed, x, eta) for eta in etas])
    assert np.max(abs(exact_roots-[j["finite_input_root_cost"] for j in records])) < 1e-13
    rng = Seed(281604)
    h = 1e-24
    observed, frozen, norms, tensor_results = [], [], [], []
    for index, (key, base) in enumerate(p.items()):
        def evaluate(changed, freeze=False):
            a = forward({**p, key: changed}, x, mask, 3, forced=forced if freeze else None)
            return np.array([root(a, x, eta) for eta in etas])
        vector = rng.normal(base.shape)
        vector /= np.linalg.norm(vector)
        # Compare a random direction, all coordinates, and the reported FD value separately.
        d = evaluate(base+1j*h*vector).imag/h
        saved = [j["directions"][index] for j in records]
        assert all(j["parameter"] == key for j in saved)
        ref = np.array([j["directional_autograd"] for j in saved])
        fd = np.array([j["five_point_difference"] for j in saved])
        assert max(abs(abs(ref-fd)-[j["absolute_error"] for j in saved])) < 1e-15
        coords = []
        for k in range(base.size):
            trial = base.astype(complex)
            trial.flat[k] += 1j*h
            coords.append(evaluate(trial).imag/h)
            if key.startswith("actor."):
                frozen.append(evaluate(trial, True).imag[-1]/h)
        norm = np.linalg.norm(coords, axis=0)
        if key.startswith("actor."):
            norms.append(norm[-1])
        norm_delta = abs(norm-[j["gradient_norm"] for j in saved])
        assert max(norm_delta.max(), abs(d-ref).max()) < 2e-13
        assert np.all(abs(d-fd) < 2e-8+2e-6*abs(d))
        observed.append(np.stack([abs(d-ref), abs(d-fd), norm_delta]))
        tensor_results.append(dict(parameter=key, scalars=base.size, directions=d.tolist(), norms=norm.tolist()))
    hidden = []
    for loc in np.argwhere(np.broadcast_to(~mask[..., None], x.shape)):
        trial = x.astype(complex)
        trial[tuple(loc)] += 1j*h
        hidden.append(root(forward(p, trial, mask, 3), x, 1.).imag/h)
    assert max(map(abs, hidden)) == max(map(abs, frozen)) == 0
    actor = float(np.linalg.norm(norms))
    assert abs(actor-q["gradient"]["detached_allocation_ablation"]["correct_actor_gradient_norm"]) < 2e-13
    maxima = np.max(observed, axis=0)
    return dict(etas=etas, roots=exact_roots.tolist(), directions=len(p)*3,
                coordinate_partials=sum(v.size for v in p.values())*3,
                max_abs_vs_autograd=maxima[0].tolist(), max_abs_vs_published_fd=maxima[1].tolist(),
                max_norm_error=maxima[2].tolist(), actor_norm_eta_one=actor,
                frozen_actor_max_abs=max(map(abs, frozen)), frozen_actor_scalars=len(frozen),
                hidden_input_max_abs=max(map(abs, hidden)), hidden_input_scalars=len(hidden),
                by_tensor=tensor_results)


def trajectories(q):
    x, mask = data()
    records = []
    for published in q["finite_input_training"]["runs"]:
        h = published["history"]
        seed = published["seed"]
        p = parameters(seed=seed, w=4)
        actual = forward(p, x, mask, 4)
        first = root(actual, x, 1.)
        spend = actual["spent"].mean()
        assert abs(first-h[0]["root_cost"]) < 1e-13 and abs(spend-h[0]["mean_service_spent"]) < 1e-13
        assert [r["step"] for r in h] == list(range(26))
        assert all(0 <= r["mean_service_spent"] <= 1 and math.isfinite(r["root_cost"]) for r in h)
        assert published["gradient_tensor_counts"] == [len(p)]*25
        rises = sum(a["root_cost"] < b["root_cost"] for a, b in zip(h, h[1:]))
        assert rises == published["root_cost_increases"]
        records.append(dict(seed=seed, scalars=sum(v.size for v in p.values()), observations=len(h),
                            initial_root_replayed=first, initial_mean_spend_replayed=spend,
                            published_final_root_only=h[-1]["root_cost"], published_increases_checked=rises))
    return records


GAIN, SPEED = 55/144, .75*.425


def boundary(service):
    return .25-GAIN*np.expm1(-SPEED*np.asarray(service))


def calibration(path, q):
    target = boundary(.25)
    goal = q["simultaneous_calibration"]
    one = ((boundary(1)-target)**2+3*(boundary(0)-target)**2)/4
    finite = (boundary(.2475)-target)**2
    assert max(abs(goal["target_boundary"]-target), abs(goal["finite_five_softmax_cost"]-finite),
               max(abs(x-one) for x in goal["onehot_costs"])) < 1e-14
    def marginal(u):
        return (target-boundary(u))*(GAIN*SPEED*np.exp(-SPEED*u))/2
    critical = marginal(0.)
    with (path/"analytic_service_portfolio.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 401
    digest = sha((path/"THEORY_ZH.md").read_bytes())
    largest = {}
    for i, row in enumerate(rows):
        # Independent scalar root on [0,1/4], not the algebraic inverse used by the plot.
        price = i/400*critical
        u = brentq(lambda s: marginal(s)-price, 0, .25, xtol=1e-16)
        error = (boundary(u)-target)**2
        checks = dict(normalized_price=i/400, service_price=price, price_critical=critical,
                      service_budget=1., horizon=1., q_text=u, q_audio=u, q_image=u, q_video=u,
                      q_idle=1-4*u, service_spent=4*u, mean_terminal_error=error, service_charge=4*u*price,
                      total_cost=error+4*u*price, onehot_mean_terminal_error=one, onehot_total_cost=one+price)
        assert row["source_theory_sha256"] == digest
        kind = {0: "relative_face_boundary_limit", 400: "idle_vertex_boundary_limit"}.get(i, "finite_softmax_interior")
        assert row["solution_kind"] == kind
        for key, value in checks.items():
            largest[key] = max(largest.get(key, 0.), abs(value-float(row[key])))
    assert max(largest.values()) < 2e-13
    return dict(target=target, onehot_mse=one, interior_mse=finite, critical_price=critical,
                prices_checked=len(rows), largest_delta_per_field=largest)
