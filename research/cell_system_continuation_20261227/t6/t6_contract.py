"""Frozen-size T6 inputs and durable, canonical research records."""
import hashlib
import json
import os
from types import MappingProxyType

from observed_model import CONFIDENCE, EPISODE_BYTES, HORIZON, MAGIC

S = 1 << 32
SEEDS = list(range(276001, 276025))
BUDGETS = [256, 2048, 8192, 32768]
ARMS = ["observed_unconstrained", "observed_guarded", "oracle"]
LIMITS = {"child_wall_seconds": 240, "child_cpu_seconds": 220,
          "address_space_bytes": 1073741824, "file_bytes": 33554432}
NATIVE_IMAGE = "89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099"


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def sync(stream):
    stream.flush()
    os.fsync(stream.fileno())


def save(path, value):
    with path.open("xb") as stream:
        stream.write(encoded(value))
        sync(stream)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def append(stream, value, durable=False):
    stream.write(encoded(value))
    if durable:
        sync(stream)


def file_identity(path):
    state = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(block)
            state.update(block)
    return {"bytes": size, "sha256": state.hexdigest()}


def fixed_fields():
    return {
        "schema": "hepta.cell.PRED-T6.protocol.v1",
        "replicate_seeds": SEEDS, "observation_budgets": BUDGETS, "arms": ARMS,
        "horizon": HORIZON, "iterations": 16, "confidence": CONFIDENCE,
        "sampling_seed_offset": 17600000,
        "behavior_propensity": {"numerator": 1, "denominator": 2},
        "learning_rate_q32": S // 64, "delta_bound_q32": S // 32,
        "parameter_bound_q32": 9 * S // 10, "step_norm_tolerance_q32_units": 4,
        "gradient_absolute_limit": 12, "normalization": "aggregate_gradient_l2",
        "guard_threshold": {"numerator": 1, "denominator": 100000000, "strict": True},
        "native_image_sha256": NATIVE_IMAGE,
        "expected_fits": 288, "expected_proposals": 4608, "expected_native_calls": 9216,
        "expected_episodes": 786432, "expected_transitions": 7864320,
        "expected_trajectory_bytes": len(MAGIC) + len(SEEDS) * BUDGETS[-1] * EPISODE_BYTES,
        "limits": LIMITS, "outer_execution_timeout_seconds": 300,
        "runtime_profile_timeout_seconds": 600,
        "bootstrap": {"replicates": 10000, "seed": 776001,
                      "strata": "seed_parity_12_plus_12", "percentiles": [2.5, 97.5]},
        "diagnostic_roundoff_tolerance": 1e-12,
    }


def validate_protocol(protocol):
    for name, value in fixed_fields().items():
        # JSON equality keeps bool distinct from int and 1.0 distinct from 1.
        if name not in protocol or encoded(protocol[name]) != encoded(value):
            raise ValueError("Protocol differs from fixed T6 contract: " + name)
    if len(SEEDS) * len(BUDGETS) * len(ARMS) * protocol["iterations"] * 2 != 9216:
        raise AssertionError("Internal proposal accounting differs")
    return protocol


def native_protocol(protocol):
    validate_protocol(protocol)
    return MappingProxyType({key: protocol[key] for key in (
        "native_image_sha256", "learning_rate_q32", "delta_bound_q32", "gradient_absolute_limit")})


def guard_accepts(bound):
    numerator, denominator = bound["gain_lower_numerator"], bound["gain_lower_denominator"]
    if type(numerator) is not int or type(denominator) is not int or denominator != S * S:
        raise ValueError("Expected exact Q32 path bound")
    return numerator * 100000000 > denominator
