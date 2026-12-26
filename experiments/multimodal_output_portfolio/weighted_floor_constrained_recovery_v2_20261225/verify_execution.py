"""Explicit recovery-v2 qualification; original lost results are not overwritten."""
import argparse
import importlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback
import numpy as np
import root_dependencies as upstream
from observable_policy import PROFILE, RuntimeModel
import policy_compiler
import execution_checks as checks
from export_model import identity as export_identity

HERE = Path(__file__).resolve().parent
MATH = HERE / "math_solver"
EXPORT = HERE / "exports/recovery_v2/MODEL_EXPORT.json"
MATH_RESULTS = MATH / "results/recovery_v2"
sys.path.insert(0, str(MATH))


def identity():
    manifest = json.loads((HERE / "RUNTIME_SOURCE_MANIFEST.json").read_bytes())
    for group in ("execution_files", "admitted_input_files"):
        for name, row in manifest[group].items():
            if upstream.digest(HERE / name) != row["sha256"]:
                raise RuntimeError("lookup recovery identity changed: " + name)
    if upstream.identity() != manifest["reference_files"]:
        raise RuntimeError("the exact recovered model closure differs")
    return {"source_manifest_sha256": upstream.digest(HERE / "RUNTIME_SOURCE_MANIFEST.json"),
            "export_source_manifest_sha256": export_identity(),
            "execution_file_count": len(manifest["execution_files"]),
            "admitted_input_count": len(manifest["admitted_input_files"]),
            "original_reference_count": len(manifest["reference_files"])}


