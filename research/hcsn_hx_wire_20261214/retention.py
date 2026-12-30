"""Wire-only causal readout on the two fixed HX checkpoints.

python3 retention.py --audio ../audio > retention.json
The reader accepts one batch of boundary vectors at a time. The simulator owns
the input features and the scorer owns the timing metadata and labels.
"""
import os
for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[var] = "1"

from argparse import ArgumentParser
from hashlib import sha256
from math import factorial
import json
from pathlib import Path

import numpy as np

import flow
from experiment import load_data


HERE = Path(__file__).resolve().parent
H = 16
TAU = .25
POWER = 8
EPS = 1e-9
PRIOR = 1e-9
EMA = .1
DELAYS = (0, 8, 32, 128, 512)
# Name, maximum random lead, standard deviations of leading and trailing noise.
SCENARIOS = (("silence", 0, 0., 0.),
             ("small_noise", 0, 0., .05),
             ("random_lead", 32, .05, .05),
             ("stress_noise", 0, 0., .10))
METHODS = ("original", "last", "ema", "gated", "shadow")


def init(n):
    return np.full((n, H), flow.D), np.zeros((n, H)), np.zeros((n, H))


def force(x):
    t = np.maximum(x, 0.)
    if not np.all(t <= 5):
        raise ArithmeticError("margin outside verified range")
    return flow._CALL(t), flow._PANIC(t)


def step(state, drive, w, b):
    """Unchanged HX equations with drive already projected to cell width."""
    x, a, m = state
    c, p = force(x)
    v = np.tanh(drive+b+m@w)
    r = .65*(p-flow.P0)
    nx = x+.38*(-(x-flow.D)-.8*(c-flow.C0)-r+a+.45*v)
    return nx, a+.38*.4*(r-a), (1-.65)*m + .65*(nx-flow.D)/.25


def inverse(v):
    """atanh with a C1 continuation of the argument into the open unit interval."""
    r = np.maximum(abs(v)-(1-2*EPS), 0.)
    s = np.clip(v, -1+2*EPS, 1-2*EPS) + np.sign(v)*EPS*r/(EPS+r)
    return np.arctanh(s)


def gate(drive):
    y = np.mean(drive*drive, axis=1, keepdims=True)/(TAU*TAU)
    power = y**POWER
    return power/(1+power)


def ridge(features, labels):
    mu = features.mean(0)
    a = features-mu
    y = np.eye(10)[labels]
    w = np.linalg.solve(a.T@a+.01*len(a)*np.eye(a.shape[1]), a.T@(y-y.mean(0)))
    return w, y.mean(0)-mu@w


def baselines(train, labels, params):
    wire = flow.run("hx", params, train)[3]["wire"]
    ema = np.zeros_like(wire[:, 0])
    for t in range(wire.shape[1]):
        ema += EMA*(wire[:, t]-ema)
    return ridge(wire[:, -1], labels), ridge(ema, labels)


class Reader:
    """No access to raw inputs, labels, input projection or segment lengths."""

    def __init__(self, n, w, b, out, bias, heads):
        self.w, self.b, self.out, self.bias = w, b, out, bias
        self.heads = heads
        self.prev = init(n)
        self.shadow = init(n)
        self.total = np.zeros((n, H))
        self.ema = np.zeros_like(self.total)
        self.last = np.zeros_like(self.total)
        self.weighted = np.zeros_like(self.total)
        self.replayed = np.zeros_like(self.total)
        self.mass = np.zeros((n, 1))
        self.t = 0

    def push(self, message):
        x, a, m = self.prev
        c, p = force(x)
        r = .65*(p-flow.P0)
        nx = flow.D + (message-(1-.65)*m)/2.6
        v = ((nx-x)/.38+(x-flow.D)+.8*(c-flow.C0)+r-a)/.45
        inferred = inverse(v)-inverse(np.tanh(self.b+m@self.w))
        g = gate(inferred)
        self.prev = nx, a+.38*.4*(r-a), message
        self.t += 1
        self.total += message
        self.ema += EMA*(message-self.ema)
        self.last += g*(message-self.last)
        self.mass += g
        self.weighted += g*message
        candidate = step(self.shadow, inferred, self.w, self.b)
        self.shadow = tuple(old+g*(new-old) for old, new in zip(self.shadow, candidate))
        self.replayed += g*self.shadow[2]
        return g[:, 0]

    def scores(self, rows):
        """Read out only requested rows without changing state."""
        def logits(mean, last):
            return np.column_stack((mean, last))@self.out+self.bias
        (wl, bl), (we, be) = self.heads
        m = self.prev[2][rows]
        denom = self.mass[rows]+PRIOR
        return dict(original=logits(self.total[rows]/self.t, m),
                    last=m@wl+bl, ema=self.ema[rows]@we+be,
                    gated=logits(self.weighted[rows]/denom, self.last[rows]),
                    shadow=logits(self.replayed[rows]/denom, self.shadow[2][rows]))


