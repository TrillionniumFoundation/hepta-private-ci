"""Fixed learners and local cell packet simulation; no production authority."""
import hashlib
import json
import struct

import numpy as np

from study_common import check_weights, clock, elapsed, json_bytes, normal_diagnostics


def sgd(x, y, learning_rate, epochs, seed, regularizer=0.01, capture_epochs=()):
    weights = np.zeros((7, 64), dtype=np.float64)
    rng = np.random.Generator(np.random.PCG64(seed))
    checkpoints, updates = {}, 0
    for epoch in range(epochs):
        order = rng.permutation(len(x))
        step = learning_rate / (1.0 + 0.2 * epoch)
        for offset in range(0, len(x), 32):
            indices = order[offset:offset + 32]
            xb, yb = x[indices], y[indices]
            gradient = (xb @ weights.T - yb).T @ xb / len(xb) + regularizer * weights
            weights -= step * gradient
            check_weights(weights)
            updates += 1
        if epoch + 1 in capture_epochs:
            checkpoints[epoch + 1] = weights.copy()
    return weights, checkpoints, updates


def delta_update(weights, x, y):
    clips = 0
    for key, target in zip(x, y, strict=True):
        error = target - weights @ key
        norm = max(1.0, float(key @ key))
        raw = 0.9975 * weights + (0.25 / norm) * np.outer(error, key)
        clips += int(np.count_nonzero(np.abs(raw) > 8.0))
        np.clip(raw, -8.0, 8.0, out=weights)
        weights[weights == 0.0] = 0.0
        check_weights(weights)
    return clips


def rls_update(weights, covariance, x, y):
    for key, target in zip(x, y, strict=True):
        projected = covariance @ key
        denominator = 1.0 + float(key @ projected)
        if not np.isfinite(denominator) or denominator <= 0:
            raise ValueError("nonpositive/nonfinite RLS denominator")
        weights += np.outer(target - weights @ key, projected / denominator)
        covariance -= np.outer(projected, projected) / denominator
        check_weights(weights)
    if not np.isfinite(covariance).all():
        raise ValueError("nonfinite RLS covariance")


def prototypes(sums):
    weights = sums.copy()
    lengths = np.linalg.norm(weights, axis=1)
    np.divide(weights, lengths[:, None], out=weights, where=lengths[:, None] != 0)
    check_weights(weights)
    return weights


def packet(method, cell, cells, identities, arrays, config):
    header = {
        "schema": "snips.lexical64.cell-packet.v1", "method": method,
        "cell": cell, "cells": cells, "rows": len(identities),
        "shapes": [list(array.shape) for array in arrays],
        "data_manifest_sha256": config["data_manifest_sha256"],
        "feature_seed_domain": config["seed_domain"],
        "identity_meaning": "input coverage only; not evidence of truthful statistics",
        "float_encoding": "IEEE-754 binary64 little-endian C-order",
    }
    encoded = json_bytes(header)
    return struct.pack(">I", len(encoded)) + encoded + b"".join(identities) + b"".join(np.asarray(a, dtype="<f8").tobytes() for a in arrays)


