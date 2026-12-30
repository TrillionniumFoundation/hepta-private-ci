"""One fixed counterexample to the upstream positive dead-neuron threshold.

Loads the unchanged, blob-pinned official module and calls its NumPy-dictionary
prune path. No package examples, pretrained models, training, or network access.
"""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import sys

import numpy as np
import torch


EXPECTED_BLOB = "b884384e44f243822d47fbca6fea0d9701bc1754"


def git_blob_id(data: bytes) -> str:
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    return hashlib.sha1(header + data).hexdigest()


def forward(weights, inputs):
    hidden = np.maximum(0, inputs @ weights["W1"].T + weights["b1"])
    return hidden @ weights["W2"].T + weights["b2"]


def serialize_weights(weights):
    return {key: {"dtype": str(value.dtype), "shape": list(value.shape),
                  "values": value.tolist()} for key, value in weights.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream-source", type=Path, required=True,
                        help="Unmodified official static_analysis.py with the pinned blob identity")
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent
    source = args.upstream_source
    original_source = source.read_bytes()
    actual_blob = git_blob_id(original_source)
    if actual_blob != EXPECTED_BLOB:
        raise RuntimeError(f"Official source identity mismatch: {actual_blob}")

    spec = importlib.util.spec_from_file_location("wsp_upstream_static_analysis_fixed", source)
    upstream = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(upstream)

    # All nonzero constants are powers of two, exactly representable in F32/F64.
    # For every x in [0,1], f(x)=2**31 * ReLU(2**-31)=1.
    bias = math.ldexp(1.0, -31)
    gain = math.ldexp(1.0, 31)
    weights = {
        "W1": np.array([[0.0]], dtype=np.float64),
        "b1": np.array([bias], dtype=np.float64),
        "W2": np.array([[gain]], dtype=np.float64),
        "b2": np.array([0.0], dtype=np.float64),
    }
    original_weights = {key: value.copy() for key, value in weights.items()}
    domain = (0.0, 1.0)
    inputs = np.array([[0.0], [0.5], [1.0]], dtype=np.float64)
    assert 0.0 < bias <= 1e-9
    assert float(np.float32(bias)) == bias and float(np.float32(gain)) == gain
    before = forward(weights, inputs)

    # This is the original official function, without extraction, mocks or edits.
    pruned, report = upstream.prune(weights, domain=domain, return_delta=False)
    after = forward(pruned, inputs)
    for key in weights:
        np.testing.assert_array_equal(weights[key], original_weights[key])
    np.testing.assert_array_equal(before, np.ones((3, 1)))
    np.testing.assert_array_equal(after, np.zeros((3, 1)))
    assert report["dead_per_layer"] == [1]
    assert source.read_bytes() == original_source

    result = {
        "case": "positive_pre_hi_at_most_1e-9_with_exact_power_of_two_gain",
        "source": {
            "repository": "https://github.com/ahmedehabb/wsp-compiler",
            "path": "wsp_compiler/static_analysis.py",
            "git_blob": actual_blob,
            "sha256": hashlib.sha256(original_source).hexdigest(),
            "module_loaded_unchanged": True,
            "source_unchanged_after_call": True,
        },
        "execution": {
            "python": platform.python_version(), "executable_name": Path(sys.executable).name,
            "numpy": np.__version__, "torch": torch.__version__,
            "function": "prune", "branch": "NumPy dictionary",
            "torch_model_created": False, "models_downloaded": False,
            "third_party_examples_or_tests_run": False,
        },
        "inputs": {"domain": list(domain), "sample_inputs": inputs.tolist(),
                   "weights": serialize_weights(original_weights)},
        "preactivation_upper_bound": bias,
        "upstream_dead_threshold": 1e-9,
        "original_hidden_activation": bias,
        "downstream_gain": gain,
        "returned": {"weights": serialize_weights(pruned), "report": report},
        "outputs_before": before.tolist(), "outputs_after": after.tolist(),
        "max_absolute_output_difference": float(np.max(np.abs(before-after))),
        "interpretation": {
            "counterexample_to_unconditional_exact_zero_interference": True,
            "valid_for_all_inputs_in_domain": "The first-layer weight is zero, so both outputs are constant on the entire declared domain.",
            "dtype_rounding_is_not_the_cause": "The nonzero constants 2**-31 and 2**31 are exact in both F32 and F64.",
            "report_scope": "The actual report contains pruning counts only; it neither discloses a nonzero error budget nor returns a numeric zero-error measurement.",
            "limitation": "This establishes a specific threshold/contract mismatch in the pinned dictionary path, not a general failure of interval propagation or weight-space compilation.",
        },
    }
    out = folder / "results.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"source_blob": actual_blob, "returned_report": report,
                      "before": before.ravel().tolist(), "after": after.ravel().tolist(),
                      "max_absolute_output_difference": result["max_absolute_output_difference"],
                      "results": str(out)}))


if __name__ == "__main__":
    main()
