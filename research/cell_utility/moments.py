"""Local numerical replay. Each worker returns moments, never its raw rows."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from prefix import ACTIONS, Q, encoded, root


def contract(domain):
    source = hashlib.sha256(Path(__file__).with_name("prefix.py").read_bytes()).hexdigest()
    return dict(encoder_digest=root(["identity-binary-v1", domain, source]),
                feature_schema_digest=root(["prefix-v1", source, domain]),
                normalization_digest=root("binary-q24"), target_units_digest=root("onehot-q24"),
                objective_digest=root("unit-sse"), prior_digest=root("zero-ridge-four-including-bias"),
                generation=1, feature_width=64, action_ids=ACTIONS[domain])


def native(binary, data):
    result = subprocess.run([str(binary)], input=encoded(data), capture_output=True,
                            check=True, timeout=120)
    return json.loads(result.stdout)


def shard(domain, steps):
    actions = len(ACTIONS[domain])
    return dict(contract=contract(domain), rows=[
        dict(sample_id=s.sample, features_q24=[x * Q for x in s.x],
             targets_q24=[Q * (s.y == i) for i in range(actions)]) for s in steps])


def matrix(steps, actions):
    x = np.array([(*s.x, 1) for s in steps], dtype=np.int64)
    y = np.eye(actions, dtype=np.int64)[[s.y for s in steps]]
    return x, y


def solve(gram, rhs):
    return np.linalg.solve(gram + 4 * np.eye(len(gram)), rhs)


def quantize(w):
    if not np.isfinite(w).all() or np.abs(w).max() > 8:
        raise ValueError("coefficient bound")
    return np.rint(w.T * Q).astype(np.int64).tolist()


def contract_id(c):
    """Independently mirror HeadLearningContractV1's byte order for this profile."""
    data = bytearray(b"hepta.head-learning.q24.unit-weight.bias-one.v1\0")
    for k in ("encoder", "feature_schema", "normalization", "target_units", "objective", "prior"):
        data.extend(bytes.fromhex(c[k + "_digest"]))
    for v in (c["generation"], c["feature_width"], len(c["action_ids"])):
        data.extend(v.to_bytes(8, "big"))
    for name in c["action_ids"]:
        action = name.encode()
        data.extend(len(action).to_bytes(8, "big"))
        data.extend(action)
    return hashlib.sha256(data).hexdigest()


def verify_local(reply, domain, steps):
    """Check every shard before adding it. Only a local audit can see these rows."""
    if (reply["profile"] != "hepta.head-learning.moments.q48.v1" or
            reply["contract_digest"] != contract_id(contract(domain)) or
            reply["sample_count"] != len(steps)):
        raise ValueError("worker binding")
    x, y = matrix(steps, len(ACTIONS[domain]))
    for key, expected in (("gram_q48_decimal", x.T @ x), ("rhs_q48_decimal", y.T @ x)):
        if reply[key] != [str(int(v) * Q**2) for v in expected.ravel()]:
            raise ValueError("worker statistics mismatch")


def fit(binary, domain, steps):
    # Partition by teacher and task. Threads supervise separate local Rust processes.
    # The simulator has a trusted local row inventory. There is no secure transport.
    if not 0 < len(steps) <= 32767 or len({s.sample for s in steps}) != len(steps):
        raise ValueError("empty, duplicate or oversized stream")
    buckets = {}
    for s in steps:
        buckets.setdefault((s.teacher, int(s.source[:8], 16) % 4), []).append(s)
    ordered = [b for _, b in sorted(buckets.items())]
    parts = [shard(domain, b) for b in ordered]
    with ThreadPoolExecutor(max_workers=4) as pool:
        replies = list(pool.map(lambda p: native(binary, [p]), parts))
    central = native(binary, parts)
    if not all(r["contract_digest"] == central["contract_digest"] for r in replies):
        raise ValueError("local contract mismatch")
    a = len(ACTIONS[domain])
    gram = np.zeros((65, 65), dtype=np.int64)
    rhs = np.zeros((65, a), dtype=np.int64)
    online = []
    # Up to 32767 binary rows, so Q48 sums fit signed i64. Never assume
    # that bound for arbitrary Hepta feature vectors or unrestricted inputs.
    for reply, p, batch in zip(replies, parts, ordered, strict=True):
        verify_local(reply, domain, batch)
        if reply["sample_count"] != len(p["rows"]):
            raise ValueError("missing observations")
        for key, dest in (("gram_q48_decimal", gram), ("rhs_q48_decimal", rhs.T)):
            values = np.asarray(reply[key], dtype=np.int64).reshape(dest.shape)
            if values.min() < 0 or values.max() > len(p["rows"]) * Q**2 or (values % Q**2).any():
                raise ValueError("not binary unit-weight moments")
            dest += values // Q**2
        online.append(root(quantize(solve(gram, rhs))))
    x, y = matrix(steps, a)
    if central["sample_count"] != len(steps):
        raise ValueError("central count")
    for key, actual, independent in (("gram_q48_decimal", gram, x.T @ x),
                                     ("rhs_q48_decimal", rhs.T, y.T @ x)):
        if not (np.array_equal(actual, independent) and
                np.array_equal((actual * Q**2).ravel(), np.array(central[key], dtype=np.int64))):
            raise ValueError("partition or native mismatch")
    w = solve(gram, rhs)
    result = quantize(w)
    residual = (gram + 4 * np.eye(65)) @ (np.array(result).T / Q) - rhs
    return result, dict(n=len(steps), workers=len(parts), native_contract=central["contract_digest"],
                        online_prefix_roots=online, moments_root=root(central),
                        response_bytes=sum(len(encoded(v)) for v in replies),
                        max_residual=float(np.max(np.abs(residual))))


def score(binary, domain, w, steps):
    packet = dict(encoder=contract(domain)["encoder_digest"], rows=w,
                  features=[[x * Q for x in s.x] for s in steps])
    out = native(binary, packet)
    logits = np.asarray(out["logits"], dtype=np.int64)
    x, _ = matrix(steps, len(ACTIONS[domain]))
    if not np.array_equal(x @ np.array(w).T, logits):
        raise ValueError("native logits mismatch")
    ties = int(((logits == logits.max(1, keepdims=True)).sum(1) > 1).sum())
    if ties:
        raise ValueError("non-unique action, abstain")
    return np.argmax(logits, axis=1), out["head"]