def unpack(payload, method, cell, cells, config):
    length = struct.unpack(">I", payload[:4])[0]
    header = json.loads(payload[4:4 + length])
    if (header["method"], header["cell"], header["cells"], header["data_manifest_sha256"]) != (
        method, cell, cells, config["data_manifest_sha256"]
    ):
        raise ValueError("cell packet scope mismatch")
    offset = 4 + length
    identities = [payload[offset + i * 32:offset + (i + 1) * 32] for i in range(header["rows"])]
    offset += 32 * header["rows"]
    arrays = []
    expected = {"ridge": [[64, 64], [64, 7]], "sgd": [[7, 64]], "delta_reference": [[7, 64]], "prototype": [[7, 64], [7]]}[method]
    if header["shapes"] != expected:
        raise ValueError("unexpected cell array dimensions")
    for shape in header["shapes"]:
        size = int(np.prod(shape)) * 8
        array = np.frombuffer(payload, dtype="<f8", count=size // 8, offset=offset).reshape(shape).copy()
        if not np.isfinite(array).all():
            raise ValueError("nonfinite cell statistic")
        arrays.append(array)
        offset += size
    if offset != len(payload) or any(len(identity) != 32 for identity in identities):
        raise ValueError("cell packet length mismatch")
    return identities, arrays


def fit(method, x, y, labels, identities, cells, selected, config):
    prior = len(x) * config["objective"]["lambda"]
    extra, state, packets = {}, {}, []
    if cells == 1:
        if method == "ridge":
            started = clock()
            gram, cross = x.T @ x, x.T @ y
            extra["statistics"] = elapsed(started)
            started = clock()
            weights = np.linalg.solve(gram + prior * np.eye(64), cross).T
            extra["solve"] = elapsed(started)
            extra["numerical"] = normal_diagnostics(weights, gram, cross, prior)
            state = {"gram": gram, "cross": cross}
        elif method == "rls":
            weights = np.zeros((7, 64))
            covariance = np.eye(64) / prior
            rls_update(weights, covariance, x, y)
            minimum = float(np.linalg.eigvalsh(covariance)[0])
            extra["covariance_min_eigenvalue"] = minimum
            extra["covariance_gate"] = minimum > 0
            state = {"covariance": covariance}
        elif method == "sgd":
            weights, _, extra["gradient_updates"] = sgd(x, y, selected["learning_rate"], selected["epochs"], config["seed"])
        elif method == "delta_reference":
            weights = np.zeros((7, 64))
            extra["clip_events"] = delta_update(weights, x, y)
        elif method == "prototype":
            sums, counts = y.T @ x, y.sum(axis=0)
            weights = prototypes(sums)
            state = {"sums": sums, "counts": counts}
        else:
            raise ValueError("unknown method")
    else:
        if method == "rls":
            raise ValueError("RLS is preregistered only as central recursive execution")
        expected = {identity: int(label) % cells for identity, label in zip(identities, labels, strict=True)}
        if len(expected) != len(identities):
            raise ValueError("duplicate input identity")
        for cell in range(cells):
            indices = np.flatnonzero(labels % cells == cell)
            local_x, local_y = x[indices], y[indices]
            if method == "ridge":
                arrays = [local_x.T @ local_x, local_x.T @ local_y]
            elif method == "prototype":
                arrays = [local_y.T @ local_x, local_y.sum(axis=0)]
            elif method == "sgd":
                weights, _, updates = sgd(local_x, local_y, selected["learning_rate"], selected["epochs"], config["seed"])
                extra["gradient_updates"] = extra.get("gradient_updates", 0) + updates
                arrays = [weights]
            else:
                weights = np.zeros((7, 64))
                extra["clip_events"] = extra.get("clip_events", 0) + delta_update(weights, local_x, local_y)
                arrays = [weights]
            packets.append(packet(method, cell, cells, [identities[i] for i in indices], arrays, config))
        seen, aggregate = set(), None
        for cell, payload in enumerate(packets):
            received_ids, arrays = unpack(payload, method, cell, cells, config)
            unique = set(received_ids)
            if len(unique) != len(received_ids) or unique & seen or any(expected.get(identity) != cell for identity in unique):
                raise ValueError("duplicate or incorrectly routed source identity")
            seen.update(unique)
            if method in ("sgd", "delta_reference"):
                arrays = [arrays[0] * len(received_ids) / len(x)]
            if aggregate is None:
                aggregate = [array.copy() for array in arrays]
            else:
                for total, array in zip(aggregate, arrays, strict=True):
                    total += array
        if seen != set(expected):
            raise ValueError("incomplete source coverage")
        if method == "ridge":
            gram, cross = aggregate
            weights = np.linalg.solve(gram + prior * np.eye(64), cross).T
            extra["numerical"] = normal_diagnostics(weights, gram, cross, prior)
            state = {"gram": gram, "cross": cross}
        elif method == "prototype":
            weights = prototypes(aggregate[0])
            state = {"sums": aggregate[0], "counts": aggregate[1]}
        else:
            weights = aggregate[0]
        extra["coverage"] = {
            "rows": len(seen), "digest": hashlib.sha256(b"".join(sorted(seen))).hexdigest(),
            "gate": True, "scope": "coverage only, no statistic-truth or PoUW claim",
        }
    check_weights(weights)
    extra["wire_bytes"] = sum(map(len, packets))
    extra["max_abs_weight"] = float(np.max(np.abs(weights)))
    return weights, state, packets, extra
