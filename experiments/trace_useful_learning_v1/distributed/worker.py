#!/usr/bin/env python3
"""Single-thread, standard-library-only Q24 sufficient-statistics worker.

Input is an explicit synthetic shard on stdin. No files, environment variables,
network connections, subprocesses, or user trajectories are accessed.
"""

import hashlib
import json
import sys
import time

Q24 = 1 << 24


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def compute(raw):
    if not 0 < len(raw) < 100000:
        raise ValueError("input byte limit")
    payload = json.loads(raw)
    if payload["schema"] != "hepta.cross-host-q48-input.v1":
        raise ValueError("input schema")
    contract, rows = payload["contract"], payload["rows"]
    width, actions = contract["feature_width"], len(contract["action_ids"])
    if not 1 <= width <= 64 or not 1 <= actions <= 16 or not 1 <= len(rows) <= 65536:
        raise ValueError("bounded dimensions")
    if len(set(contract["action_ids"])) != actions:
        raise ValueError("duplicate action")
    coordinates = width + 1
    gram = [[0] * coordinates for _ in range(coordinates)]
    rhs = [[0] * actions for _ in range(coordinates)]
    sample_ids = set()
    start_cpu = time.process_time()
    for row in rows:
        identifier = row["sample_id"]
        if len(identifier) != 64 or any(c not in "0123456789abcdef" for c in identifier):
            raise ValueError("sample identity")
        if identifier in sample_ids:
            raise ValueError("duplicate sample")
        sample_ids.add(identifier)
        features, targets = row["features_q24"], row["targets_q24"]
        if len(features) != width or len(targets) != actions:
            raise ValueError("row dimensions")
        if any(type(v) is not int or abs(v) > 8 * Q24 for v in features + targets):
            raise ValueError("bounded integer values")
        augmented = features + [Q24]
        for j, xj in enumerate(augmented):
            for k, xk in enumerate(augmented):
                gram[j][k] += xj * xk
            for a, ya in enumerate(targets):
                rhs[j][a] += xj * ya
    cpu_seconds = time.process_time() - start_cpu
    if any(abs(v) >= (1 << 127) for matrix in (gram, rhs) for row in matrix for v in row):
        raise ValueError("signed i128 capacity")
    return {
        "schema": "hepta.cross-host-q48-result.v1",
        "host_alias": payload["host_alias"],
        "python_version": ".".join(str(v) for v in sys.version_info[:3]),
        "python_platform": sys.platform,
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "contract_sha256": hashlib.sha256(encoded(contract)).hexdigest(),
        "sample_ids_sha256": hashlib.sha256(encoded(sorted(sample_ids))).hexdigest(),
        "sample_count": len(rows),
        "feature_width": width,
        "action_count": actions,
        "gram_q48": gram,
        "rhs_q48_feature_major": rhs,
        "integer_arithmetic": "Python arbitrary precision; every result fits signed i128",
        "compute_cpu_seconds": cpu_seconds,
        "training_or_publication_permission": False,
    }


if __name__ == "__main__":
    result = encoded(compute(sys.stdin.buffer.read(100001))) + b"\n"
    if len(result) > 16384:
        raise ValueError("output byte limit")
    sys.stdout.buffer.write(result)
