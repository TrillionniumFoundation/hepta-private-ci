"""Finite full-softmax owner protocol; trusted single-host process boundary."""
import argparse
import base64
import hashlib
import json
import os
import select
import struct
import sys
import time

import numpy as np

MAX_FRAME = 64 * 1024 * 1024
KEYS = ("phi", "base", "labels", "weights", "anchor_phi", "anchor_base",
        "anchor_probs", "anchor_weights")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def log_probs(z):
    z = z - np.max(z, axis=1, keepdims=True)
    return z - np.log(np.exp(z).sum(axis=1, keepdims=True))


def evaluate(b, data):
    """Local data term only; the coordinator adds the prior once."""
    lp = log_probs(data["base"] + data["phi"] @ b.T)
    diff = np.exp(lp)
    diff[np.arange(len(lp)), data["labels"]] -= 1
    loss = -np.dot(data["weights"], lp[np.arange(len(lp)), data["labels"]])
    grad = (data["weights"][:, None] * diff).T @ data["phi"]
    ap = log_probs(data["anchor_base"] + data["anchor_phi"] @ b.T)
    q = data["anchor_probs"]
    lq = np.zeros_like(q)
    np.log(q, out=lq, where=q > 0)
    loss += np.dot(data["anchor_weights"], np.sum(q * (lq - ap), axis=1))
    grad += (data["anchor_weights"][:, None] * (np.exp(ap) - q)).T @ data["anchor_phi"]
    return float(loss), grad


def validate_data(data, full):
    n, d = data["phi"].shape
    m = data["base"].shape[1]
    a = len(data["anchor_phi"])
    shapes = {"base": (n, m), "labels": (n,), "weights": (n,),
              "anchor_phi": (a, d), "anchor_base": (a, m),
              "anchor_probs": (a, m), "anchor_weights": (a,)}
    if n < 1 or a < 1 or m < 2 or d < 1:
        raise ValueError("EMPTY_OR_INVALID_DIMENSION")
    if any(data[k].shape != shape for k, shape in shapes.items()):
        raise ValueError("SHAPE_MISMATCH")
    if any(not np.isfinite(data[k]).all() for k in KEYS):
        raise ValueError("NONFINITE_DATA")
    if data["labels"].dtype.kind not in "iu" or np.any(data["labels"] < 0) or np.any(data["labels"] >= m):
        raise ValueError("BAD_LABELS")
    if np.any(data["weights"] < 0) or np.any(data["anchor_weights"] < 0):
        raise ValueError("NEGATIVE_WEIGHT")
    q = data["anchor_probs"]
    if np.any(q < 0) or not np.allclose(q.sum(axis=1), 1, atol=1e-13, rtol=0):
        raise ValueError("BAD_ANCHOR_PROBABILITIES")
    if not np.allclose(q, np.exp(log_probs(data["anchor_base"])), atol=1e-13, rtol=0):
        raise ValueError("ANCHOR_PARENT_MISMATCH")
    if full and not np.isclose(data["weights"].sum(), 1, atol=1e-13, rtol=0):
        raise ValueError("FULL_WEIGHT_NOT_ONE")
    return m, d


def pack(meta, array=None):
    record = {"meta": meta}
    if array is not None:
        array = np.ascontiguousarray(array, dtype="<f8")
        record["array"] = {"shape": list(array.shape), "f64le": base64.b64encode(array.tobytes()).decode()}
    raw = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
    if len(raw) > MAX_FRAME:
        raise ValueError("FRAME_TOO_LARGE")
    return struct.pack("!I", len(raw)) + raw


def unpack(raw):
    record = json.loads(raw)
    if "array" not in record:
        return record["meta"], None
    spec = record["array"]
    shape = spec["shape"]
    if not isinstance(shape, list) or len(shape) != 2 or any(type(x) is not int or x < 1 for x in shape):
        raise ValueError("BAD_ARRAY_SHAPE")
    data = base64.b64decode(spec["f64le"], validate=True)
    if len(data) != shape[0] * shape[1] * 8:
        raise ValueError("BAD_ARRAY_BYTES")
    array = np.frombuffer(data, dtype="<f8").reshape(shape)
    if not np.isfinite(array).all():
        raise ValueError("NONFINITE_ARRAY")
    return record["meta"], array


