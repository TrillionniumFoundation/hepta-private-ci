"""Frozen numeric owner; Python standard library only, no model or networking."""

import hashlib
import json
import math
import platform
import resource
import time


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def matrix(value, rows, columns, name):
    if not isinstance(value, list) or len(value) != rows:
        raise ValueError(name + ": unexpected row count")
    out = []
    for row in value:
        if not isinstance(row, list) or len(row) != columns:
            raise ValueError(name + ": unexpected column count")
        if any(type(x) not in (int, float) or not math.isfinite(x) for x in row):
            raise ValueError(name + ": nonfinite or nonnumeric entry")
        out.append([float(x) for x in row])
    return out


def column_norms(value):
    return [math.hypot(*(row[j] for row in value)) for j in range(len(value[0]))]


def validate_shard(shard, protocol):
    if shard["schema"] != "hepta.pft.numeric-owner-shard.v1":
        raise ValueError("unexpected shard schema")
    owner = shard["owner"]
    if owner not in ("owner0", "owner1"):
        raise ValueError("unexpected owner")
    if shard["source_input_sha256"] != protocol["source_input_sha256"]:
        raise ValueError("unexpected source input")
    start, stop = protocol["column_partitions"][owner]
    if shard["column_range"] != [start, stop] or stop - start != 58:
        raise ValueError("unexpected owner column partition")
    if [x["id"] for x in shard["stages"]] != protocol["stage_ids"]:
        raise ValueError("unexpected stage order")
    return [(x["id"], matrix(x["D"], 2, 58, "owner D")) for x in shard["stages"]]


def phase_one(shard, protocol):
    stages = validate_shard(shard, protocol)
    started = time.perf_counter()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = []
    for stage, d in stages:
        gram = [[math.fsum(d[i][k] * d[j][k] for k in range(58))
                 for j in range(2)] for i in range(2)]
        if not all(math.isfinite(x) for row in gram for x in row):
            raise ValueError("nonfinite owner Gram")
        result.append({"id": stage, "gram": gram})
    after = resource.getrusage(resource.RUSAGE_SELF)
    return result, {"compute_wall_seconds": time.perf_counter() - started,
                    "compute_cpu_user_seconds": after.ru_utime - usage.ru_utime,
                    "compute_cpu_system_seconds": after.ru_stime - usage.ru_stime}


def phase_two(shard, protocol, message):
    stages = validate_shard(shard, protocol)
    if message["schema"] != "hepta.pft.numeric-owner-message.v1" or message["owner"] != shard["owner"]:
        raise ValueError("unexpected second phase identity")
    if [x["id"] for x in message["stages"]] != protocol["stage_ids"]:
        raise ValueError("unexpected second phase stage order")
    a = float(protocol["effort"])
    prepared = [(sid, d, matrix(msg["dual"], 2, 3, "dual"),
                 matrix(msg["q_effective"], 2, 3, "q_effective"))
                for (sid, d), msg in zip(stages, message["stages"])]
    started = time.perf_counter()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = []
    for stage, d, dual, q_effective in prepared:
        actions = [[-math.fsum(d[i][k] * dual[i][j] for i in range(2))
                    for j in range(3)] for k in range(58)]
        shift = [[math.fsum(d[i][k] * actions[k][j] for k in range(58))
                  for j in range(3)] for i in range(2)]
        residual = [[math.fsum([a * actions[k][j]] +
                              [d[i][k] * q_effective[i][j] for i in range(2)])
                     for j in range(3)] for k in range(58)]
        for name, value, nr, nc in [("action", actions, 58, 3), ("shift", shift, 2, 3), ("residual", residual, 58, 3)]:
            matrix(value, nr, nc, name)
        result.append({"id": stage, "actions": actions, "shift": shift,
                       "residual_norm_using_supplied_q_effective": column_norms(residual),
                       "action_norm_per_rhs": column_norms(actions)})
    after = resource.getrusage(resource.RUSAGE_SELF)
    return result, {"compute_wall_seconds": time.perf_counter() - started,
                    "compute_cpu_user_seconds": after.ru_utime - usage.ru_utime,
                    "compute_cpu_system_seconds": after.ru_stime - usage.ru_stime}


def run(phase, shard_raw, protocol_raw, message_raw=None):
    started = time.perf_counter()
    protocol = json.loads(protocol_raw)
    shard = json.loads(shard_raw)
    if protocol["schema"] != "hepta.pft.two-physical-owner-protocol.v1":
        raise ValueError("unexpected protocol schema")
    if phase == 1:
        stages, cost = phase_one(shard, protocol)
    elif phase == 2 and message_raw is not None:
        message = json.loads(message_raw)
        if message["shard_sha256"] != digest(shard_raw) or message["protocol_sha256"] != digest(protocol_raw):
            raise ValueError("second phase message does not bind pinned inputs")
        stages, cost = phase_two(shard, protocol, message)
    else:
        raise ValueError("unexpected phase")
    return {"schema": "hepta.pft.numeric-owner-result.v1", "owner": shard["owner"], "phase": phase,
            "protocol_sha256": digest(protocol_raw), "raw_input_sha256": digest(shard_raw),
            "raw_input_bytes": len(shard_raw),
            "message_sha256": None if message_raw is None else digest(message_raw),
            "message_bytes": 0 if message_raw is None else len(message_raw),
            "stages": stages, "cost": cost,
            "environment": {"python": platform.python_version(), "system": platform.system(),
                            "machine": platform.machine(), "numeric_backend": "python-stdlib-math.fsum"},
            "python_wall_before_serialization_seconds": time.perf_counter() - started,
            "maximum_process_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
