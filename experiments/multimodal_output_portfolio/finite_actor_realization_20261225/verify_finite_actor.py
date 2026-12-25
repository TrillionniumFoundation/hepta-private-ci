"""First actual finite-neural realization; fixed K, no fitting or candidate search."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback
import numpy as np
import finite_actor_dependencies as inputs
from finite_actor_dependencies import core, objective, dep, qualification, support
from finite_actor_checks import floor_reference, replay, integrate

HERE = Path(__file__).resolve().parent


def identity():
    manifest = json.loads((HERE / "SOURCE_MANIFEST.json").read_bytes())
    if set(manifest["execution_files"]) != {p.name for p in HERE.glob("*.py")} | {"PROTOCOL.json"}:
        raise RuntimeError("new finite-actor source set changed")
    for name, expected in manifest["execution_files"].items():
        if inputs.digest(HERE / name) != expected["sha256"]:
            raise RuntimeError("finite-actor source changed after freeze: " + name)
    if inputs.identity() != manifest["reference_files"]:
        raise RuntimeError("the frozen original reference closure changed")
    return {"source_manifest_sha256": inputs.digest(HERE / "SOURCE_MANIFEST.json"),
            "reference_files": manifest["reference_files"]}


def qualify(result, arrays, counts):
    result["source_before"] = identity()
    selected, anchor, observed, mean, signal, provider = inputs.load()
    parameters = {k: v.copy() for k, v in selected.items()}
    parameters["actor_w"].fill(0.)
    parameters["actor_b"] = np.array([math.log(4096), 0., 0.], dtype=np.float64)
    changed = [k for k in core.SHAPES if not np.array_equal(selected[k], parameters[k])]
    if changed != ["actor_w", "actor_b"]:
        raise AssertionError("the realization changed more than the two declared actor blocks")
    original_hashes = {k: inputs.array_sha(v) for k, v in selected.items()}
    actual_hashes = {k: inputs.array_sha(v) for k, v in parameters.items()}
    law_identity = (signal.source_id, provider.source_id)
    arrays.update(observed=observed, mean=mean, visible_kernel_weight=signal.weight,
        visible_kernel_bias=signal.bias, target_map_weight=provider.weight,
        target_map_bias=provider.bias, target_labels=provider.labels,
        target_templates=provider.missing_templates)
    for label, p in (("anchor", anchor), ("selected", selected), ("finite", parameters)):
        arrays.update({label+"_parameter_"+k: v.copy() for k, v in p.items()})
    tree = core.forward(parameters, observed, mean, signal)
    law = provider.bind(observed)
    finite = objective.evaluate(tree, law)
    reference_tree, reference = floor_reference(tree, law)
    records = support.path_law(tree, finite)
    floor_records = support.path_law(reference_tree, reference)
    actual = replay(parameters, observed, mean, signal, provider, tree, finite, arrays, counts)
    actual_metrics, forward_metrics, floor_metrics = actual["metrics"], integrate(records), integrate(floor_records)
    original_paths = json.loads((inputs.ROOT / inputs.PATH_NAME).read_bytes())
    original_qualification = json.loads((inputs.ROOT / inputs.QUAL_NAME).read_bytes())
    anchor_metrics = integrate(original_paths["baseline"])
    selected_metrics = integrate(original_paths["candidate_2"])
    anchor_ndu = original_qualification["training_trial"]["baseline"]["recursive_ndu"]
    finite_ndu = finite.metrics["root_recursive_utility"]
    floor_ndu = reference.metrics["root_recursive_utility"]
    errors = {k: abs(actual_metrics[k]-forward_metrics[k]) for k in actual_metrics}
    if max(errors.values()) > 2e-12:
        raise AssertionError("actual replay and complete forward integral disagree")
    probabilities = tree.nodes[()].policy[0]
    for path, node in tree.nodes.items():
        expected = probabilities if len(path) < 2 else np.array([1., 0., 0.])
        if not np.array_equal(node.policy, np.broadcast_to(expected, node.policy.shape)):
            raise AssertionError("the compiled original actor is not the declared constant policy")
    action_tv = float(np.abs(probabilities-np.array([14/16, 1/16, 1/16])).sum()/2)
    path_tv = max(math.fsum(abs(a["mass"]-b["mass"]) for a, b in zip(records, floor_records)
                           if a["context"] == i)/2 for i in (0, 1))
    continuation = float(probabilities[1]+probabilities[2])
    closed_work = 4+18*continuation+18*continuation**2
    if (action_tv >= 1/2500 or path_tv > 1/1250 or
            abs(actual_metrics["mean_work"]-closed_work) > 2e-12 or
            actual_metrics["mean_work"] > 6.54025288 or
            abs(actual_metrics["external_moment"]-floor_metrics["external_moment"]) > 1/1145 or
            abs(finite_ndu-floor_ndu) > .0123):
        raise AssertionError("the predeclared finite-actor error bound failed")
    if (finite_ndu <= anchor_ndu+1e-12 or
            actual_metrics["external_moment"] > anchor_metrics["external_moment"]-1e-12):
        raise AssertionError("the finite neural actor failed the declared original-anchor margins")
    if law_identity != (signal.identity(), provider.identity()):
        raise AssertionError("a frozen law changed")
    if any(inputs.array_sha(selected[k]) != original_hashes[k] for k in selected):
        raise AssertionError("the input selected model was mutated")
    support.retain_model(arrays, "actual_neural", parameters, tree, finite)
    result.update(passed=True, changed_blocks=changed, actual_f64_bias=parameters["actor_b"].tolist(),
        original_selected_parameter_sha256=original_hashes, actual_parameter_sha256=actual_hashes,
        law_source_ids={"visible_kernel": signal.source_id, "target_map": provider.source_id},
        original_admission_passed_without_modification=True, finite_metrics=finite.metrics,
        actual_path_metrics=actual_metrics, original_anchor_metrics=anchor_metrics,
        original_selected_metrics=selected_metrics, original_anchor_ndu=anchor_ndu,
        floor_reference_metrics={"recursive_ndu": floor_ndu, **floor_metrics},
        numeric_comparisons={"action_total_variation": action_tv, "maximum_context_path_total_variation": path_tv,
            "ndu_difference_from_floor": finite_ndu-floor_ndu,
            "external_moment_difference_from_floor": actual_metrics["external_moment"]-floor_metrics["external_moment"],
            "ndu_gain_over_original_anchor": finite_ndu-anchor_ndu,
            "external_moment_margin_to_original_anchor": anchor_metrics["external_moment"]-actual_metrics["external_moment"],
            "closed_form_expected_work": closed_work, "actual_vs_forward_errors": errors},
        constant_actual_action_probability=probabilities.tolist(), replay=actual,
        path_laws={"finite_forward": records, "floor_reference": floor_records},
        source_after=identity())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    arrays, counts = {}, {}
    result = {"passed": False, "execution_identity": "finite_neural_first_v1_418b8fb2f8fc",
              "actual_runtime_profile": core.PROFILE,
              "purpose": "first actual original neural-runtime realization of the fixed all-Emit floor vertex"}
    started = time.monotonic()
    previous = sys.getprofile()
    sys.setprofile(qualification.profiler(counts))
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            qualify(result, arrays, counts)
    except Exception as error:
        result.update(exception=type(error).__name__, reason=str(error), traceback=traceback.format_exc())
    finally:
        sys.setprofile(previous)
    result.update(wall_seconds=time.monotonic()-started, observed_function_calls=counts,
        runtime={"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()},
        scope={"public_synthetic_only": True, "contexts_previously_known": 2,
               "new_64_context_study_read": False, "old_results_rerun": False,
               "private_inputs_or_natural_media_used": False, "original_admission_changed": False,
               "kernel_or_target_law_fitted": False, "table_lookup_used_online": False,
               "rigorous_outward_rounding": False, "statistical_confidence": False,
               "neural_global_optimum": False, "new_training": False})
    np.savez_compressed(options.output / "RETAINED_ARRAYS.npz", **arrays)
    if "path_laws" in result:
        (options.output / "PATH_LAWS.json").write_text(json.dumps(result.pop("path_laws"), indent=2)+"\n")
    result["retained_arrays_sha256"] = inputs.digest(options.output / "RETAINED_ARRAYS.npz")
    result["retained_array_count"] = len(arrays)
    (options.output / "QUALIFICATION.json").write_text(json.dumps(result, indent=2)+"\n")
    manifest = {p.name: {"bytes": p.stat().st_size, "sha256": inputs.digest(p)}
                for p in sorted(options.output.iterdir()) if p.is_file()}
    (options.output / "RESULT_MANIFEST.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps({k: result[k] for k in ("passed", "wall_seconds", "observed_function_calls",
                                            "retained_array_count")}, indent=2), flush=True)
    if not result["passed"]:
        print(result.get("traceback", "qualification failed"), flush=True)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