def qualify(result, arrays, counts):
    result["source_before"] = identity()
    export = json.loads(EXPORT.read_bytes())
    math_result = json.loads((MATH_RESULTS / "MATH_QUALIFICATION.json").read_bytes())
    selected_policy = json.loads((MATH_RESULTS / "SELECTED_POLICY.json").read_bytes())
    if (selected_policy["qualification_passed"] != math_result["passed"]
            or selected_policy["baseline_fallback"] == math_result["passed"]):
        raise ValueError("mathematical selection and qualification status disagree")
    parser = importlib.import_module("frontier_solver")
    if Path(parser.__file__).resolve() != MATH / "frontier_solver.py":
        raise RuntimeError("a different mathematical parser was imported")
    parser.parse_export(export)
    selected, anchor, observed, mean, signal, provider = upstream.load()
    models = {"anchor": RuntimeModel(anchor, mean, signal), "selected": RuntimeModel(selected, mean, signal)}
    metadata = {row["name"]: row for row in export["models"]}
    for name, model in models.items():
        if (model.model_id != metadata[name]["model_id"] or
                {k: upstream.array_sha(v) for k, v in model.parameters.items()} != metadata[name]["parameter_sha256"]):
            raise AssertionError("exported and actual physical parameter identities differ")
    choice = selected_policy["model"]
    words = [context["word"] for context in selected_policy["contexts"]]
    table = (policy_compiler.original(metadata[choice]) if all(word is None for word in words)
             else policy_compiler.vertices(metadata[choice], words))
    if table.model_id != selected_policy["model_id"]:
        raise AssertionError("selected table/model identities differ")
    for context in selected_policy["contexts"]:
        for key, probability in context["probabilities_by_visible_key"].items():
            if tuple(probability) != table.lookup(key):
                raise AssertionError("compiled visible table differs from mathematical selection")
    results = {}
    for name in ("anchor", "selected"):
        policy = table if name == choice else policy_compiler.original(metadata[name])
        results[name] = checks.replay(models[name], metadata[name], policy, observed, provider, arrays, counts)
    actual, baseline = results[choice]["metrics"], results["anchor"]["original_policy_metrics"]
    expected = math_result["complete_enumeration_winner"] if not selected_policy["baseline_fallback"] else math_result["baseline"]
    comparisons = {"actual_vs_selected_moment": abs(actual["moment"]-expected["moment"]),
        "actual_vs_selected_external_ce": abs(actual["external_net_ce"]-expected["net_ce"]),
        "actual_vs_selected_work": abs(actual["mean_work"]-expected["mean_work"]),
        "actual_anchor_vs_math_baseline_moment": abs(baseline["moment"]-math_result["baseline"]["moment"])}
    if max(comparisons.values()) > 2e-12:
        raise AssertionError("actual deployment and mathematical policy metrics disagree")
    original_anchor = policy_compiler.original(metadata["anchor"])
    if table.policy_id != original_anchor.policy_id and actual["moment"] > baseline["moment"]-1e-12:
        raise AssertionError("the actual complete-context external risk constraint failed")
    rejected = checks.rejection_checks(models, metadata[choice], table, observed)
    aliases = checks.alias_probe(models["anchor"], observed, provider, export, parser.parse_export, arrays)
    arrays.update(observed=observed, mean=mean, visible_kernel_weight=signal.weight,
        visible_kernel_bias=signal.bias, target_map_weight=provider.weight,
        target_map_bias=provider.bias, target_labels=provider.labels, target_templates=provider.missing_templates)
    result.update(passed=bool(math_result["passed"]), interface_qualification_passed=True,
        mathematical_qualification_passed=math_result["passed"],
        selected_candidate_id=selected_policy["candidate_id"], selected_model=choice,
        selected_policy_id=table.policy_id, actual_selected_metrics=actual,
        actual_original_anchor_metrics=baseline,
        external_moment_difference_from_original_anchor=actual["moment"]-baseline["moment"],
        actual_vs_mathematical_errors=comparisons, actual_model_executions=results,
        rejections=rejected, visible_state_alias_probe=aliases, source_after=identity())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    arrays, counts = {}, {}
    result = {"passed": False, "profile": PROFILE,
        "execution_identity": "lookup_runtime_recovery_v2_418b8fb2f8fc",
        "original_first_runtime_passed_tool_receipt": True,
        "original_first_qualification_sha256_receipt": "1a8a7c9bdfae5ac9ca94f9b2a97609d0d9d4698f9642454f5d54512c4bfb113f",
        "original_first_raw_results_lost": True, "new_runtime_source_claims_original_byte_identity": False}
    started, previous = time.monotonic(), sys.getprofile()
    sys.setprofile(checks.profiler(counts))
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            qualify(result, arrays, counts)
    except Exception as error:
        result.update(exception=type(error).__name__, reason=str(error), traceback=traceback.format_exc())
    finally:
        sys.setprofile(previous)
    result.update(wall_seconds=time.monotonic()-started, observed_function_calls=counts,
        runtime={"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()},
        scope={"two_previously_known_public_synthetic_contexts": True, "private_media_read": False,
            "new_contexts_read": False, "hidden_innovation_or_target_used_in_lookup_key": False,
            "lookup_unit_implies_hardware_equivalence": False, "exact_real_global_neural_optimum": False,
            "rigorous_outward_rounding": False, "statistical_confidence": False})
    np.savez_compressed(options.output / "REPLAY_ARRAYS.npz", **arrays)
    result.update(retained_array_count=len(arrays),
                  retained_arrays_sha256=upstream.digest(options.output / "REPLAY_ARRAYS.npz"))
    (options.output / "RUNTIME_QUALIFICATION.json").write_text(json.dumps(result, indent=2)+"\n")
    manifest = {p.name: {"bytes": p.stat().st_size, "sha256": upstream.digest(p)}
                for p in sorted(options.output.iterdir()) if p.is_file()}
    (options.output / "RUNTIME_RESULT_MANIFEST.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps({k: result[k] for k in ("passed", "wall_seconds", "observed_function_calls",
                                            "retained_array_count")}, indent=2), flush=True)
    if not result["passed"]:
        print(result.get("traceback", "mathematical qualification failed"), flush=True)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
