"""Bounded structure/control checks only: no environments, fits or native execution."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import traceback

from build_bundle import INPUTS
from optimizer_control import require_equal_step
from t6_contract import S, fixed_fields, guard_accepts, native_protocol, save, validate_protocol

ROOT = Path(__file__).resolve().parent


def reject(call, error):
    try:
        call()
    except error:
        return 1
    raise AssertionError("Invalid structural control accepted")


def checks():
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    validate_protocol(protocol)
    rejected = 0
    mutations = [
        ("confidence", "log_upper", 1), ("confidence", "worlds", 23),
        ("confidence", "maximum_visits_per_sequence", 327679),
        ("confidence", "delta_numerator", True), ("confidence", "delta_numerator", 1.0),
        ("guard_threshold", "strict", False), ("guard_threshold", "numerator", 2),
        ("behavior_propensity", "denominator", 3),
        (None, "iterations", 17), (None, "learning_rate_q32", S // 16),
        (None, "expected_native_calls", 9214), (None, "gradient_absolute_limit", 13)]
    for parent, key, value in mutations:
        changed = copy.deepcopy(protocol)
        (changed[parent] if parent else changed)[key] = value
        rejected += reject(lambda: validate_protocol(changed), ValueError)
    selected = native_protocol(protocol)
    try:
        selected["learning_rate_q32"] = 1
    except TypeError:
        pass
    else:
        raise AssertionError("Native rate selection is mutable")
    rate = selected["learning_rate_q32"]
    require_equal_step([rate, 0], rate, 4, False)
    require_equal_step([-rate, 0], rate, 4, False)
    require_equal_step([0, 0], rate, 4, True)
    norm_rejected = sum(reject(lambda d=delta, z=zero: require_equal_step(d, rate, 4, z), AssertionError)
                        for delta, zero in (([2 * rate, 0], False), ([rate + 5, 0], False), ([1, 0], True)))
    threshold = S * S // 100000000
    for n, expected in ((-1, False), (0, False), (threshold, False), (threshold + 1, True)):
        assert guard_accepts({"gain_lower_numerator": n, "gain_lower_denominator": S * S}) is expected
    reject(lambda: guard_accepts({"gain_lower_numerator": True, "gain_lower_denominator": S * S}), ValueError)
    reject(lambda: guard_accepts({"gain_lower_numerator": 1, "gain_lower_denominator": 1}), ValueError)
    trees = {}
    for path in sorted(ROOT.rglob("*.py")) + [ROOT / "cloud_template.py.in"]:
        tree = ast.parse(path.read_text(), filename=str(path))
        if any(isinstance(n, ast.ImportFrom) and n.module == "__future__" for n in ast.walk(tree)):
            raise AssertionError("Future imports are outside this source contract")
        trees[str(path.relative_to(ROOT))] = tree
    observed = next(n for n in trees["pred_fit.py"].body if isinstance(n, ast.FunctionDef) and n.name == "fit_observed")
    assert [n.arg for n in observed.args.args] == ["seed", "budget", "arm", "point", "box", "gamma", "protocol", "native", "proposals"]
    assert not any(isinstance(n, ast.Name) and n.id in {"spec", "environment", "true_point_model", "spec_index"} for n in ast.walk(observed))
    execute = next(n for n in trees["run_pred_t6.py"].body if isinstance(n, ast.FunctionDef) and n.name == "execute")
    calls = [n for n in ast.walk(execute) if isinstance(n, ast.Call)]
    assert sum(isinstance(n.func, ast.Name) and n.func.id == "JournaledNativeUpdates" for n in calls) == 1
    assess_line = next(n.lineno for n in calls if isinstance(n.func, ast.Name) and n.func.id == "assess")
    commit_line = next(n.lineno for n in calls if isinstance(n.func, ast.Name) and n.func.id == "save"
                       and any(isinstance(v, ast.Constant) and v.value == "FIT_COMMIT.json" for v in ast.walk(n)))
    assert commit_line < assess_line
    reused = json.loads((ROOT / "REUSED_SOURCE_IDENTITIES.json").read_text())
    for name, identity in reused.items():
        data = (ROOT / name).read_bytes()
        assert len(data) == identity["bytes"] and hashlib.sha256(data).hexdigest() == identity["sha256"]
    prior = json.loads((ROOT / "TRAJECTORY_CONTRACT_CHECKS.json").read_text())
    for name, expected in prior["source_identities"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected
    limits = next(n.value for n in trees["cloud_template.py.in"].body
                  if isinstance(n, ast.Assign) and any(isinstance(x, ast.Name) and x.id == "LIMITS" for x in n.targets))
    assert ast.literal_eval(limits) == protocol["limits"]
    assert not (ROOT / "SOURCE_LOCK.json").exists()
    assert all((ROOT / name).is_file() for name in INPUTS if name != "PRECHECK.json")
    return {"schema": "hepta.cell.T6.preflight.v1", "passed": True,
            "protocol_mutations_rejected": rejected, "step_norm_negative_controls": norm_rejected,
            "integer_threshold_boundary_cases": 4, "native_rate_mapping_immutable": True,
            "python_or_template_asts": len(trees), "reused_files_byte_identical": len(reused),
            "prior_trajectory_check_sources_unchanged": True,
            "single_native_constructor_in_runner": True, "persisted_boundary_before_assessment_call": True,
            "observed_function_signature_has_no_spec_or_true_model": True,
            "these_are_structural_checks_not_security_isolation": True,
            "science_training_or_assessment_runs": 0, "native_invocations": 0,
            "new_environment_or_trajectory_generation": 0, "source_lock_created": False,
            "fixed_contract_sha256": hashlib.sha256(json.dumps(fixed_fields(), sort_keys=True).encode()).hexdigest(),
            "source_identities": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                  for name in sorted(trees)}}


def main():
    try:
        result = checks()
        save(ROOT / "PRECHECK.json", result)
        print(json.dumps(result, sort_keys=True))
    except BaseException:
        save(ROOT / "PRECHECK_FAILURE.json", {"traceback": traceback.format_exc(),
                                              "science_training_or_assessment_runs": 0, "native_invocations": 0})
        raise


if __name__ == "__main__":
    main()
