"""Fixed finite MEMORY experiment; research records grant no runtime authority."""
import hashlib
import json
import os
from types import MappingProxyType

S = 1 << 32
MIN_I64, MAX_I64 = -(1 << 63), (1 << 63) - 1
SEEDS = list(range(277001, 277025))
TASKS = ["A", "B", "C", "D"]
CONTEXT_QUARTERS = [-3, -1, 1, 3]
ORDER = ["A", "B", "C", "D", "A", "C", "B", "D"]
ARMS = ["fixed_replay", "reset_retrain", "fast_only", "fast_slow_always", "fast_slow_guarded"]
NATIVE_IMAGE = "89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099"
LIMITS = {"child_wall_seconds": 480, "child_cpu_seconds": 240,
          "address_space_bytes": 1073741824, "file_bytes": 33554432}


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
        for block in iter(lambda: stream.read(1048576), b""):
            state.update(block)
            size += len(block)
    return {"bytes": size, "sha256": state.hexdigest()}


def fixed_fields():
    return {
        "schema": "hepta.cell.MEM-T7.protocol.v1", "replicate_seeds": SEEDS,
        "tasks": TASKS, "context_quarters": CONTEXT_QUARTERS, "task_order": ORDER,
        "arms": ARMS, "parameter_dimensions": 4, "stored_banks_per_arm": 2,
        "feature_denominator": 32, "label_denominator": 512,
        "train_per_task": 32, "select_per_task": 8, "evaluation_per_task": 32,
        "new_train_per_block": 16, "fast_updates_per_block": 4,
        "consolidation_updates_per_block": 2, "fast_batch_size": 4,
        "consolidation_batch_size": 8, "replay_per_prior_other_task": 4,
        "fast_gradient_divisor": 1, "consolidation_gradient_divisor": 2,
        "learning_rate_q32": S // 4, "delta_bound_q32": 4 * S,
        "parameter_bound_q32": 4 * S, "gradient_absolute_limit": 12,
        "guard": {"pooled_improvement_numerator": 1, "pooled_improvement_denominator": 4096,
                  "strict_improvement": True, "old_task_tolerance_numerator": 1,
                  "old_task_tolerance_denominator": 512},
        "native_image_sha256": NATIVE_IMAGE,
        "expected_streams": 120, "expected_blocks": 960,
        "expected_gradient_updates": 5760, "expected_native_calls": 23040,
        "expected_raw_examples": 6912, "expected_train_example_presentations": 15360,
        "expected_gradient_example_visits": 30720,
        "expected_selector_example_predictions": 49920,
        "rng": {"feature_seed_offset": 17700000, "train_noise_seed_offset": 18700000,
                "select_noise_seed_offset": 19700000, "evaluation_noise_seed_offset": 20700000,
                "task_seed_stride": 8},
        "bootstrap": {"replicates": 10000, "seed": 777001,
                      "resampling_unit": "entire_family_all_arms_blocks_tasks", "percentiles": [2.5, 97.5]},
        "limits": LIMITS, "outer_execution_timeout_seconds": 540,
        "runtime_profile_timeout_seconds": 600,
    }


def validate_protocol(protocol):
    for name, expected in fixed_fields().items():
        if name not in protocol or encoded(protocol[name]) != encoded(expected):
            raise ValueError("Protocol differs from fixed T7 contract: " + name)
    if len(SEEDS) * len(ARMS) * len(ORDER) * 6 * 4 != 23040:
        raise AssertionError("Fixed native budget differs")
    return protocol


def native_protocol(protocol):
    validate_protocol(protocol)
    return MappingProxyType({key: protocol[key] for key in (
        "native_image_sha256", "learning_rate_q32", "delta_bound_q32", "gradient_absolute_limit")})
