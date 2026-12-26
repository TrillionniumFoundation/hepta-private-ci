"""Recovery-v2 N=1 export from recovered original physical model bytes."""
import argparse
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback
import numpy as np
import root_dependencies as upstream
from root_dependencies import core, objective, dep, qualification
from observable_policy import PROFILE, RuntimeModel, ObservablePolicy, observation_key

HERE = Path(__file__).resolve().parent
OLD_EXPORT_SHA = "2b355f6dc153229af40a009b12bdac3a3558d0d55c8c82bdb179ebc0cffa28a9"


def identity():
    manifest = json.loads((HERE / "EXPORT_SOURCE_MANIFEST.json").read_bytes())
    for name, row in manifest["execution_files"].items():
        if upstream.digest(HERE / name) != row["sha256"]:
            raise RuntimeError("recovery export source changed: " + name)
    if manifest["reference_files"] != upstream.identity():
        raise RuntimeError("the exact restored root closure changed")
    return upstream.digest(HERE / "EXPORT_SOURCE_MANIFEST.json")


def context_graph(model, observed, provider, index, archive=None, prefix=None):
    model.check()
    tree = core.forward(model.parameters, observed, model.mean, model.signal)
    result = objective.evaluate(tree, provider.bind(observed))
    keys = {path: observation_key(observed, len(path), core.remaining(len(path)), node.state)
            for path, node in tree.nodes.items()}
    rows, differences = {}, {}
    for number, (path, node) in enumerate(tree.nodes.items()):
        generation, key = len(path), keys[path]
        coeff = dep.driver.coefficients_from_features(node.readout[0].tolist())
        refinements = {}
        if generation < 2:
            for action in (1, 2):
                refinements[str(action)] = {"p_plus": float(node.signals[action].probability_plus[0]),
                    "minus": keys[path+((action, -1),)], "plus": keys[path+((action, 1),)],
                    "fee_units": 18, "current_fee": 18*core.PRICE}
        row = {"generation": generation, "remaining_units": core.remaining(generation),
            "state": node.state.flat()[0].tolist(), "readout": node.readout[0].tolist(),
            "coefficients": {"rho": coeff.rho, "cubic": coeff.cubic,
                             "amplitude": coeff.amplitude, "raw": list(coeff.raw)},
            "terminal_ce": float(result.leaves[path].value[0]),
            "q_emit": float(result.action_values[path][0, 0]), "original_pi": node.policy[0].tolist(),
            "original_recursive_value": float(result.values[path][0]), "refinements": refinements}
        if key in rows:
            old = {k: v for k, v in rows[key].items() if k != "aliases"}
            if old != row:
                raise ValueError("one identical public state has inconsistent future metadata")
            rows[key]["aliases"].append(path)
        else:
            rows[key] = {**row, "aliases": [path]}
        if archive is not None:
            actual = {"state": node.state.flat(), "outputs": node.outputs, "policy": node.policy,
                "log_reach": node.log_reach, "terminal_ce": result.leaves[path].value,
                "recursive_value": result.values[path], "action_values": result.action_values[path]}
            for name, value in actual.items():
                expected = archive[f"{prefix}_node_{number}_{name}"][index:index+1]
                error = float(np.max(np.abs(value-expected)))
                differences[name] = max(differences.get(name, 0.), error)
                if error > 1e-12:
                    raise AssertionError("N1 evaluation differs from original N2: " + name)
    decisions = sorted((key for key, row in rows.items() if row["generation"] < 2),
                       key=lambda key: (rows[key]["generation"], key))
    return {"index": index, "observed": observed[0].tolist(), "root_key": keys[()],
        "decision_keys": decisions, "nodes": rows, "raw_physical_path_nodes": len(tree.nodes),
        "unique_observable_nodes": len(rows),
        "original_context_ndu_after_init": result.metrics["root_recursive_utility"],
        "original_context_external_net_ce": result.metrics["root_physical_flat_ce_diagnostic"],
        "original_mean_work": result.metrics["mean_physical_work"],
        "old_N2_reference_maximum_differences": differences,
        "full_tree_offline_ledger": tree.ledger}


