"""Receiver-only V0 records and exact replay of the pinned FP32 sink.

This module cannot access a task generator, source input, target, source marker,
onset, width, episode identifier, or sender's hidden state.  Static parent
parameters and the public model tables are part of the receiver profile.
"""

import hashlib

import numpy as np

STEPS, CELLS, WIDTH = 40, 8, 28
KEYS = frozenset(("payload32", "received", "local_query32"))


def bits_equal(left, right):
    return left.dtype == right.dtype and left.shape == right.shape and left.tobytes() == right.tobytes()


def digest(array):
    return hashlib.sha256(array.tobytes()).hexdigest()


def check_profile(model, params):
    if model.features.shape != (WIDTH, 3) or model.features.dtype != np.float32:
        raise ValueError("wrong frozen receiver tables")
    if params["input"].shape != (CELLS, 5) or params["recurrent"].shape != (CELLS, 24):
        raise ValueError("wrong frozen parent dimensions")
    if params["bias"].shape != (CELLS,):
        raise ValueError("wrong frozen bias dimensions")
    if any(v.dtype != np.float32 or not np.all(np.isfinite(v)) for v in params.values()):
        raise ValueError("parent must be finite, cached FP32")
    inputs = np.zeros((CELLS, 5), dtype=bool)
    inputs[0, :2], inputs[1, 2:4], inputs[7, 4] = True, True, True
    graph = np.eye(CELLS, dtype=bool)
    graph[7, :2] = True
    if np.any(params["input"][~inputs] != 0) or np.any(params["recurrent"][~np.repeat(graph, 3, axis=1)] != 0):
        raise ValueError("undeclared input or recurrent bypass")


def validate(record):
    if set(record) != KEYS:
        raise ValueError("V0 accepts only payload, receipt mask, and local query")
    payload, received, query = (record[k] for k in ("payload32", "received", "local_query32"))
    n = len(payload)
    if (payload.shape != (n, STEPS, 2, 3) or payload.dtype != np.float32
            or received.shape != (n, STEPS, 2) or received.dtype != np.bool_
            or query.shape != (n, STEPS) or query.dtype != np.float32 or n < 1):
        raise ValueError("wrong V0 dtype or shape")
    if not np.all(np.isfinite(payload)) or not np.all(np.isfinite(query)):
        raise ValueError("nonfinite V0 record")
    if not bits_equal(payload[~received], np.zeros_like(payload[~received])):
        raise ValueError("unreceived packet slots must contain positive zero only")
    if (np.any(query[:, :30] != 0) or not np.all((query[:, -1] == -1) | (query[:, -1] == 1))
            or np.any(query[:, 30:] != query[:, -1, None])):
        raise ValueError("query differs from the frozen local task contract")
    return n


def replay_transcript(model, params, record):
    """No label/reference state is accepted.  Preserve original FP32 reductions.

    Padding preserves the original (batch,8,28) and matmul shapes.  Unobserved
    cells never enter the sink reduction: their coefficients are checked zero.
    Only the delivered two ports and the sink's own current summary are used.
    """
    check_profile(model, params)
    n = validate(record)
    state = model.initial(n)
    cache = np.zeros((n, 6), dtype=np.float32)
    states, drives = [], []
    for t in range(STEPS):
        messages = (state @ model.features).reshape(n, 24)
        for sender in (0, 1):
            take = record["received"][:, t, sender]
            cache[take, 3 * sender:3 * sender + 3] = record["payload32"][take, t, sender]
        incoming = np.zeros((n, 24), dtype=np.float32)
        incoming[:, :6], incoming[:, 21:] = cache, messages[:, 21:]
        recurrent = np.zeros((n, CELLS), dtype=np.float32)
        recurrent[:, 7] = incoming @ params["recurrent"][7]
        local_input = np.zeros((n, 5), dtype=np.float32)
        local_input[:, 4] = record["local_query32"][:, t]
        raw = local_input @ params["input"].T + params["bias"] + recurrent
        drive = np.float32(30) * np.tanh(raw / np.float32(30))
        state = model.step32(state, drive)
        drives.append(drive[:, 7].copy())
        states.append(state[:, 7].copy())
    return {"drive32": np.stack(drives, axis=1), "steps32": np.stack(states, axis=1),
            "state32": state[:, 7].copy(), "features32": state[:, 7] @ model.features}


def replay_drive(model, drive):
    """Replay actual post-tanh receiver drive, not a regrouped external sum."""
    if drive.dtype != np.float32 or drive.ndim != 2 or drive.shape[1] != STEPS or not np.all(np.isfinite(drive)):
        raise ValueError("wrong recorded receiver drive")
    state = model.initial(len(drive))
    states = []
    for t in range(STEPS):
        padded = np.zeros((len(drive), CELLS), dtype=np.float32)
        padded[:, 7] = drive[:, t]
        state = model.step32(state, padded)
        states.append(state[:, 7].copy())
    return {"steps32": np.stack(states, axis=1), "state32": state[:, 7].copy(),
            "features32": state[:, 7] @ model.features}


def transcript_features(record):
    """A fixed 320-coordinate grid: delivered payloads and receipt bits.

    Time and port are the fixed array axes.  The local final query is a separate
    common gate for every view; no source-local event kind is supplied.
    """
    n = validate(record)
    return np.concatenate((record["payload32"].reshape(n, 240),
                           record["received"].reshape(n, 80).astype(np.float32)), axis=1)