def transfer(fd, content=None, length=0, timeout=30, deadline=None):
    if deadline is None:
        deadline = time.monotonic() + timeout
    result = bytearray()
    remaining = len(content) if content is not None else length
    while remaining:
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("FRAME_DEADLINE")
        read, write, _ = select.select([fd] if content is None else [], [fd] if content is not None else [], [], left)
        if not read and not write:
            raise TimeoutError("FRAME_DEADLINE")
        try:
            if content is None:
                chunk = os.read(fd, min(remaining, 65536))
                if not chunk:
                    raise EOFError("OWNER_EOF")
                result.extend(chunk)
                remaining -= len(chunk)
            else:
                sent = os.write(fd, content[len(content) - remaining:len(content) - remaining + 65536])
                remaining -= sent
        except BlockingIOError:
            continue
    return bytes(result)


def receive(fd, timeout=30):
    deadline = time.monotonic() + timeout
    count = struct.unpack("!I", transfer(fd, length=4, deadline=deadline))[0]
    if count < 2 or count > MAX_FRAME:
        raise ValueError("BAD_FRAME_LENGTH")
    raw = transfer(fd, length=count, deadline=deadline)
    meta, array = unpack(raw)
    return meta, array, 4 + count


def worker(args):
    os.set_blocking(0, False)
    os.set_blocking(1, False)
    raw = open(args.shard, "rb").read()
    if sha(raw) != args.shard_sha:
        raise ValueError("SHARD_IDENTITY_MISMATCH")
    with np.load(args.shard, allow_pickle=False) as z:
        data = {key: z[key] for key in KEYS}
    shape = validate_data(data, False)
    initial = {"status": "ready", "owner": args.owner, "model_id": args.model_id,
               "session": args.session, "pid": os.getpid(), "shard_sha": args.shard_sha}
    transfer(1, pack(initial))
    previous, cache, calls = None, None, 0
    expected = args.first_round
    while True:
        meta, b, _ = receive(0, timeout=120)
        common = {"owner": args.owner, "model_id": args.model_id, "session": args.session}
        if any(meta.get(k) != v for k, v in common.items()):
            transfer(1, pack({**common, "status": "rejected", "reason": "IDENTITY_MISMATCH"}))
            continue
        if meta.get("command") == "stop":
            return
        if meta.get("command") != "evaluate":
            transfer(1, pack({**common, "status": "rejected", "reason": "BAD_COMMAND"}))
            continue
        if b is None or b.shape != shape or type(meta.get("round")) is not int:
            raise ValueError("BAD_REQUEST")
        identity = (meta["round"], sha(b.tobytes()))
        if previous == identity:
            transfer(1, pack({**cache[0], "cached": True}, cache[1]))
            continue
        if meta["round"] != expected:
            reason = "ROUND_CONFLICT" if previous and meta["round"] == previous[0] else "ROUND_ORDER"
            transfer(1, pack({**common, "status": "rejected", "reason": reason}))
            continue
        wall, cpu = time.perf_counter(), time.process_time()
        loss, grad = evaluate(b, data)
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        if not np.isfinite(loss) or not np.isfinite(grad).all():
            raise ValueError("NONFINITE_RESULT")
        calls += 1
        result = {**common, "status": "ok", "round": meta["round"], "input_sha": identity[1],
                  "loss": loss, "wall": wall, "cpu": cpu, "compute_calls": calls, "cached": False}
        cache, previous, expected = (result, grad), identity, expected + 1
        transfer(1, pack(result, grad))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("shard", "shard-sha", "model-id", "session"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--owner", type=int, required=True)
    parser.add_argument("--first-round", type=int, default=0)
    worker(parser.parse_args())