def build():
    selected, anchor, observed, mean, signal, provider = upstream.load()
    models = []
    old = json.loads((upstream.ROOT / upstream.QUAL_NAME).read_bytes())["training_trial"]
    with np.load(upstream.ROOT / upstream.ARRAY_NAME, allow_pickle=False) as archive:
        for name, parameters, prefix in (("anchor", anchor, "baseline"), ("selected", selected, "candidate_2")):
            model = RuntimeModel(parameters, mean, signal)
            contexts = [context_graph(model, observed[i:i+1], provider, i, archive, prefix) for i in (0, 1)]
            rows = {}
            for context in contexts:
                for key, row in context["nodes"].items():
                    policy = tuple(row["original_pi"])
                    if key in rows and rows[key] != policy:
                        raise ValueError("one public observation has conflicting original policies")
                    rows[key] = policy
            policy = ObservablePolicy(model.model_id, rows)
            metrics = {
                "recursive_ndu": -math.log(math.fsum(math.exp(-4*c["original_context_ndu_after_init"]) for c in contexts)/2)/4,
                "external_net_ce": -math.log(math.fsum(math.exp(-4*c["original_context_external_net_ce"]) for c in contexts)/2)/4,
                "mean_physical_work": math.fsum(c["original_mean_work"] for c in contexts)/2}
            original = old["baseline"] if name == "anchor" else old["candidate_records"][2]
            differences = {key: metrics[key]-original[key] for key in metrics}
            if max(abs(x) for x in differences.values()) > 1e-12:
                raise AssertionError("recovered whole-model metrics differ from original record")
            models.append({"name": name, "model_id": model.model_id, "parent_record": prefix,
                "parameter_sha256": {k: upstream.array_sha(v) for k, v in parameters.items()},
                "parameter_shapes": {k: list(v.shape) for k, v in parameters.items()},
                "visible_kernel_source_id": signal.source_id, "target_law_source_id": provider.source_id,
                "original_policy_id": policy.policy_id, "original_complete_policy_metrics": metrics,
                "old_N2_metric_differences": differences, "contexts": contexts})
    expected_ids = ["cc8780a053378e88be8fb38af88da7b006178f1b4191d6c2b87d79b9f117b0e2",
                    "d306732754ad041be15fb9f360b9ca7f81413b3691ca8dd39006e7799d5763f9"]
    if [m["model_id"] for m in models] != expected_ids:
        raise AssertionError("recovered model identities differ from the original export")
    return {"schema": "hepta.qvi.observable-floor.fixed-model-export.v1", "profile": PROFILE,
        "root_source_manifest_sha256": upstream.ROOT_MANIFEST, "retained_arrays_sha256": upstream.ARRAY_SHA,
        "eta": 4., "price": .0005, "tariff": {"init": 1, "emit": 3, "refine": 18, "cap": 40,
            "lookup_controller": 1, "selected_kernel": 1, "physical_tick": 1},
        "baseline": {"model": "anchor", "policy_id": models[0]["original_policy_id"]}, "models": models,
        "execution_batch_size": 1, "old_reference_batch_size": 2,
        "observation_key_fields": ["observed64", "generation", "remaining_units", "full_state400"],
        "history_paths_used_as_policy_inputs": False, "state_quantization_used": False,
        "private_data_or_natural_media_used": False, "lookup_tariff_implies_hardware_cost_equivalence": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    counts, result = {}, {"passed": False, "execution_identity": "lookup_export_recovery_v2_418b8fb2f8fc",
        "original_export_raw_bytes_survived": False, "new_exporter_matches_original_source_bytes": False,
        "original_export_sha256_from_retained_tool_receipt": OLD_EXPORT_SHA,
        "original_source_and_model_closure_restored_exactly": True}
    started, previous = time.monotonic(), sys.getprofile()
    sys.setprofile(qualification.profiler(counts))
    try:
        result["source_manifest_before"] = identity()
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            data = build()
        file = options.output / "MODEL_EXPORT.json"
        file.write_text(json.dumps(data, indent=2)+"\n")
        result.update(passed=True, export_sha256=upstream.digest(file), export_bytes=file.stat().st_size,
            new_export_bytes_match_original_receipt=upstream.digest(file) == OLD_EXPORT_SHA,
            model_ids=[m["model_id"] for m in data["models"]], source_manifest_after=identity())
    except Exception as error:
        result.update(exception=type(error).__name__, reason=str(error), traceback=traceback.format_exc())
    finally:
        sys.setprofile(previous)
    result.update(wall_seconds=time.monotonic()-started, actual_function_calls=counts,
        runtime={"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()})
    (options.output / "EXPORT_QUALIFICATION.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, indent=2), flush=True)
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
