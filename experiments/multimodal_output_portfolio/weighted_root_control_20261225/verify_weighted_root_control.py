"""Frozen-source local qualification; no private data, network or media codecs."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback
import numpy as np
import weighted_control_core as core
import weighted_control_adjoint as adjoint
from weighted_control_dependencies import (adapter, dep, driver, physical, q, source_identity,
                                           target_law, terminal, REFERENCE_COMMIT)
from weighted_control_objective import evaluate
from weighted_control_decimal_reference import check as decimal_check
from weighted_control_gradient_checks import checks as gradient_checks
from weighted_control_runtime_checks import admission, billed_failures, routes
from weighted_control_qualification_support import fixture, path_law, external_net_ce, retain_model
from weighted_control_training_trial import trial
from weighted_visible_kernel import FrozenVisibleKernel

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity():
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_bytes())
    expected = {path.name for path in HERE.glob("*.py")}|{"PROTOCOL.json"}
    if set(manifest["execution_files"]) != expected:
        raise RuntimeError("the complete declared qualification source set changed")
    for name, entry in manifest["execution_files"].items():
        if digest(HERE/name) != entry["sha256"] or (HERE/name).stat().st_size != entry["bytes"]:
            raise RuntimeError("a source was changed after freeze: "+name)
    if manifest["reference_commit"] != REFERENCE_COMMIT:
        raise RuntimeError("the upstream admission identity changed")
    dependencies = source_identity()
    if manifest["reference_files"] != dependencies:
        raise RuntimeError("the full original source closure differs")
    return {"manifest_sha256": digest(HERE/"SOURCE_MANIFEST.json"),
        "new_execution_file_count": len(expected), "frozen_dependency_file_count": len(dependencies),
        "reference_commit": REFERENCE_COMMIT}


def profiler(actual):
    functions = {q.initial_state: "qvi.initial_state", q.step: "qvi.step",
        q.rollout: "qvi.rollout", q.pullback: "qvi.pullback", q.initial_pullback: "qvi.initial_pullback",
        physical.prepare: "original_prepare", terminal.terminal: "original_joint_terminal.terminal",
        terminal.pullback: "original_joint_terminal.pullback", core.forward: "full_tree.forward",
        core.actor: "actor", target_law.FrozenAffineLawMap.bind: "original_target_map.bind",
        target_law.FrozenAffineLawMap.pullback: "original_target_map.pullback",
        FrozenVisibleKernel.evaluate: "visible_kernel.evaluate", FrozenVisibleKernel.pullback: "visible_kernel.pullback",
        type(adapter).forward: "weighted_adapter.forward", type(adapter).pullback: "weighted_adapter.pullback",
        driver.implicit_bernoulli: "weighted_implicit.solve"}
    codes = {function.__code__: name for function, name in functions.items()}
    def increment(key, value=1):
        actual[key] = actual.get(key, 0)+value
    def record(frame, event, result):
        name = codes.get(frame.f_code)
        if name is None:
            return
        if event == "call":
            increment(name+".calls")
            if name == "qvi.step":
                increment("qvi.step_examples", len(frame.f_locals["state"].boundary))
            elif name == "qvi.pullback":
                trace = frame.f_locals["trace"]
                increment("qvi.reverse_tick_examples", len(trace.steps)*len(trace.initial.boundary))
        elif event == "return":
            increment(name+(".completed" if result is not None else ".failed"))
    return record


def qualify(arrays, actual, result):
    result["source_identity"] = identity()
    p, observed, mean, signal, provider = fixture()
    arrays.update(observed=observed, mean=mean, visible_kernel_weight=signal.weight,
        visible_kernel_bias=signal.bias, target_map_weight=provider.weight,
        target_map_bias=provider.bias, target_labels=provider.labels, target_templates=provider.missing_templates)
    tree = core.forward(p, observed, mean, signal)
    objective = evaluate(tree, provider.bind(observed))
    gradient, input_bar, details = adjoint.gradients(tree, objective, provider)
    arrays["anchor_input_gradient"] = input_bar
    retain_model(arrays, "baseline", p, tree, objective)
    result["anchor"] = {**objective.metrics, **details,
        "visible_kernel_source_id": signal.source_id, "target_map_source_id": provider.source_id,
        "maximum_physical_mass_error": max(float(np.max(np.abs(node.state.active.sum(axis=2)
            +node.state.age.sum(axis=2)+node.state.escape-1))) for node in tree.nodes.values())}
    result["decimal_reference"] = decimal_check(tree, objective)
    result["gradient_checks"] = gradient_checks(p, observed, mean, signal, provider, tree, objective,
                                                 gradient, input_bar, arrays)
    result["runtime_routes"] = routes(p, observed, mean, signal, tree, arrays)
    result["admission"] = admission(p, observed, mean, signal, provider, tree, objective)
    result["billed_failed_attempts"] = billed_failures(p, observed, mean, signal, tree, arrays)
    training, path_records = trial(p, observed, mean, signal, provider, tree, objective, gradient, arrays, actual)
    result["training_trial"] = training
    result["path_laws"] = path_records
    result["independent_anchor_external_ce"] = external_net_ce(path_law(tree, objective))
    result["source_identity_after"] = identity()
    result["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    arguments.output.mkdir(parents=True, exist_ok=False)
    arrays, actual, result = {}, {}, {"passed": False, "profile": core.PROFILE}
    start = time.monotonic()
    previous = sys.getprofile()
    sys.setprofile(profiler(actual))
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            qualify(arrays, actual, result)
    except Exception as error:
        result.update(exception=type(error).__name__, reason=str(error), traceback=traceback.format_exc())
    finally:
        sys.setprofile(previous)
    result.update(wall_seconds=time.monotonic()-start, observed_function_calls=actual,
        runtime={"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()},
        scope={"public_synthetic_only": True, "private_bank_read": False,
               "natural_media_codec_run": False, "external_feedback_law_learned": False,
               "rigorous_outward_rounding_claimed": False, "statistical_confidence_claimed": False,
               "global_neural_parameter_optimum_proved": False})
    np.savez_compressed(arguments.output/"RETAINED_ARRAYS.npz", **arrays)
    if "path_laws" in result:
        (arguments.output/"PATH_LAWS.json").write_text(json.dumps(result.pop("path_laws"), indent=2)+"\n")
    if "training_trial" in result:
        (arguments.output/"TRAINING_TRIAL.json").write_text(json.dumps(result["training_trial"], indent=2)+"\n")
    result["retained_arrays_sha256"] = digest(arguments.output/"RETAINED_ARRAYS.npz")
    result["retained_array_count"] = len(arrays)
    (arguments.output/"QUALIFICATION.json").write_text(json.dumps(result, indent=2)+"\n")
    files = {p.name: {"bytes": p.stat().st_size, "sha256": digest(p)}
             for p in sorted(arguments.output.iterdir()) if p.is_file()}
    (arguments.output/"RESULT_MANIFEST.json").write_text(json.dumps(files, indent=2)+"\n")
    print(json.dumps({key: result[key] for key in ("passed", "wall_seconds", "observed_function_calls",
                      "retained_array_count")}, indent=2), flush=True)
    if not result["passed"]:
        print(result.get("traceback", "qualification failed"), flush=True)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
