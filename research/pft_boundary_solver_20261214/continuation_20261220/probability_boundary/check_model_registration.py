"""Finite array and control-flow checks; never imports torch or loads a model."""

import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time

import numpy as np


def main():
    source = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("probability_model_runner_review", source / "run_model_experiment.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    assert "torch" not in sys.modules and "transformers" not in sys.modules
    from probability_boundary import token_probability_boundary
    records = []
    z = np.array([[.2, -.8, 1.2, -.3, .9], [-.1, 1.1, .4, .6, -.5], [.8, .1, -.4, .2, -.7]])
    targets, writable = np.array([1, 2, 0]), np.array([0, 1, 2])
    probs = np.full(3, math.exp(math.log(.95) / 3))
    boundary = token_probability_boundary(z, targets, writable, probs)
    exact = z.copy()
    exact[:, writable] += boundary.logit_target
    value = runner.target_metrics(z, exact, targets, probs, writable, boundary.logit_target)
    np.testing.assert_allclose(value["teacher_path_probability"], .95, atol=2e-15)
    assert value["max_abs_token_log_probability_error"] < 1e-14
    assert abs(value["max_target_to_actual_full_vocabulary_kl"]) < 1e-14
    records.append({"case": "full_vocabulary_target_boundary", "path_probability": value["teacher_path_probability"],
                    "max_abs_token_log_error": value["max_abs_token_log_probability_error"]})
    perturbed = exact.copy()
    perturbed[:, 4] += np.array([.3, -.1, .2])
    value = runner.target_metrics(z, perturbed, targets, probs, writable, boundary.logit_target)
    assert value["max_target_to_actual_full_vocabulary_kl"] > 1e-6
    assert value["max_kl_minus_bound"] < 1e-14
    np.testing.assert_allclose(value["max_abs_nonwritable_logit_change"], .3, atol=1e-15)
    records.append({"case": "full_vocabulary_nonwritable_installation_error", "max_kl": value["max_target_to_actual_full_vocabulary_kl"],
                    "max_kl_minus_bound": value["max_kl_minus_bound"]})
    gauge = runner.target_metrics(z + 1000, exact + 1000, targets, probs, writable, boundary.logit_target)
    np.testing.assert_allclose(gauge["teacher_path_probability"], .95, atol=1e-13)
    records.append({"case": "common_gauge_probability", "path_probability": gauge["teacher_path_probability"]})
    panel = runner.panel_metrics(z, z.copy(), targets)
    assert panel["max_logit_drift"] == 0 and panel["max_abs_nll_change"] == 0 and panel["top1_changes"] == 0
    records.append({"case": "unchanged_complete_panel", "rows": panel["rows"]})

    observed = []
    runtime = runner.ActualModel(None, np, None, time.monotonic() + 60)
    def observation(context):
        observed.append(np.asarray(context, dtype=np.int64).tolist())
        row = np.zeros((1, 5))
        row[0, 4] = 1  # First greedy token is deliberately wrong.
        return np.array([[float(len(context))]]), row
    runtime.observation = observation
    prompt = np.array([3, 4])
    runtime.teacher(prompt, targets)
    assert observed == [[3, 4], [3, 4, 1], [3, 4, 1, 2]]
    observed.clear()
    greedy = runtime.greedy(prompt, targets, eos=0)
    assert observed == [[3, 4]] and greedy["generated_tokens"] == [4] and not greedy["exact_sequence_including_eos"]
    records.append({"case": "teacher_all_true_prefixes_independent_of_failed_greedy", "teacher_prefix_count": 3,
                    "greedy_prefix_count": 1})
    observed.clear()
    emitted = iter(targets.tolist())
    def exact_observation(context):
        observed.append(np.asarray(context, dtype=np.int64).tolist())
        row = np.zeros((1, 5))
        row[0, next(emitted)] = 2
        return np.zeros((1, 1)), row
    runtime.observation = exact_observation
    greedy = runtime.greedy(prompt, targets, eos=0)
    assert observed == [[3, 4], [3, 4, 1], [3, 4, 1, 2]]
    assert greedy["exact_sequence_including_eos"]
    records.append({"case": "greedy_appends_actual_tokens_and_includes_eos", "generated_tokens": greedy["generated_tokens"]})
    selection = json.loads((source / "INPUT_SELECTION.json").read_text())
    with np.load(source / selection["archive"], allow_pickle=False) as arrays:
        for name, expected in selection["arrays"].items():
            value = arrays[name]
            assert list(value.shape) == expected["shape"] and str(value.dtype) == expected["dtype"]
            assert hashlib.sha256(value.tobytes()).hexdigest() == expected["sha256"]
        assert [item["id"] for item in selection["cases"]] == ["case_00", "case_01", "case_02", "case_03"]
        for item, length in zip(selection["cases"], [2, 9, 17, 33]):
            target = arrays[item["target_key"]]
            assert len(target) == length and target[-1] == 0 and np.count_nonzero(target == 0) == 1
            assert target.tolist() == item["target_tokens"]
        assert arrays["protection_contexts"].shape == (16, 128)
        assert arrays["holdout_contexts"].shape == (64, 128)
    records.append({"case": "frozen_inherited_input_selection", "cases": 4, "protection_rows": 16, "retention_rows": 64})
    assert "torch" not in sys.modules and "transformers" not in sys.modules
    records.append({"case": "no_torch_import_or_model_loading", "torch_imported": False, "model_loaded": False})
    result = {"schema": "pft.probability-model-runner-finite-review.v1", "passed": True,
              "scope": "finite arrays, input-byte checks and injected observation control flow; no real model",
              "source_sha256": {name: hashlib.sha256((source / name).read_bytes()).hexdigest()
                                for name in ["run_model_experiment.py", "check_model_registration.py", "PROTOCOL.json", "INPUT_SELECTION.json"]},
              "records": records, "record_count": len(records), "model_runs": 0}
    (source / "MODEL_REGISTRATION_CHECK.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": True, "records": len(records), "model_runs": 0}))


if __name__ == "__main__":
    main()
