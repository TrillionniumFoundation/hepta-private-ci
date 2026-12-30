#!/usr/bin/env python3
"""Synthetic controls for the scope of the retained first-exit mass kernel."""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import struct


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    expected = "8a6f315075b784e787f3ca29a474bcf9e1078b50668ef3c55f116082470c24c9"
    assert hashlib.sha256(args.library.read_bytes()).hexdigest() == expected
    library = ctypes.CDLL(str(args.library.resolve()))
    check = library.first_passage_mass
    check.argtypes = [ctypes.c_uint64] * 4
    check.restype = ctypes.c_uint64

    def status(row):
        words = (struct.unpack("<Q", struct.pack("<d", v))[0] for v in (*row, 0.0))
        return int(check(*words))

    rows = {
        "earlier": [0.5, 0.25, 0.25],
        "later_invalid_cdf": [0.25, 0.125, 0.625],
        "semantic_channel_swap": [0.25, 0.5, 0.25],
        "protected_point": [0.25, 0.25, 0.5],
        "unprotected_point": [1.25, -0.75, 0.5],
        "same_marginals_different_reset_time": [0.5, 0.0, 0.5],
    }
    observed = {name: {"probabilities": row, "native_mass_status": status(row)}
                for name, row in rows.items()}
    assert all(observed[name]["native_mass_status"] == 1 for name in rows
               if name != "unprotected_point")
    assert observed["unprotected_point"]["native_mass_status"] == 0
    rewards = [1.0, -1.0, 0.0]
    value = lambda row: sum(p * r for p, r in zip(row, rewards))
    reset_value = lambda hit_time: 0.5 * (1.0 - hit_time)
    result = {
        "schema": "hepta.first-passage-semantic-scope-controls.v1",
        "synthetic": True,
        "checkpoint_quality_claimed": False,
        "weight_artifact_edit_executed": False,
        "native_artifact_sha256": expected,
        "rows": observed,
        "temporal_control": {
            "same_initial_state_required": True,
            "both_mass_checks_pass": True,
            "first_hit_cdf_monotonicity_violated": True,
        },
        "value_control": {
            "rewards": rewards,
            "before_value": value(rows["earlier"]),
            "after_channel_swap_value": value(rows["semantic_channel_swap"]),
            "both_mass_checks_pass": True,
        },
        "off_span_control": {
            "parent_bias": [0.25, 0.25, 0.5],
            "parent_weight": [[0, 0], [0, 0], [0, 0]],
            "delta_weight": [[1, 0], [-1, 0], [0, 0]],
            "protected_inputs": [[0, 0], [0, 1]],
            "unprotected_input": [1, 0],
            "all_delta_column_sums_zero": True,
            "protected_predictions_unchanged": True,
            "unprotected_probability_bounds_violated": True,
        },
        "reset_time_control": {
            "horizon": 1.0,
            "hit_probability": 0.5,
            "conditional_hit_time_a": 0.25,
            "conditional_hit_time_b": 0.75,
            "value_after_reset": "remaining horizon; survivor payoff zero",
            "expected_value_a": reset_value(0.25),
            "expected_value_b": reset_value(0.75),
            "identical_three_event_marginals": True,
            "downstream_observes_only_marginals": True,
        },
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
