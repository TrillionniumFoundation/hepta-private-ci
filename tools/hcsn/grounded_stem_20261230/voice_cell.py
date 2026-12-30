"""FSDD perception program. Input is one array of 8 kHz mono samples only."""
import numpy as np

from hia_action import choose_receipt
from scale_replay import flow
from voice_law import (N, SOUNDS, CENTERS, PRIORS, WORDS, READOUT, centered, fingerprint)
from tools.hcsn.theta_memory_20261229.memory import from_tolerance

MEMORY = from_tolerance(.01, rho=1.3)
MAIN = "renewal_theta"
SOUNDS_IN_ORDER = tuple(SOUNDS)


def acoustics(signal):
    x = np.asarray(signal, dtype="f8")
    if x.ndim != 1 or not 240 <= len(x) <= 8*8000 or not np.isfinite(x).all():
        raise ValueError("expected 30 ms to 8 s at 8 kHz")
    x = x - x.mean()
    if np.max(np.abs(x)) < 1.e-8:
        raise ValueError("silent input")
    x = x / np.max(np.abs(x))
    frames = np.lib.stride_tricks.sliding_window_view(x, 240)[::80].copy()
    frames -= frames.mean(1, keepdims=True)
    rms = np.sqrt(np.mean(frames**2, axis=1))
    db = np.minimum(38., -20*np.log10((rms+1e-10)/(rms.max()+1e-10)))
    loc = np.flatnonzero(db < 31)
    region = slice(max(0, loc[0]-1), loc[-1]+2)
    frames, db = frames[region], db[region]
    time = .03+.01*(len(db)-1)
    emphasized = frames[:, 1:]-.68*frames[:, :-1]
    # Search periodicity over ~67..364 Hz. No pitch value or track is retained.
    s = np.fft.rfft(emphasized, n=512)
    corr = np.fft.irfft(abs(s)**2, n=512)[:, 22:121]
    energy = np.cumsum(emphasized**2, axis=1)
    denom = np.sqrt(energy[:, -121:-22][:, ::-1]*(energy[:, -1:]-energy[:, 21:120])+1e-18)
    period = (corr/denom).max(1).clip(0, 1)
    freq = np.fft.rfftfreq(512, 1/8000)
    power = np.abs(np.fft.rfft(frames*np.hanning(240), n=512))**2
    total = power[:, freq >= 80].sum(1) + 1e-15
    hiss = np.sqrt(power[:, freq >= 2350].sum(1) / total)
    bass = power[:, (80 <= freq) & (freq <= 430)].sum(1) / total
    cues = np.stack((db, period, hiss, bass), axis=-1)
    emphasis = np.abs(1-.965*np.exp(-2j*np.pi*freq/8000))**2
    filters = np.exp(-.5*((freq-CENTERS[:, None])/90)**2)
    spectrum = 10*np.log10((power*emphasis) @ filters.T + 1e-15)
    return time, cues, centered(spectrum)


def costs(signal):
    duration, cues, shape = acoustics(signal)
    delta = (cues[:, None] - PRIORS[:, 3:7]) / [10., .34, .35, .43]
    cue_cost = (np.sqrt(1+delta**2)-1) @ np.array([1.05, .65, .96, .77])
    match = shape @ np.swapaxes(fingerprint(), -1, -2) / len(CENTERS)
    # Envelope evidence only for phones with postulated vocal tract peaks.
    local = cue_cost[None, :, :] + 1.1*(.27-match)*PRIORS[:, 7]
    local = np.clip(local+.65, .0, 4.)
    return local, duration


def temporal(z):
    # Apply identical forward and backward clocks. This requires a complete clip.
    x = np.concatenate([z, z[:, ::-1]], axis=0)
    k = len(z)
    def combine(y):
        return (y[:k] + y[k:, ::-1])*.5
    drive = .94 - .46*x
    clock = np.broadcast_to(.8, x.shape)
    b = flow(drive, clock)
    renewal = combine((.65-b)*6.5)
    # Unit-DC lowpass, normalized for the available length at both edges.
    t = np.arange(x.shape[1])
    h = (MEMORY.features(.3*t)*(-np.expm1(-.3*MEMORY.rates))) @ MEMORY.weights
    acc = np.tril(h[t[:, None]-t[None, :]])
    theta = combine((acc/acc.sum(1, keepdims=True)) @ x)
    linear = np.empty_like(x)
    v = 1.0
    for i in range(x.shape[1]):
        v = .60*v + .4*x[:, i]
        linear[:, i] = v
    return np.stack([.5*z+.3*renewal+.2*theta, z, renewal, theta,
                     .5*z+.5*combine(linear), .7*z+.3*renewal, .8*z+.2*theta])


def align(observations):
    # [arm, scale, frame, phone] normalized to N equal slots.
    loc = np.linspace(0, observations.shape[2]-1, N)
    left = np.floor(loc).astype(int)
    right = np.ceil(loc).astype(int)
    f = (loc-left)[:, None]
    x = observations[:, :, left]*(1-f) + observations[:, :, right]*f
    width = np.arange(N+1)[:, None] - np.arange(N+1)
    integral = np.pad(np.cumsum(x, axis=2), ((0, 0), (0, 0), (1, 0), (0, 0)))
    flexible, fixed, bag = [], [], []
    for text, occupancy, _ in WORDS:
        idx = [SOUNDS_IN_ORDER.index(letter) for letter in text]
        cuts = np.rint(np.cumsum([0, *occupancy])*N/100).astype(int)
        ordered = np.repeat(idx, np.diff(cuts))
        fixed.append(x[:, :, np.arange(N), ordered].mean(-1))
        bag.append(x.mean(axis=2)[:, :, ordered].mean(-1))
        dp = np.full((*x.shape[:2], N+1), np.inf)
        dp[..., 0] = 0
        for phone, ratio in zip(idx, occupancy, strict=True):
            span = N*ratio/100
            # Duration cost in frames. Every phone must cover at least one slot.
            penalty = np.where((width >= 1) & (width <= span*2.15+1),
                               .38*(width-span)**2/span, np.inf)
            a = integral[..., phone]
            dp = a + ((dp-a)[..., None, :] + penalty).min(-1)
        flexible.append(dp[..., -1]/N)
    return tuple(np.stack(q, axis=-1).min(axis=1) for q in (flexible, fixed, bag))


def classify(signal):
    z, time = costs(signal)
    flexible, fixed, bag = align(temporal(z))
    residual = np.array([min(4., np.log(time/t)**2/.35**2) for _, _, t in WORDS])
    all_fit = dict(zip((MAIN, "raw_dp", "renewal_only", "theta_only", "linear",
                       "without_theta", "without_renewal"), flexible, strict=True))
    all_fit.update(raw_fixed=fixed[1], raw_unordered=bag[1], main_fixed=fixed[0])
    results, receipt = {}, None
    for key, cost in all_fit.items():
        matrix = np.rint(4096*np.stack((cost, residual), axis=-1)).astype("i8")
        logits = matrix @ READOUT
        decision = int(logits.argmax()) if (logits == logits.max()).sum() == 1 else -1
        if key == MAIN:
            receipt = choose_receipt(matrix.tolist(), READOUT, -2**32, 1)
            if receipt["values"] != [decision, *logits.tolist()]:
                raise ArithmeticError("VM score mismatch")
            decision = receipt["values"][0]
        results[key] = decision
    return results, receipt
