"""Task-nested comparison of 32-byte temporal packets and locally maintained state."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np

from moments import quantize, solve
from prefix import ACTIONS, DOMAINS, Q, root
from temporal import episodes, features, half


SPARSE = ("native15", "lag15", "residual15")
PACKETS = (*SPARSE, "dense4")
BINS = (1 << 15) - 1


def encode(v, dense=False):
    """64 unsigned Q24 coordinates. Emit exactly 256 bits, including padding."""
    if v.dtype != np.int64 or v.shape != (64,) or v.min() < 0 or v.max() > Q:
        raise ValueError("expected 64 bounded Q24 coordinates")
    # Small dyadic numbers with exact products before nearest-even rounding.
    codes = np.rint(v * (15 if dense else BINS) / Q).astype(np.int64)
    if dense:
        return (codes[::2] * 16 + codes[1::2]).astype("u1").tobytes()
    keep = np.argsort(-v, kind="stable")[:12]
    keep = np.sort(keep[codes[keep] > 0])
    word = len(keep)
    for i in keep:
        word = (word << 21) | (int(i) << 15) | int(codes[i])
    return (word << (21 * (12 - len(keep)))).to_bytes(32, "big")


def decode(packet, dense=False):
    if len(packet) != 32:
        raise ValueError("wrong packet size")
    if dense:
        b = np.frombuffer(packet, dtype=np.uint8).astype(np.int64)
        codes = np.column_stack((b >> 4, b & 15)).ravel()
        return np.rint(codes * Q / 15).astype(np.int64)
    word = int.from_bytes(packet, "big")
    size = word >> 252
    if size > 12 or word & ((1 << (21 * (12 - size))) - 1):
        raise ValueError("bad count or nonzero padding")
    codes = np.zeros(64, dtype=np.int64)
    last = -1
    for k in range(size):
        item = word >> (21 * (11 - k))
        i, code = (item >> 15) & 63, item & BINS
        if i <= last or not code:
            raise ValueError("noncanonical slot")
        codes[i], last = code, i
    return np.rint(codes * Q / BINS).astype(np.int64)


def transmit(mode, x, current, previous, history):
    if mode == "native15":
        message = current
    elif mode == "lag15":
        message = previous
    elif mode == "residual15":
        message = 2 * np.abs(history - x * Q)
    elif mode == "dense4":
        message = history
    else:
        raise ValueError("unknown mode")
    packet = encode(message, mode == "dense4")
    z = decode(packet, mode == "dense4")
    if mode == "lag15":
        output = x * (Q // 2) + half(z)
    elif mode == "residual15":
        output = x * Q + (1 - 2 * x) * half(z)
    else:
        output = z
    return packet, output, int(np.count_nonzero(z))


def roundtrip(packet, matrices):
    raw = np.rint(matrices["trace"] * Q).astype(np.int64)
    dense = np.rint(matrices["dense_ema"] * Q).astype(np.int64)
    stats, added = {}, {"native_q24": raw / Q, "local": dense / Q}
    for mode in PACKETS:
        packets = bytearray()
        restored = []
        i = count = 0
        for episode in packet["episodes"]:
            previous = np.zeros(64, dtype=np.int64)
            local = np.zeros(64, dtype=np.int64)
            for bits in episode["features"]:
                x = np.asarray(bits, dtype=np.int64)
                local = x * (Q // 2) + half(local)
                if not np.array_equal(local, dense[i]):
                    raise ValueError("receiver-side recurrence mismatch")
                payload, recovered, used = transmit(mode, x, raw[i], previous, dense[i])
                packets.extend(payload)
                count += used
                restored.append(recovered)
                previous = raw[i]
                i += 1
        if len(packets) != 32 * len(raw) or i != len(raw):
            raise ValueError("packet accounting")
        added[mode] = np.array(restored) / Q
        stats[mode] = {
            "bytes": len(packets), "wire_sha256": sha256(packets).hexdigest(),
            "mean_nonzero_sent": count / i,
            "coordinate_mse": float(np.mean((added[mode] - dense / Q) ** 2)),
        }
    return stats, added


def folds(indices, groups, count):
    _, ordinal = np.unique(groups[indices], return_inverse=True)
    if len(np.unique(ordinal)) < count:
        raise ValueError("not enough tasks")
    for k in range(count):
        test = ordinal % count == k
        yield indices[~test], indices[test]


def score(design, labels, groups, fit_ids, valid_ids, two_heads):
    prediction = np.full(len(valid_ids), -2)
    for speaker in ((0, 1) if two_heads else (None,)):
        train = fit_ids if speaker is None else fit_ids[design[fit_ids, 0] == speaker]
        mask = np.ones(len(valid_ids), bool) if speaker is None else design[valid_ids, 0] == speaker
        if not len(train):
            raise ValueError("empty fit")
        z = design[train]
        w = np.asarray(quantize(solve(z.T @ z, z.T @ labels[train])), dtype=np.int64)
        q = np.rint(design[valid_ids[mask]] * Q).astype(np.int64)
        logits = q @ w.T
        unique = (logits == logits.max(axis=1, keepdims=True)).sum(axis=1) == 1
        prediction[mask] = np.where(unique, logits.argmax(axis=1), -1)
    if np.any(prediction == -2):
        raise ValueError("missing prediction")
    _, code = np.unique(groups[valid_ids], return_inverse=True)
    hit = prediction == labels[valid_ids].argmax(axis=1)
    return np.bincount(code, weights=hit) / np.bincount(code), int(sum(prediction == -1))


def choose(folded, options):
    # Stable first maximum. Only inner validation task scores enter this choice.
    return max(options, key=lambda key: np.concatenate(folded[key]).mean())


def nested(designs, labels, groups, two_heads):
    collected = {name: [] for name in (*designs, "picked_sparse", "picked_packet")}
    ties = dict.fromkeys(collected, 0)
    selected = []
    for outer_train, outer_valid in folds(np.arange(len(labels)), groups, 4):
        inner = {name: [] for name in PACKETS}
        for train, valid in folds(outer_train, groups, 3):
            for name in PACKETS:
                inner[name].append(score(designs[name], labels, groups, train, valid, two_heads)[0])
        picks = {"picked_sparse": choose(inner, SPARSE), "picked_packet": choose(inner, PACKETS)}
        selected.append({**picks, "inner": {k: float(np.concatenate(v).mean()) for k, v in inner.items()}})
        scored = {k: score(x, labels, groups, outer_train, outer_valid, two_heads) for k, x in designs.items()}
        for key in collected:
            acc, rejected = scored[picks.get(key, key)]
            collected[key].append(acc)
            ties[key] += rejected
    totals = {key: np.concatenate(values) for key, values in collected.items()}
    metrics = {}
    for key, a in totals.items():
        delta = totals["picked_sparse"] - a
        metrics[key] = dict(macro=float(a.mean()), ties=ties[key],
                            sparse_selection_minus_control=float(delta.mean()),
                            wins=int(sum(delta > 0)), losses=int(sum(delta < 0)), equal=int(sum(delta == 0)))
    return {"picks": selected, "metrics": metrics}


def study(binary, archive, domain):
    packet, steps = episodes(archive, domain)
    matrices, audit = features(binary, packet)
    stats, added = roundtrip(packet, matrices)
    x = np.array([s.x for s in steps], dtype=float)
    labels = np.eye(len(ACTIONS[domain]))[[s.y for s in steps]]
    groups = np.array([s.source for s in steps])
    designs = {key: np.column_stack((x, m, np.ones(len(x)))) for key, m in added.items()}
    return {
        "packet_root": root(packet), "activation_root": audit["trace"]["activations_root"],
        "rows": len(x), "tasks": len(np.unique(groups)), "wire": stats,
        "pooled": nested(designs, labels, groups, False),
        "speaker": nested(designs, labels, groups, True),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    result = {d: study(args.binary.resolve(), os.environ["TAU"], d) for d in DOMAINS}
    print(json.dumps(result, sort_keys=True, allow_nan=False, separators=(",", ":")))
