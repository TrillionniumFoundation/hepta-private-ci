"""A strictly scoped 3-to-2 alternative in a declared English digit vocabulary.

No identity, clip pathname, batch state, externally supplied features or fitted
parameters. A fresh evidence stream is computed inside each utterance.
"""
import json
from pathlib import Path

import numpy as np

from hia_action import choose_receipt
from scale_replay import flow
from utter_probe import pair_choices
from voice_cell import MEMORY, MAIN, classify

P = json.loads(Path(__file__).with_name("vowel_weights.json").read_text())
SOURCE, DEST = P["phonetic_move"]
Q = P["q"]
PRIMARY = "edited"


def vowel_evidence(signal):
    x = np.asarray(signal, dtype=np.float64)
    x = x-x.mean()
    peak = float(np.max(abs(x)))
    if peak < 1e-8:
        return np.empty(0)
    frames = np.lib.stride_tricks.sliding_window_view(x/peak, P["frame"])[::P["step"]].copy()
    frames -= frames.mean(1, keepdims=True)
    rms = np.sqrt(np.mean(frames**2, axis=1))
    a = frames[:, 1:]-.62*frames[:, :-1]
    r = np.fft.irfft(abs(np.fft.rfft(a, n=512))**2, n=512)[:, 22:121]
    m = np.cumsum(a**2, axis=1)
    denom = np.sqrt(m[:, -121:-22][:, ::-1]*(m[:, -1:]-m[:, 21:120])+1e-18)
    voiced = ((r/denom).max(1) >= P["voicing_min"]) & (
        rms >= rms.max()*10**(-P["relative_db_max"]/20))
    idx = np.flatnonzero(voiced)
    if len(idx) == 0:
        return np.empty(0)
    phase = (idx-idx[0])/max(1, idx[-1]-idx[0])
    idx = idx[(phase >= P["region"][0]) & (phase <= P["region"][1])]
    if len(idx) < P["min_frames"]:
        return np.empty(0)
    hz = np.fft.rfftfreq(512, 1/P["sample_rate"])
    delta = np.diff(frames[idx], axis=-1)
    power = abs(np.fft.rfft(delta*np.hanning(delta.shape[-1]), n=512))**2
    def band(lo, hi):
        return power[:, (hz >= lo) & (hz < hi)].mean(1)+1.e-15
    ratio = band(*P["low_hz"])/band(*P["high_hz"])
    return np.tanh((10*np.log10(ratio)-P["center_db"])/P["transition_db"])


def evidence_rows(z):
    if not len(z):
        return [[0, 0, 0, Q]]*3
    z = np.asarray(z)
    rho = P["theta_duration"]
    t = np.arange(len(z))
    h = (MEMORY.features(t*rho)*(-np.expm1(-rho*MEMORY.rates))) @ MEMORY.weights
    kernel = np.tril(h[t[:, None]-t[None, :]])
    theta = (kernel @ z)/kernel.sum(1)
    pulse = P["drives"][0] + P["drives"][1]*np.stack((z, -z), axis=1)
    b = flow(pulse[None, :, :], np.full_like(pulse[None, :, :], P["clock"]))[0]
    state = P["boundary_gain"]*(b[:, 0]-b[:, 1])
    v, smooth = 0., []
    for u in z:
        v = P["smoothing"]*v + (1-P["smoothing"])*u
        smooth.append(v)
    raw = z.mean()
    return np.rint(Q*np.array([[raw, state.mean(), theta.mean(), 1.],
                               [raw, raw, raw, 1.],
                               [raw, np.mean(smooth), np.mean(smooth), 1.]])).astype("i8").tolist()


def update(old, positive):
    return DEST if old == SOURCE and positive else old


def classify_edited(signal):
    frozen, _ = classify(signal)
    plain, root = frozen["raw_dp"], frozen[MAIN]
    rows = evidence_rows(vowel_evidence(signal))
    scores = np.array(rows) @ P["weights"]
    enabled = scores > 0
    # The three alternatives share the same raw statistic and penalty.
    # Only the primary edited model takes the HIA eligibility decision.
    receipt = choose_receipt([rows[0], [0]*4], P["weights"], -2**32, 1)
    chosen, positive, stay = receipt["values"]
    if (positive != int(scores[0]) or stay != 0 or
            (chosen == 0) != bool(enabled[0])):
        raise ArithmeticError("eligibility mismatch")
    tail = pair_choices(signal)[0] == DEST
    return {
        PRIMARY: update(root, chosen == 0),
        "frozen": root,
        "frozen_tail": update(root, tail),
        "frozen_static": update(root, enabled[1]),
        "plain_dp": plain,
        "plain_dp_tail": update(plain, tail),
        "plain_dp_static": update(plain, enabled[1]),
        "plain_dp_lowpass": update(plain, enabled[2]),
    }, receipt
