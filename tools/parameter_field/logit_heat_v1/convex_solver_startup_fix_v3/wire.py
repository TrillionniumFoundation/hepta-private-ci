"""Typed same-parent raw statistics, serialized logical workers and accounting."""
import io
import json
from pathlib import Path
import struct
import time

import numpy as np

from core import Data, array_hash, parameter, raw_statistics


def frame(header, values):
    metadata = json.dumps(header, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    values = np.asarray(values, dtype="<f8").ravel()
    if len(metadata) > 65536 or not np.isfinite(values).all():
        raise ValueError("bounded finite wire frame")
    return struct.pack("<I", len(metadata)) + metadata + values.tobytes()


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def unframe(blob):
    if not 4 <= len(blob) <= 1_100_000:
        raise ValueError("frame byte limit")
    length = struct.unpack("<I", blob[:4])[0]
    if length > 65536 or 4+length > len(blob) or (len(blob)-4-length) % 8:
        raise ValueError("frame lengths")
    header = json.loads(blob[4:4+length], object_pairs_hook=unique_object)
    values = np.frombuffer(blob[4+length:], dtype="<f8")
    if not isinstance(header, dict) or not np.isfinite(values).all():
        raise ValueError("finite typed frame")
    return header, values


def binding(data_id, protocol_id, shard, ids, b, mode, direction):
    return {"schema": "hepta.logit.raw-statistic.v1", "dataset": data_id,
            "protocol": protocol_id, "shard": shard, "ids": [int(i) for i in ids],
            "shape": list(b.shape), "parent": array_hash(b), "mode": mode,
            "direction": None if direction is None else array_hash(direction)}


def flatten_statistics(raw, mode):
    parts = [np.asarray([raw["weight"], raw["loss"]])]
    if mode != "loss":
        parts += [raw["gradient"].ravel(), raw[mode].ravel()]
    return np.concatenate(parts)


def read_statistics(blob, expected_binding, shape, weight):
    header, values = unframe(blob)
    if header != {"kind": "reply", "binding": expected_binding}:
        raise ValueError("reply identity/coverage/parent/mode/direction")
    mode, count = expected_binding["mode"], int(np.prod(shape))
    expected_size = 2 if mode == "loss" else 2+count+(count*count if mode == "hessian" else count)
    if len(values) != expected_size or values[0] != weight or values[1] < 0:
        raise ValueError("raw statistic shape, weight or loss")
    out = {"weight": weight, "loss": float(values[1])}
    if mode != "loss":
        out["gradient"] = values[2:2+count].reshape(shape).copy()
        out[mode] = values[2+count:].reshape((count, count) if mode == "hessian" else shape).copy()
    return out


class Worker:
    def __init__(self, blob, global_identity, protocol, shard):
        with np.load(io.BytesIO(blob), allow_pickle=False) as arrays:
            if set(arrays.files) != {"x", "y", "w", "ids", "classes"}:
                raise ValueError("shard data fields")
            self.data = Data.build(arrays["x"], arrays["y"], arrays["w"], arrays["ids"], int(arrays["classes"]))
        self.global_identity, self.protocol, self.shard = global_identity, protocol, shard

    def handle(self, request):
        header, values = unframe(request)
        claimed = header.get("binding", {})
        mode, count = claimed.get("mode"), int(np.prod(self.data.shape))
        if mode not in ("loss", "hessian", "hvp") or len(values) != count*(2 if mode == "hvp" else 1):
            raise ValueError("request shape or mode")
        b = parameter(self.data, values[:count].reshape(self.data.shape))
        d = parameter(self.data, values[count:].reshape(self.data.shape)) if mode == "hvp" else None
        expected = binding(self.global_identity, self.protocol, self.shard, self.data.ids, b, mode, d)
        if header != {"kind": "request", "binding": expected}:
            raise ValueError("request identity/coverage/parent/mode/direction")
        raw = raw_statistics(self.data, b, mode, d)
        return frame({"kind": "reply", "binding": expected}, flatten_statistics(raw, mode))


class Oracle:
    """Central evaluation or ordered, serialized logical shard evaluation.

    The worker protocol is portable, but this class runs workers sequentially in
    the same process. Its byte counts are actual encoded bytes, not network IO.
    """
    def __init__(self, data, partitions, protocol, serialized=False, directory=None):
        groups = [np.asarray(g, dtype=np.int64) for g in partitions]
        if (any(g.ndim != 1 or not len(g) for g in groups) or
                not np.array_equal(np.sort(np.concatenate(groups)), np.arange(len(data.y)))):
            raise ValueError("exact disjoint row coverage")
        self.data, self.shape, self.protocol = data, data.shape, protocol
        self.serialized, self.groups, self.phase = serialized, groups, "training"
        if not serialized and (len(groups) != 1 or not np.array_equal(groups[0], np.arange(len(data.y)))):
            raise ValueError("central full-data order")
        self.directory = None if directory is None else Path(directory)
        if self.directory is not None and serialized:
            self.directory.mkdir(parents=True, exist_ok=False)
        self.workers = []
        self.cost = {"queries": 0, "shard_evaluations": 0, "input_bytes": 0,
                     "request_bytes": 0, "reply_bytes": 0, "raw_numeric_reply_bytes": 0,
                     "serialization_coordinator_wall_seconds": 0.0, "worker_wall_seconds": 0.0,
                     "worker_compute_includes_decode_encode": True,
                     "rows_evaluated": {"loss": 0, "hessian": 0, "hvp": 0}, "rounds": []}
        if serialized:
            for shard, positions in enumerate(groups):
                stream = io.BytesIO()
                np.savez(stream, x=data.x[positions], y=data.y[positions], w=data.w[positions],
                         ids=data.ids[positions], classes=data.classes)
                blob = stream.getvalue()
                self.cost["input_bytes"] += len(blob)
                if self.directory is not None:
                    (self.directory / f"input_{shard:02d}.npz").write_bytes(blob)
                self.workers.append(Worker(blob, data.identity, protocol, shard))

    def query(self, b, mode, direction=None):
        b = parameter(self.data, b)
        if direction is not None:
            direction = parameter(self.data, direction)
        if (mode == "hvp") != (direction is not None):
            raise ValueError("direction required exactly for HVP")
        if mode not in ("loss", "hessian", "hvp"):
            raise ValueError("mode")
        self.cost["queries"] += 1
        self.cost["rows_evaluated"][mode] += len(self.data.y)
        if not self.serialized:
            self.cost["shard_evaluations"] += 1
            return raw_statistics(self.data, b, mode, direction)
        contributions, round_cost = [], {"query": self.cost["queries"], "phase": self.phase,
                                         "mode": mode, "parent": array_hash(b), "request_bytes": 0,
                                         "reply_bytes": 0, "workers": len(self.workers)}
        for shard, worker in enumerate(self.workers):
            start = time.perf_counter()
            expected = binding(self.data.identity, self.protocol, shard, worker.data.ids, b, mode, direction)
            values = b.ravel() if direction is None else np.concatenate([b.ravel(), direction.ravel()])
            request = frame({"kind": "request", "binding": expected}, values)
            self.cost["serialization_coordinator_wall_seconds"] += time.perf_counter()-start
            start = time.perf_counter()
            reply = worker.handle(request)
            self.cost["worker_wall_seconds"] += time.perf_counter()-start
            start = time.perf_counter()
            contribution = read_statistics(reply, expected, self.shape, worker.data.weight)
            contributions.append(contribution)
            self.cost["serialization_coordinator_wall_seconds"] += time.perf_counter()-start
            self.cost["shard_evaluations"] += 1
            for field, blob in (("request_bytes", request), ("reply_bytes", reply)):
                self.cost[field] += len(blob)
                round_cost[field] += len(blob)
            self.cost["raw_numeric_reply_bytes"] += flatten_statistics(contribution, mode).nbytes
            if self.directory is not None:
                stem = f"q{self.cost['queries']:03d}_s{shard:02d}"
                (self.directory / (stem+".request.bin")).write_bytes(request)
                (self.directory / (stem+".reply.bin")).write_bytes(reply)
        self.cost["rounds"].append(round_cost)
        combined = {"weight": sum(r["weight"] for r in contributions),
                    "loss": sum(r["loss"] for r in contributions)}
        if combined["weight"] != self.data.weight:
            raise ValueError("global raw mass")
        if mode != "loss":
            combined["gradient"] = sum((r["gradient"] for r in contributions), np.zeros(self.shape))
            combined[mode] = sum((r[mode] for r in contributions), np.zeros_like(contributions[0][mode]))
        return combined
