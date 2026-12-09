"""Bounded raw records and measured hashing; no learner or Model import."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

COST = {"canonical_calls": 0, "canonical_bytes": 0, "sha_calls": 0, "sha_bytes": 0,
        "state_records": 0, "state_array_bytes": 0, "state_clones": 0}


def canonical(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    COST["canonical_calls"] += 1
    COST["canonical_bytes"] += len(raw)
    return raw


def sha(raw):
    COST["sha_calls"] += 1
    COST["sha_bytes"] += len(raw)
    return hashlib.sha256(raw).hexdigest()


def packed(value):
    value = np.ascontiguousarray(value)
    return {"shape": list(value.shape), "dtype": value.dtype.str, "hex": value.tobytes().hex()}


def full_state(model, source_sha):
    groups = {name: {key: packed(value) for key, value in getattr(model, name).items()}
              for name in ("params", "m", "v")}
    COST["state_records"] += 1
    COST["state_array_bytes"] += sum(value.nbytes for name in ("params", "m", "v") for value in getattr(model, name).values())
    return {"source_sha256": source_sha, "config": model.config,
            "parameter_order": list(model.params), "steps": model.steps, "groups": groups}


def write_bytes(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def write_json(path, value):
    write_bytes(path, canonical(value))


def dump_state(path, model):
    values = {prefix + key: value.copy() for name, prefix in (("params", "p_"), ("m", "m_"), ("v", "v_"))
              for key, value in getattr(model, name).items()}
    values["steps"] = np.array(model.steps)
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **values)


def same_state(left, right, atol, rtol):
    assert left.steps == right.steps and left.config == right.config
    maximum = 0.0
    for group in ("params", "m", "v"):
        assert list(getattr(left, group)) == list(getattr(right, group))
        for name, value in getattr(left, group).items():
            other = getattr(right, group)[name]
            np.testing.assert_allclose(value, other, atol=atol, rtol=rtol)
            maximum = max(maximum, float(np.max(np.abs(value-other))))
    return maximum