def bounds(base, out, initial_mass, extra):
    """Uniform pairwise logit-change bounds for a full suffix, from gate mass."""
    pred = base.argmax(1)
    delta = np.abs(out.T[pred, None, :]-out.T[None, :, :])
    mean = extra/(PRIOR+initial_mass+extra)
    last = np.minimum(extra, 1.)
    upper = 15.2*(mean[:, None]*delta[:, :, :H].sum(2) +
                  last[:, None]*delta[:, :, H:].sum(2))
    gap = base[np.arange(len(pred)), pred, None]-base-upper
    gap[np.arange(len(pred)), pred] = np.inf
    return np.all(gap > 0, axis=1)


def stats(array):
    return np.quantile(array, [0., .5, .95, 1.]).tolist()


def gaussian_mass_upper(win, sd):
    """E[g_t] <= E[(mean((noise @ U)^2)/TAU^2)^POWER]."""
    M = (sd/TAU)**2*(win@win.T)/win.shape[1]
    cumulants = [2**(k-1)*np.trace(np.linalg.matrix_power(M, k)) for k in range(1, POWER+1)]
    coeff = [1.]
    for j in range(1, POWER+1):
        coeff.append(sum(cumulants[k-1]*coeff[j-k] for k in range(1, j+1))/j)
    return float(factorial(POWER)*coeff[-1])


def gaussian_risk(base, out, initial_mass, expected_mass):
    """Markov bound on the chance of at least one prediction change.

    The Gaussian tail is independent of the prefix. Return the lower bound on
    average conditional preservation probability, evaluated in float64.
    """
    pred = base.argmax(1)
    delta = np.abs(out.T[pred, None, :]-out.T[None, :, :])
    lipschitz = 15.2*(delta[:, :, :H].sum(2)/(initial_mass[:, None]+PRIOR) +
                     delta[:, :, H:].sum(2))
    gap = base[np.arange(len(pred)), pred, None]-base
    risk = np.divide(expected_mass*lipschitz, gap, out=np.ones_like(gap), where=gap > 0)
    risk[np.arange(len(pred)), pred] = 0.
    return float(np.maximum(0., 1.-risk.max(1)).mean())


