"""Array metrics and injected receipt failures; never imports torch or runs a model."""
import ast
from decimal import Decimal, localcontext
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import numpy as np
from scipy.special import logsumexp


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract_function(path, name):
    tree = ast.parse(path.read_text())
    node = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == name)
    namespace = {"np": np, "logsumexp": logsumexp}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), str(path), "exec"), namespace)
    return namespace[name]


def decimal_panel(parent, candidate, labels):
    with localcontext() as context:
        context.prec = 90
        output = []
        for old, new, label in zip(parent, candidate, labels):
            rows = []
            for values in (old, new):
                values = [Decimal.from_float(float(value)) for value in values]
                maximum = max(values)
                centered = [value - maximum for value in values]
                normalization = sum(value.exp() for value in centered).ln()
                rows.append([value - normalization for value in centered])
            old_log, new_log = rows
            output.append((float(-new_log[label] + old_log[label]),
                           float(sum(lp.exp() * (lp - lq) for lp, lq in zip(old_log, new_log)))))
        return np.asarray(output)


def main():
    source = Path(__file__).resolve().parent
    runner_path = source / "run_covariance_experiment.py"
    legacy = source.parent / "output_margin"
    initial_sha = sha(runner_path)
    spec = importlib.util.spec_from_file_location("covariance_runner_under_review", runner_path)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    records = []

    def check(name, condition, **details):
        assert bool(condition), name
        records.append({"name": name, "passed": True, **details})

    check("runner_import_does_not_import_torch", "torch" not in sys.modules)
    new_compare = extract_function(runner_path, "compare")
    old_compare = extract_function(legacy / "run_model_experiment.py", "compare")
    common = np.full((1, 4), float(2**60), dtype=np.float32)
    old_metric = old_compare(common, common, np.asarray([0]))
    new_metric = new_compare(common, common, np.asarray([0]))
    check("large_common_F32_logit_gauge_regression",
          abs(old_metric["parent_mean_nll"] - math.log(4)) > 1
          and abs(new_metric["parent_mean_nll"] - math.log(4)) < 1e-15,
          previous_nll=old_metric["parent_mean_nll"], corrected_nll=new_metric["parent_mean_nll"])
    rng = np.random.default_rng(48201)
    parent = rng.normal(size=(3, 5)).astype(np.float32)
    candidate = (parent + rng.normal(size=(3, 5)) / 3).astype(np.float32)
    labels = np.asarray([0, 2, 4])
    oracle = decimal_panel(parent, candidate, labels)
    measured = new_compare(parent, candidate, labels)
    check("panel_full_KL_and_NLL_Decimal_oracle",
          np.max(np.abs(oracle[:, 0] - measured["nll_changes"])) < 3e-15
          and np.max(np.abs(oracle[:, 1] - measured["forward_kl"])) < 3e-15)
    for bad in (math.nan, math.inf):
        invalid = candidate.copy()
        invalid[0, 0] = bad
        try:
            new_compare(parent, invalid, labels)
        except (ValueError, FloatingPointError):
            pass
        else:
            raise AssertionError("nonfinite panel was accepted")
    check("nonfinite_actual_panel_metrics_rejected", True, invalid_cases=2)

    class FakeOutput:
        def iterdir(self):
            return iter(())

        def __truediv__(self, name):
            return "not_written/" + name

    synthetic_source = Path("synthetic_source")
    synthetic_model = Path("synthetic_model")
    frozen = {"files": {"source.py": "source"}, "model": {"weights": "weights"}}
    hash_values = {str(synthetic_source / "SOURCE_FREEZE.json"): "freeze",
                   str(synthetic_source / "source.py"): "source", str(synthetic_model / "weights"): "weights"}
    real_digest, real_writer = runner.digest, runner.write_json
    receipts = []
    restored = []
    runner.write_json = lambda path, value: receipts.append((path, json.loads(json.dumps(value))))

    def finish(*, restoration=None, state="parent", broken=None, failure=None, elapsed=0):
        results = {"complete": True}
        if failure is not None:
            results["error"] = repr(failure)
        def digest(path):
            key = str(path)
            if broken == key:
                raise OSError("synthetic frozen-file read failure")
            return hash_values[key]
        runner.digest = digest
        errors = runner.finalize_results(
            results, output=FakeOutput(), source=synthetic_source,
            freeze_path=synthetic_source / "SOURCE_FREEZE.json", freeze_sha="freeze", freeze=frozen,
            model_path=synthetic_model, restore_parent=restoration, state_digest=lambda: state,
            parent_state="parent", counter={}, started=time.monotonic() - elapsed,
            cpu_started=time.process_time(), protocol=protocol, failure=failure)
        return results, errors

    try:
        result, errors = finish(restoration=lambda: restored.append(True))
        check("successful_cleanup_keeps_complete_and_verifies_restoration",
              result["complete"] and result["final_parent_restored"] and not errors and restored == [True])
        result, errors = finish(restoration=lambda: None, state="changed")
        check("state_mismatch_cannot_remain_complete",
              not result["complete"] and "final_parent_state_not_restored" in errors)
        def fail_restore():
            raise RuntimeError("synthetic restoration failure")
        result, errors = finish(restoration=fail_restore)
        check("restoration_exception_gets_failed_receipt",
              not result["complete"] and "final_restoration_error" in result
              and "final_parent_state_not_restored" in errors)
        for broken, field in ((str(synthetic_source / "source.py"), "sources_unchanged"),
                              (str(synthetic_model / "weights"), "model_files_unchanged")):
            result, errors = finish(restoration=lambda: None, broken=broken)
            check("frozen_read_failure_" + field,
                  not result["complete"] and not result[field]
                  and field + "_verification_error" in result and field + "_failed" in errors)
        result, errors = finish(failure=ValueError("synthetic setup failure"))
        check("setup_failure_without_loaded_parent_is_recorded",
              not result["complete"] and result["final_parent_restored"] is None
              and not result["restoration_required"] and "setup failure" in result["error"])
        result, errors = finish(restoration=lambda: None, elapsed=protocol["whole_process_timeout_seconds"] + 1)
        check("expired_process_budget_cannot_remain_complete",
              not result["complete"] and "registered_process_budget_exceeded" in errors)
        check("every_synthetic_cleanup_emitted_a_receipt", len(receipts) == 7, receipt_count=len(receipts))
    finally:
        runner.digest, runner.write_json = real_digest, real_writer

    # Run only the wrapper's postprocess freeze-check AST, with fake child data.
    # This does not import or invoke subprocess/Popen.
    wrapper = ast.parse((source / "execute_registered.py").read_text())
    wrapper_main = next(node for node in wrapper.body if isinstance(node, ast.FunctionDef) and node.name == "main")
    def assignment_to(node, name):
        return isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets)
    start = next(i for i, node in enumerate(wrapper_main.body) if assignment_to(node, "freeze_read_error"))
    end = next(i for i, node in enumerate(wrapper_main.body) if assignment_to(node, "receipt"))
    frozen_bytes = b"synthetic freeze"
    for missing in (False, True):
        def read_bytes():
            if missing:
                raise OSError("synthetic missing final freeze")
            return frozen_bytes
        scope = {"freeze_path": SimpleNamespace(read_bytes=read_bytes), "hashlib": hashlib,
                 "freeze_sha_before": hashlib.sha256(frozen_bytes).hexdigest(),
                 "process": SimpleNamespace(returncode=0), "timed_out": False}
        exec(compile(ast.fix_missing_locations(ast.Module(body=wrapper_main.body[start:end], type_ignores=[])),
                     "wrapper-postprocess-only", "exec"), scope)
        check("wrapper_missing_freeze_" + str(missing),
              scope["wrapper_exit_code"] == (1 if missing else 0)
              and scope["freeze_unchanged"] is not missing)

    # Conditional eta bound on a known finite population; no i.i.d. claim needed.
    population = rng.normal(size=(7, 3))
    population /= np.maximum(1, np.linalg.norm(population, axis=1))[:, None]
    reference = population[[0, 3]]
    sigma = population.T @ population / len(population)
    empirical = reference.T @ reference / len(reference)
    eta = float(np.max(np.abs(np.linalg.eigvalsh(sigma - empirical))))
    update = np.linalg.eigh(sigma - empirical)[1][:, -2:]
    logits = rng.normal(size=(len(population), 5))
    new_logits = logits.copy()
    new_logits[:, [0, 2]] += population @ update
    old_lp = logits - logsumexp(logits, axis=1, keepdims=True)
    new_lp = new_logits - logsumexp(new_logits, axis=1, keepdims=True)
    full_kl = float(np.mean(np.sum(np.exp(old_lp) * (old_lp - new_lp), axis=1)))
    conditional_bound = float(np.sum((reference @ update) ** 2) / (4 * len(reference))
                              + eta * np.sum(update * update) / 4)
    check("conditional_eta_full_vocabulary_bound",
          -1e-14 <= full_kl <= conditional_bound + 1e-14,
          eta=eta, mean_full_kl=full_kl, bound=conditional_bound)
    d, m, delta = 3, 10000, 0.05
    eta_over_b2 = math.sqrt(2 * (d * math.log(9) + math.log(2 / delta)) / m)
    union_bound = 2 * 9**d * math.exp(-m * eta_over_b2**2 / 2)
    check("one_quarter_net_Hoeffding_tail_constant",
          abs(union_bound - delta) < 1e-15, union_bound=union_bound)

    lengths = protocol["target_lengths"]
    panel_rows = protocol["protection_rows"] + protocol["reference_rows"] + protocol["new_observation_rows"]
    panel_calls = sum(math.ceil(protocol[key] / 16) for key in ("protection_rows", "reference_rows", "new_observation_rows"))
    arms = len(protocol["penalties"]) * len(lengths)
    greedy_calls = len(protocol["penalties"]) * sum(lengths)
    full_counts = {"backbone_calls": (arms + 1) * panel_calls + len(lengths) + greedy_calls,
                   "head_calls": (arms + 1) * panel_calls + greedy_calls,
                   "design_f64_full_head_products": len(lengths),
                   "prompts": (arms + 1) * panel_rows + len(lengths) + greedy_calls,
                   "input_tokens": (arms + 1) * panel_rows * 128 + sum(128 + length - 1 for length in lengths)
                       + len(protocol["penalties"]) * sum(length * 128 + length * (length - 1) // 2 for length in lengths)}
    check("complete_nine_arm_call_budget",
          full_counts == {"backbone_calls": 310, "head_calls": 307, "design_f64_full_head_products": 3,
                          "prompts": 2260, "input_tokens": 291436}, maximum_counts=full_counts)
    prior = json.loads((legacy / "SOURCE_FREEZE.json").read_text())
    check("original_margin_frozen_sources_unchanged",
          all(sha(legacy / name) == prior["files"][name] for name in ("margin_qp.py", "run_model_experiment.py")))
    numerical = json.loads((source / "CHECK_RESULTS.json").read_text())
    analytic = json.loads((source / "INDEPENDENT_REVIEW_CHECKS.json").read_text())
    check("numerical_and_analytic_reviews_bound_to_current_sources",
          numerical["passed"] == 12 and numerical["source_sha256"] == sha(source / "covariance_margin.py")
          and analytic["passed"] and all(sha(source / name) == expected for name, expected in analytic["source_hashes"].items()))
    check("runner_unchanged_during_review_and_no_torch_import",
          sha(runner_path) == initial_sha and "torch" not in sys.modules)
    paths = ["covariance_margin.py", "run_covariance_experiment.py", "execute_registered.py", "PROTOCOL.json",
             "THEORY_ZH.md", "INPUTS.npz", "INPUTS.json", "check_runtime_integrity.py", "independent_review_checks.py",
             "CHECK_RESULTS.json", "INDEPENDENT_REVIEW_CHECKS.json", "../output_margin/margin_qp.py",
             "../output_margin/run_model_experiment.py"]
    result = {"schema": "pft.covariance-independent-runtime-review.v1", "passed": True,
              "record_count": len(records), "model_imports": 0, "real_model_forwards": 0, "remote_probes": 0,
              "records": records, "source_sha256": {name: sha(source / name) for name in paths},
              "scope": "Numerical arrays, synthetic cleanup/receipt callbacks and static execution review. No actual model success or tensor restoration claimed."}
    (source / "COVARIANCE_INDEPENDENT_REVIEW.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result[key] for key in ("passed", "record_count", "model_imports", "real_model_forwards")}))


if __name__ == "__main__":
    main()
