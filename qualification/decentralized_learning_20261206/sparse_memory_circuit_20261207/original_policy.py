"""Causal bounded message policies over the pinned, unchanged HCSN recurrence."""

import numpy as np

POLICIES = (
    {"name": "dense", "stride": 1, "trigger": None, "delay": 0},
    {"name": "periodic8", "stride": 8, "trigger": None, "delay": 0},
    *({"name": f"rise{delay}", "stride": 8, "trigger": "rise", "delay": delay}
      for delay in (1, 2, 3, 4)),
    {"name": "fall1", "stride": 8, "trigger": "fall", "delay": 1},
)
PRECISIONS = ("fp32", "q24_message")
COUNTS = {"forward32": 0, "episode_forwards": 0, "head_fits": 0}
Q = 1 << 24


def quantize_message(value):
    """Signed i32 Q24, nearest ties away from zero, decoded into FP32."""
    if value.dtype != np.float32 or not np.all(np.isfinite(value)):
        raise ValueError("message must already be finite FP32")
    exact = value.astype(np.float64)
    scaled = exact * Q
    rounded = np.copysign(np.floor(abs(scaled) + .5), scaled)
    if np.any(rounded < -(1 << 31)) or np.any(rounded > (1 << 31) - 1):
        raise ArithmeticError("message Q24 overflow; no saturation")
    encoded = rounded.astype(np.int32)
    decoded = (encoded.astype(np.float64) / Q).astype(np.float32)
    if np.max(abs(decoded.astype(np.float64) - exact), initial=0.) > .5 / Q:
        raise ArithmeticError("FP32-to-Q24 round-trip bound failed")
    return decoded


def sample(seed, size, distribution):
    if size % 2 or distribution not in ("wide", "late"):
        raise ValueError("invalid frozen task distribution")
    rng = np.random.default_rng(seed)
    amplitude = 1. if distribution == "wide" else 1.5
    values = rng.uniform(-amplitude, amplitude, (size, 2)).astype(np.float32)
    if distribution == "wide":
        onsets = rng.integers(0, 36, (size, 2))
        widths = rng.integers(2, 6, (size, 2))
    else:
        onsets = np.column_stack([rng.integers(35, 37, size), rng.integers(16, 19, size)])
        widths = rng.integers(2, 4, (size, 2))
    query = np.r_[np.full(size // 2, -1), np.full(size // 2, 1)]
    rng.shuffle(query)
    x = np.zeros((size, 40, 5), dtype=np.float32)
    for row in range(size):
        for sender in (0, 1):
            start = int(onsets[row, sender])
            end = min(40, start + int(widths[row, sender]))
            x[row, start:end, 2 * sender] = values[row, sender]
            x[row, start:end, 2 * sender + 1] = 1
    x[:, 30:, 4] = query[:, None]
    y = np.where(query == -1, values[:, 0], values[:, 1]).astype(np.float64)
    return {"x": x, "y": y, "onsets": onsets, "widths": widths,
            "values": values, "query": query.astype(np.float32)}


def simulate(model, params, x, policy, precision):
    if x.dtype != np.float32 or x.shape[1:] != (40, 5):
        raise ValueError("wrong deployment input dtype/shape")
    if precision not in PRECISIONS or policy not in POLICIES:
        raise ValueError("unknown frozen message policy")
    p = {key: value.astype(np.float32) for key, value in params.items()}
    state = model.initial(len(x))
    cache = np.zeros((len(x), 6), dtype=np.float32)
    due = np.full((len(x), 2), -1, dtype=np.int64)
    triggered = np.zeros((len(x), 2), dtype=bool)
    sent = np.zeros((len(x), 40, 2), dtype=bool)
    maximum_mass_error, minimum_state, max_quantization_error = 0., 0., 0.
    COUNTS["forward32"] += 1
    COUNTS["episode_forwards"] += len(x)
    for t in range(40):
        messages = (state @ model.features).reshape(len(x), 24)
        for sender in (0, 1):
            if t and policy["trigger"] is not None:
                marker = 2 * sender + 1
                preceding = x[:, t - 1, marker] != 0
                older = np.zeros(len(x), dtype=bool) if t == 1 else x[:, t - 2, marker] != 0
                changed = preceding & ~older if policy["trigger"] == "rise" else older & ~preceding
                first = changed & ~triggered[:, sender]
                due[first, sender] = t + policy["delay"] - 1
                triggered[first, sender] = True
            refresh = np.full(len(x), t % policy["stride"] == 0) | (due[:, sender] == t)
            sent[:, t, sender] = refresh
            begin, end = 3 * sender, 3 * sender + 3
            raw = messages[refresh, begin:end]
            delivered = quantize_message(raw) if precision == "q24_message" else raw
            max_quantization_error = max(max_quantization_error,
                                         float(np.max(abs(delivered.astype(np.float64) - raw), initial=0.)))
            cache[refresh, begin:end] = delivered
        recurrent = messages @ p["recurrent"].T
        incoming = messages.copy()
        incoming[:, :6] = cache
        recurrent[:, 7] = incoming @ p["recurrent"][7]
        raw = x[:, t] @ p["input"].T + p["bias"] + recurrent
        state = model.step32(state, np.float32(30) * np.tanh(raw / np.float32(30)))
        maximum_mass_error = max(maximum_mass_error,
                                 float(np.max(abs(state.sum(-1) - np.float32(1)))))
        minimum_state = min(minimum_state, float(state.min()))
    if (state.dtype != np.float32 or not np.all(np.isfinite(state))
            or maximum_mass_error > 1e-4 or minimum_state < -1e-7):
        raise ArithmeticError("HCSN physical state invariant failed")
    packets = sent.sum(axis=(1, 2), dtype=np.int64)
    if policy["name"] != "dense" and np.any(packets > 12):
        raise ArithmeticError("144-byte logical payload budget exceeded")
    return {"features32": state[:, 7] @ model.features, "state32": state,
            "sent": sent, "packets": packets,
            "invariants": {"mass_error": maximum_mass_error, "minimum_state": minimum_state,
                           "max_message_roundtrip_error": max_quantization_error}}
