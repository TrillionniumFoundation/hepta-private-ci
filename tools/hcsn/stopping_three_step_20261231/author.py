"""Directly authored finite policy; no fitted weights, data, gradients or optimizer."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

def build_head() -> dict:
    return {
        "schema": "hepta.hcsn-three-step-stopping-head.v1",
        "scope": "directly authored three-observation baseline for the same unbounded objective",
        "action_labels": ["predict_state_0", "predict_state_1", "observe"],
        "actions": [2, 2, 2, 1, 2, 0, 1, 0],
        "children": [[1, 2], [3, 4], [4, 5], None, [6, 7], None, None, None],
        "dynamics": {
            "conditional_observation_law": "iid given fixed hidden binary state",
            "emission_correct": [3, 4], "transition_hazard": [0, 1],
        },
        "initial_domain": {
            "arbitrary_other_state": "reject",
            "beliefs": [[1, 2], [1, 4], [3, 4], [1, 10], [1, 2], [9, 10], [1, 4], [3, 4]],
            "initial_state": 0, "zero_total": "reject",
        },
        "objective": {
            "action_cost": [0, 0], "discount": [1, 1],
            "horizon": "unbounded with finite expected stopping",
            "observation_cost": [1, 64], "terminal_required": True,
            "utility": [[1, 0], [0, 1]],
        },
        "observation_count": [0, 1, 1, 2, 2, 2, 3, 3],
        "policy": {"family": "optimal-at-most-three-observations", "maximum_observations": 3},
        "positive_observation": [[1, 2], [3, 8], [5, 8], [3, 10], [1, 2], [7, 10], [3, 8], [5, 8]],
        "success_probability": {"denominator": 160, "numerators": [135, 135, 135, 144, 120, 144, 120, 120]},
        "expected_steps": {"denominator": 8, "numerators": [19, 11, 11, 0, 8, 0, 0, 0]},
        "value": {"denominator": 2560, "numerators": [2065, 2105, 2105, 2304, 1880, 2304, 1920, 1920]},
        "tie_rule": "terminal before observation",
    }

def canonical_bytes() -> bytes:
    return json.dumps(build_head(), sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("xb") as handle:
        handle.write(canonical_bytes())