def exercise(name, X, labels, params, heads, clean, scenario):
    kind, maxlead, lead_sd, tail_sd = scenario
    n, frames, dim = X.shape
    rng = np.random.default_rng(82171 if name == "audio" else 82172)
    onset = rng.integers(1, maxlead+1, n) if maxlead else np.zeros(n, int)
    end = onset+frames-1
    reader = Reader(n, params["w"], params["b"], params["out"], params["bias"], heads)
    source = init(n)
    batch = {t: {method: np.full((n, 10), np.nan) for method in METHODS} for t in DELAYS}
    mass = np.zeros(n)
    lead_mass = np.zeros(n)
    loss = np.zeros(n)
    extra = np.zeros(n)
    upper_mass = np.zeros(n)
    by_delay = {t: np.zeros((n, 2)) for t in DELAYS}
    for t in range(int(end.max())+max(DELAYS)+1):
        # The stream composer supplies one time slice. Metadata below is never
        # supplied to Reader.push, even for randomly staggered starts.
        signal = (t >= onset) & (t <= end)
        x = rng.normal(size=(n, dim))*np.where(t < onset, lead_sd, tail_sd)[:, None]
        x[signal] = X[signal, t-onset[signal]]
        projected = x@params["win"]
        source = step(source, projected, params["w"], params["b"])
        g = reader.push(source[2])
        if not np.isfinite(g).all():
            raise ArithmeticError("nonfinite gate")
        lead_mass += g*(t < onset)
        loss += (1-g)*signal
        mass += g*(t <= end)
        extra += g*(t > end)
        upper_mass += gate(projected)[:, 0]*(t > end)
        for delay in DELAYS:
            rows = np.flatnonzero(t-end == delay)
            if not len(rows):
                continue
            for method, scores in reader.scores(rows).items():
                batch[delay][method][rows] = scores
            by_delay[delay][rows] = np.column_stack((extra[rows], upper_mass[rows]))
    # Only the scorer reads labels. Every stored output is causal.
    if not all(np.isfinite(v).all() for record in batch.values() for v in record.values()):
        raise ArithmeticError("incomplete readout")
    if maxlead == 0 and np.max(abs(batch[0]["original"]-clean)) > 1e-10:
        raise ArithmeticError("prefix parity")
    moment = gaussian_mass_upper(params["win"], tail_sd)
    rows = {}
    for t in DELAYS:
        actual, theoretical = by_delay[t].T
        row = dict(gate_mass=stats(actual), projected_mass=stats(theoretical), models={})
        for method, z in batch[t].items():
            pred = z.argmax(1)
            old = batch[0][method]
            same = pred == old.argmax(1)
            entry = dict(correct=int((pred == labels).sum()), same_at_end=int(same.sum()),
                         same_clean_oracle=int((pred == clean.argmax(1)).sum()))
            if method in ("gated", "shadow"):
                safe = bounds(old, params["out"], mass, actual)
                if np.any(safe & ~same):
                    raise ArithmeticError("measured label change contradicts margin bound")
                entry["bound_preserves"] = int(safe.sum())
                entry["input_bound_preserves"] = int(bounds(old, params["out"], mass, theoretical).sum())
                entry["gaussian_mean_preservation_lower"] = gaussian_risk(old, params["out"], mass, t*moment)
                entry["max_logit_change"] = float(np.max(abs(z-old)))
            row["models"][method] = entry
        rows[str(t)] = row
    return dict(n=n, lead_length_range=[int(onset.min()), int(onset.max())],
                lead_sd=lead_sd, tail_sd=tail_sd, gaussian_step_moment=moment,
                mass_before_signal=stats(lead_mass), missed_signal_mass=stats(loss),
                end_oracle=int((batch[0]["original"].argmax(1) == labels).sum()),
                clean_window_oracle=int((clean.argmax(1) == labels).sum()), delays=rows)


def evaluate(name, audio):
    train, _, test = load_data(name, audio)
    path = HERE/"checkpoints"/(name+"_13_hx.npz")
    digest = sha256(path.read_bytes()).hexdigest()
    if digest != json.loads((HERE/"checkpoints/preprocess.json").read_text())[name]["sha256"]:
        raise ValueError("checkpoint hash")
    with np.load(path, allow_pickle=False) as data:
        params = dict(data)
    heads = baselines(train[0], train[1], params)
    rng = np.random.default_rng(827)
    def rms(x):
        return np.sqrt(np.mean((x@params["win"])**2, axis=-1))
    calibrate = dict(train_min=float(rms(train[0]).min()),
                     noise_max=float(rms(rng.normal(0., .05, size=(250000, train[0].shape[-1]))).max()))
    clean = flow.run("hx", params, test[0])[0]
    return dict(sha256=digest, calibration=calibrate,
                cases={s[0]: exercise(name, test[0], test[1], params, heads, clean, s)
                       for s in SCENARIOS})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--audio", type=Path, default=HERE.parent/"audio")
    args = parser.parse_args()
    result = dict(gate_rms=TAU, power=POWER, smooth_cap=EPS, prior=PRIOR, ema_rate=EMA,
                  calibration_seed=827, quantiles=[0., .5, .95, 1.],
                  audio=evaluate("audio", args.audio), digits=evaluate("digits", args.audio))
    print(json.dumps(result, indent=2, allow_nan=False))
