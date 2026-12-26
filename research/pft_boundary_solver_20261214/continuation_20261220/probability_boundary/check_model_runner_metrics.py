"""Independent array/scheduling checks; never imports torch or executes a model."""
import argparse
import ast
from contextlib import nullcontext
from decimal import Decimal, localcontext
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import resource
import sys
import time
from types import SimpleNamespace

import numpy as np


def decimal_log_probabilities(values):
    with localcontext() as context:
        context.prec = 90
        rows = []
        for row in np.asarray(values):
            x = [Decimal.from_float(float(item)) for item in row]
            maximum = max(x)
            centered = [item - maximum for item in x]
            log_partition = sum(item.exp() for item in centered).ln()
            rows.append([float(item - log_partition) for item in centered])
        return np.asarray(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).with_name("run_model_experiment.py"))
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("MODEL_RUNNER_METRICS_REVIEW.json"))
    args = parser.parse_args()
    source = args.source.resolve()
    source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    spec = importlib.util.spec_from_file_location("reviewed_probability_runner", source)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    records = []

    def check(name, assertion, **details):
        if not bool(assertion):
            raise AssertionError(name)
        records.append({"name": name, "passed": True, **details})

    check("import_has_no_torch_or_model_side_effect", "torch" not in sys.modules)
    for gauge in (0.0, 1e16, -1e16):
        actual = runner.full_log_probabilities(np.full((2, 4), gauge))
        check("centered_full_log_probabilities_" + str(gauge),
              np.max(np.abs(actual + math.log(4.0))) < 1e-15)

    old = np.log(np.asarray([[0.2, 0.3, 0.5], [0.4, 0.1, 0.5]]))
    targets, writable = np.asarray([0, 2]), np.asarray([0, 2])
    probabilities = np.asarray([0.8, 0.75])
    boundary = np.zeros((2, 2))
    boundary[0, 0] = math.log(16.0)
    boundary[1, 1] = math.log(3.0)
    ideal = old.copy()
    ideal[:, writable] += boundary
    perfect = runner.target_metrics(old, ideal, targets, probabilities, writable, boundary)
    check("exact_two_row_distribution_and_path",
          np.max(np.abs(np.asarray(perfect["teacher_target_probabilities"]) - probabilities)) < 1e-15
          and abs(perfect["teacher_path_probability"] - 0.6) < 1e-15
          and abs(perfect["max_target_to_actual_full_vocabulary_kl"]) < 1e-15,
          path_probability=perfect["teacher_path_probability"])

    error = np.asarray([[0.0, 0.4, 0.0], [0.25, -0.1, -0.4]])
    actual = ideal + error
    measured = runner.target_metrics(old, actual, targets, probabilities, writable, boundary)
    independent_lp = decimal_log_probabilities(actual)
    desired = np.asarray([[0.8, 0.075, 0.125], [0.2, 0.05, 0.75]])
    independent_kl = np.sum(desired * (np.log(desired) - independent_lp), axis=1)
    independent_logs = independent_lp[np.arange(2), targets]
    expected_bound = np.minimum(np.sum(error * error, axis=1) / 4, np.ptp(error, axis=1) ** 2 / 8)
    check("full_vocabulary_KL_and_path_decimal_oracle",
          np.max(np.abs(independent_kl - measured["target_to_actual_full_vocabulary_kl"])) < 2e-15
          and abs(float(independent_logs.sum()) - measured["teacher_path_log_probability"]) < 2e-15,
          max_kl_difference=float(np.max(np.abs(independent_kl - measured["target_to_actual_full_vocabulary_kl"]))))
    check("nonwritable_change_enters_full_error_bound",
          measured["max_abs_nonwritable_logit_change"] > 0.39
          and measured["target_to_actual_full_vocabulary_kl"][0] > 0
          and np.max(np.abs(np.asarray(measured["full_vocabulary_kl_error_upper_bound"]) - expected_bound)) < 1e-15
          and measured["max_kl_minus_bound"] <= 1e-15)

    labels = np.asarray([1, 0])
    panel = runner.panel_metrics(old, actual, labels)
    old_lp = decimal_log_probabilities(old)
    changes = -independent_lp[np.arange(2), labels] + old_lp[np.arange(2), labels]
    forward_kl = np.sum(np.exp(old_lp) * (old_lp - independent_lp), axis=1)
    check("panel_full_vocabulary_decimal_oracle",
          np.max(np.abs(changes - panel["nll_changes"])) < 2e-15
          and np.max(np.abs(forward_kl - panel["forward_kl"])) < 2e-15
          and panel["rows"] == 2)

    for length in (2, 9, 17, 33):
        probability = math.exp(math.log(0.95) / length)
        parent = np.zeros((length, 4))
        target = np.zeros(length, dtype=np.int64)
        shift = math.log(probability) - math.log1p(-probability) + math.log(3.0)
        prescribed = np.full((length, 1), shift)
        candidate = parent.copy()
        candidate[:, 0] += shift
        result = runner.target_metrics(parent, candidate, target, np.full(length, probability),
                                       np.asarray([0]), prescribed)
        check("registered_path_rho_for_length_" + str(length),
              abs(result["teacher_path_probability"] - 0.95) < 2e-14
              and abs(result["path_log_probability_error"]) < 2e-14,
              per_token_probability=probability, path_probability=result["teacher_path_probability"])

    # Replace only the observation callback with array data. No torch, weights,
    # neural network, model method, or actual forward is used by these checks.
    runtime = runner.ActualModel(None, np, None, math.inf)
    prompt, targets = np.asarray([4, 5]), np.asarray([2, 1, 0])
    observations = []

    def fake_observation(context):
        observations.append(np.asarray(context).tolist())
        return np.zeros((1, 2)), np.zeros((1, 6))

    runtime.observation = fake_observation
    hidden, logits = runtime.teacher(prompt, targets)
    check("teacher_uses_every_true_prefix_including_final_EOS",
          observations == [[4, 5], [4, 5, 2], [4, 5, 2, 1]]
          and hidden.shape == (3, 2) and logits.shape == (3, 6),
          synthetic_contexts=observations.copy())
    observations.clear()
    predictions = iter([2, 3])

    def fake_greedy(context):
        observations.append(np.asarray(context).tolist())
        row = np.zeros((1, 6))
        row[0, next(predictions)] = 1
        return np.zeros((1, 2)), row

    runtime.observation = fake_greedy
    decoded = runtime.greedy(prompt, targets, 0)
    check("greedy_appends_only_actual_argmax_and_stops_on_mismatch",
          observations == [[4, 5], [4, 5, 2]] and decoded["generated_tokens"] == [2, 3]
          and not decoded["exact_sequence_including_eos"])
    observations.clear()
    predictions = iter([2, 0])
    decoded = runtime.greedy(prompt, np.asarray([2, 0]), 0)
    check("greedy_final_EOS_is_part_of_exact_sequence",
          observations == [[4, 5], [4, 5, 2]] and decoded["exact_sequence_including_eos"])

    for invalid in (np.asarray([[math.nan]]), np.asarray([[math.inf]]),
                    np.empty((0, 4)), np.zeros(4)):
        try:
            runner.full_log_probabilities(invalid)
        except (ValueError, FloatingPointError):
            pass
        else:
            raise AssertionError("invalid full-logit input was accepted")
    check("nonfinite_and_empty_full_logit_inputs_rejected", True, cases=4)

    selection = json.loads(source.with_name("INPUT_SELECTION.json").read_text())
    protocol = json.loads(source.with_name("PROTOCOL.json").read_text())
    with np.load(source.parent / selection["archive"], allow_pickle=False) as archive:
        for name, expected in selection["arrays"].items():
            value = archive[name]
            assert list(value.shape) == expected["shape"] and str(value.dtype) == expected["dtype"]
            assert runner.array_digest(value) == expected["sha256"]
        for item in selection["cases"]:
            assert archive[item["target_key"]].tolist() == item["target_tokens"]
            assert np.unique(archive[item["target_key"]]).tolist() == item["writable_tokens"]
        check("registered_input_selection_matches_bytes_and_protocol",
              [item["id"] for item in selection["cases"]] == protocol["case_ids"]
              and archive["protection_contexts"].shape == (16, 128)
              and archive["holdout_contexts"].shape == (64, 128),
              selected_case_count=len(selection["cases"]))

    # Exercise the actual outer-finally syntax with fake failing cleanup and
    # receipt callbacks. This executes no main body, imports no torch, and
    # creates no model or model files. It covers the identified failure-record
    # bug without pretending to test a real tensor restoration.
    tree = ast.parse(source.read_text())
    main_ast = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main")
    outer_finally = [node for node in main_ast.body if isinstance(node, ast.Try) and node.finalbody]
    assert len(outer_finally) == 1
    cleanup = compile(ast.fix_missing_locations(ast.Module(body=outer_finally[0].finalbody, type_ignores=[])),
                      str(source) + "::<outer-finally-only>", "exec")

    def fail_restore(_):
        raise RuntimeError("synthetic restoration failure")

    def fail_digest(_):
        raise OSError("synthetic frozen-file read failure")

    class FakeOutput:
        def iterdir(self):
            return iter(())

        def __truediv__(self, name):
            return "not_written/" + name

    receipts = []
    original_failure = ValueError("synthetic primary failure")
    namespace = {
        "runtime": SimpleNamespace(torch=SimpleNamespace(no_grad=nullcontext),
            model=SimpleNamespace(embed_out=SimpleNamespace(weight=SimpleNamespace(copy_=fail_restore))), counter={}),
        "parent_head": object(), "parent_state": "parent", "results": {"complete": True},
        "failure": original_failure, "freeze_path": Path("unread-file"), "freeze_sha": "frozen",
        "freeze": {"files": {"example.py": "frozen"}, "model": {"model.safetensors": "frozen"}},
        "source": source.parent, "args": SimpleNamespace(output=FakeOutput(), model=Path("unread-model")),
        "digest": fail_digest, "protocol": protocol, "time": time, "resource": resource,
        "started": time.monotonic(), "cpu_started": time.process_time(), "limits": None,
        "np_errors": None, "np": np, "serializable": runner.serializable,
        "write_json": lambda path, value: receipts.append((path, value)),
    }
    exec(cleanup, namespace)
    failure_receipt = receipts[0][1]
    check("cleanup_failures_remain_explicit_in_failed_receipt",
          len(receipts) == 1 and not failure_receipt["complete"]
          and not failure_receipt["final_parent_restored"] and not failure_receipt["sources_unchanged"]
          and not failure_receipt["model_files_unchanged"]
          and set(failure_receipt["integrity_errors"]) == {
              "final_parent_state_not_restored", "sources_unchanged_failed", "model_files_unchanged_failed"}
          and namespace["failure"] is original_failure)
    restored_limits = []

    def fail_receipt(*_):
        raise OSError("synthetic receipt write failure")

    namespace["limits"] = SimpleNamespace(restore_original_limits=lambda: restored_limits.append(True))
    namespace["write_json"] = fail_receipt
    try:
        exec(cleanup, namespace)
    except OSError as error:
        check("thread_limits_restored_if_receipt_write_fails",
              "synthetic receipt write failure" in str(error) and restored_limits == [True])
    else:
        raise AssertionError("synthetic receipt write failure was swallowed")

    check("source_unchanged_during_check", hashlib.sha256(source.read_bytes()).hexdigest() == source_sha)
    check("no_torch_import_or_real_model_forward", "torch" not in sys.modules)
    result = {"schema": "pft.probability-model-runner-independent-array-review.v1", "passed": True,
              "record_count": len(records), "source_sha256": source_sha,
              "check_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "related_source_sha256": {
                  name: hashlib.sha256((source.parent / name).read_bytes()).hexdigest()
                  for name in ("PROTOCOL.json", "INPUT_SELECTION.json", "probability_boundary.py",
                               "../output_margin/run_model_experiment.py", selection["archive"])
              },
              "model_loaded": False, "actual_model_forward_calls": 0, "remote_probes": 0,
              "scope": "Array metrics, synthetic observation scheduling and injected cleanup failures. No real model or tensor restoration is executed.",
              "records": records}
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result[key] for key in ("passed", "record_count", "source_sha256", "model_loaded", "actual_model_forward_calls")}))


if __name__ == "__main__":
    main()
