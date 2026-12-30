"""One-layer, one-head causal Transformer with explicitly assigned F32 weights.

The model's single forward argument is a batch of 32-channel events. There is
no address memory, loop over time, label, reward, solver, or feedback.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np


D = 72
EPS = 1e-5
GAIN = 256


def direct():
    """All arrays use row-by-input layout, with no attention/FFN output bias."""
    eye = np.eye(D, dtype="<f4")
    embedding = np.zeros((D, 32), dtype="<f4")
    embedding[:64:2] = np.eye(32, dtype="<f4")
    embedding[1:64:2] = -embedding[:64:2]
    bias = eye[64] - eye[65]
    project = np.zeros((D, D), dtype="<f4")
    project[66, 0] = 1
    project[67, 1] = 1
    ff1 = np.asarray([GAIN, GAIN, -GAIN, -GAIN], dtype="<f4")[:, None] * eye[66]
    ff1_bias = np.array([0, -1, 0, -1], dtype="<f4")
    ff2 = (eye[68] - eye[69])[:, None] * np.array([1, -1, -1, 1], dtype="<f4")
    return {
        "input": embedding, "bias": bias, "query": eye / 4, "key": eye / 4,
        "value": eye.copy(), "project": project, "ff1": ff1,
        "ff1_bias": ff1_bias, "ff2": ff2, "readout": eye[68].copy(),
    }


def norm(x):
    z = x - x.mean(axis=-1, keepdims=True)
    return z / np.sqrt((z * z).mean(axis=-1, keepdims=True) + EPS)


def forward(events, w, *, local=False, trace=False):
    if events.dtype != np.dtype("<f4") or events.ndim != 3 or events.shape[-1] != 32:
        raise ValueError("expected F32 [B,T,32]")
    if not events.size or not np.isfinite(events).all() or np.max(abs(events)) > 1:
        raise ValueError("input domain")
    t = events.shape[1]
    x = events @ w["input"].T + w["bias"]
    x[:, :, 70] = np.sin(np.arange(t, dtype="<f4"))
    x[:, :, 71] = -x[:, :, 70]
    normalized = norm(x)
    q = normalized @ w["query"].T
    k = normalized @ w["key"].T
    v = normalized @ w["value"].T
    logits = (q @ k.swapaxes(-1, -2)) / np.float32(math.sqrt(D))
    blocked = (~np.eye(t, dtype=bool) if local
               else np.triu(np.ones((t, t), dtype=bool), k=1))
    logits[:, blocked] = -np.inf
    logits -= logits.max(axis=-1, keepdims=True)
    weights = np.exp(logits, out=logits)
    weights /= weights.sum(axis=-1, keepdims=True)
    after_attention = x + (weights @ v) @ w["project"].T
    ff = np.maximum(norm(after_attention) @ w["ff1"].T + w["ff1_bias"], 0)
    after_ffn = after_attention + ff @ w["ff2"].T
    scores = norm(after_ffn) @ w["readout"]
    if not (np.isfinite(scores).all() and scores.dtype == np.dtype("<f4")):
        raise ArithmeticError("score domain")
    return (scores, weights) if trace else scores


def algebra():
    score_spread = math.sqrt(D) / 8
    # Paired raw embedding has norm^2 <= 68. Its first normalization maps
    # a magnitude-1/4 pulse to >=1/4 and any pulse to <=sqrt(18).
    min_weight_16 = math.exp(-score_spread) / 16
    hidden_lower = GAIN * 0.25 * min_weight_16 / math.sqrt((68 + 36) / D + EPS)
    lower_after_ffn = 1 / math.sqrt((68 + 36 + 2) / D + EPS)
    if hidden_lower <= 1 or lower_after_ffn <= 0.2:
        raise ValueError("insufficient margin")
    return dict(real_attention_spread_bound=score_spread,
                real_min_attention_at_16=min_weight_16,
                real_pre_saturation_min=hidden_lower,
                real_final_abs_min=lower_after_ffn)


def reproduce():
    from . import causal_pairs as series
    from . import scale_replay as replay
    from .scale_signed import sweep

    w = direct()
    x, y = series.paired(), series.prolonged()
    scores, a = forward(x, w, trace=True)
    prolonged = forward(y, w)
    controls = {}
    for mode in ("zero_values", "zero_ffn", "uniform", "diagonal", "zero_cue"):
        ctrl = direct()
        events = x.copy()
        if mode == "zero_values":
            ctrl["value"][:] = 0
        elif mode == "zero_ffn":
            ctrl["ff2"][:] = 0
        elif mode == "uniform":
            ctrl["query"][:] = 0
        elif mode == "zero_cue":
            events[:, :, 0] = 0
        z = forward(events, ctrl, local=mode == "diagonal")
        controls[mode] = series.score(x, z)
        if mode == "uniform":
            controls[mode]["prolonged"] = series.score(y, forward(y, ctrl), start=17)

    _, _, known = replay.data()
    panels = {
        "prior_56": (np.stack([item[2] for item in known]), np.array([item[1] for item in known])),
        "offset_sweep": sweep(),
    }
    retrospective = {}
    for tag, (inputs, answers) in panels.items():
        last = forward(inputs, w)[:, -1]
        pred = np.where(last > 0.2, 1, np.where(last < -0.2, -1, 0))
        retrospective[tag] = dict(correct=int(np.sum(pred == answers)), total=len(last),
                                  input_sha256=replay.digest(inputs), last_scores=last.tolist())
    suffix_delta = 0
    for end in range(1, 16):
        perturbed = x.copy()
        perturbed[:, end:] *= -1
        alt = forward(perturbed, w)
        suffix_delta = max(suffix_delta, float(np.max(abs(scores[:, :end] - alt[:, :end]))))
    if suffix_delta != 0:
        raise ValueError("future changed prefix")
    counts = sum(arr.size for arr in w.values())
    return dict(
        script_sha256=replay.digest(Path(__file__).read_bytes()),
        panels_sha256=replay.digest(Path(series.__file__).read_bytes()),
        numpy=np.__version__, short_sha256=replay.digest(x), long_sha256=replay.digest(y),
        weights={k: dict(shape=list(val.shape), f32le_sha256=hashlib.sha256(val).hexdigest())
                 for k, val in w.items()},
        parameters=counts, nonzero_parameters=sum(int(np.count_nonzero(a)) for a in w.values()),
        f32_key_value_bytes_per_step=2 * D * 4,
        suffix_replacement_max_prefix_difference=suffix_delta,
        max_attention_minus_uniform_at_16=float(np.max(abs(a[:, -1] - 1 / 16))),
        future_attention_exact_zero=bool(np.all(np.triu(a, k=1) == 0)),
        proof=algebra(), prior=retrospective, interventions=controls,
        prefix_1_16=series.score(x, scores),
        prefix_17_64=series.score(y[:, :64], prolonged[:, :64], start=17),
        prefix_65_2048=series.score(y, prolonged, start=65),
        exact_trit_1_16=series.score(x, np.sign(np.cumsum(x[:, :, 0], axis=1))),
        exact_trit_17_2048=series.score(y, np.sign(np.cumsum(y[:, :, 0], axis=1)), start=17),
        absolute_scores_early_negative=[float(abs(prolonged[0, i - 1])) for i in
                                        (16, 17, 24, 28, 29, 32, 48, 64, 128, 256, 512, 1024, 2048)],
    )


if __name__ == "__main__":
    print(json.dumps(reproduce(), indent=2, allow_nan=False))
