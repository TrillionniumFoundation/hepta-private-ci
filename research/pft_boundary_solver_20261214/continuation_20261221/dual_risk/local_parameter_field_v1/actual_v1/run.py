"""One frozen local-field actual-model evaluation; no fitting or candidate search."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "2"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_files(base, mapping):
    result = {}
    for name, expected in mapping.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("manifest path is not relative and contained")
        path = base / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("manifest file absent or not regular: "+name)
        observed = file_sha(path)
        if observed != expected:
            raise ValueError("manifest hash differs: "+name)
        result[name] = {"sha256": observed, "bytes": path.stat().st_size}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--candidate-dir", required=True, type=Path)
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--max-seconds", type=int, default=540)
    args = parser.parse_args()
    if not 1 <= args.max_seconds <= 600:
        raise ValueError("actual observation budget must be at most 600 seconds")
    actual = Path(__file__).resolve().parent
    family, study = actual.parent, actual.parent.parent
    manifest_path = actual / "MANIFEST.json"
    if file_sha(manifest_path) != args.manifest_sha256:
        raise ValueError("actual source manifest identity differs")
    manifest = json.loads(manifest_path.read_text())
    sources = verify_files(study, manifest["source_sha256"])
    inputs = verify_files(study, manifest["input_sha256"])
    candidate_files = verify_files(args.candidate_dir, manifest["candidate_sha256"])
    sys.path[:0] = [str(actual), str(family), str(study/"fresh64")]
    import numpy as np
    from evidence import (array_record, exact_words, parent_statistics, path_metrics,
                          save_npz, write_new, phase)
    from field import LocalParameterField
    from observations import (FieldTiming, field_panel, free_greedy, save_observation,
                              routing_snapshot, routing_summary)
    from prepare_data import derive_inputs
    from runtime import load_model, restore_all
    protocol = json.loads((family/"PROTOCOL.json").read_text())
    gates = json.loads((actual/"ACTUAL_PROTOCOL.json").read_text())
    profile = json.loads((study/"fresh64/RUNTIME_PROFILE.json").read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    out = args.output
    start, cpu_start = time.monotonic(), time.process_time()
    deadline = start+args.max_seconds
    phases, timer = {}, FieldTiming()
    runtime = snapshot = before_routes = None
    result = {"schema": "pft.local-field.actual.v1", "completed": False,
        "all_scientific_checks": False, "manifest_sha256": args.manifest_sha256,
        "sources": sources, "inputs": inputs, "candidate_files": candidate_files,
        "protocol": gates, "phases": phases, "panels": {},
        "fitting_calls": 0, "automatic_differentiation_calls": 0,
        "candidate_selection_using_third": False, "third_replacements": 0,
        "model_weight_disk_writes": 0, "scope": gates["scope"]}
    fatal = None
    try:
        with phase(phases, "candidate_and_model_file_verification"):
            fit = json.loads((args.candidate_dir/"RESULTS.json").read_text())
            if fit["candidate_sha256"] != candidate_files["FIELD.npz"]["sha256"] or not fit["all_cached_checks"]:
                raise ValueError("frozen fit result is not internally consistent")
            with np.load(args.candidate_dir/"FIELD.npz", allow_pickle=False) as f:
                expected = {"centers": ((33, 128), np.float32),
                    "radii2": ((33,), np.float64), "labels": ((33,), np.int64),
                    "amplitudes": ((33,), np.float64)}
                for name, (shape, dtype) in expected.items():
                    if f[name].shape != shape or f[name].dtype != dtype or not np.isfinite(f[name]).all():
                        raise ValueError("candidate array contract differs: "+name)
                field = LocalParameterField(f["centers"], f["radii2"], f["labels"], f["amplitudes"])
                fit_prompt, fit_targets = f["prompt"].copy(), f["targets"].copy()
            with np.load(study/"fresh64/actual_v1/PARENT_STATISTICS.npz", allow_pickle=False) as p:
                writable = p["writable"].copy()
                cached_teacher_hidden = p["teacher_hidden"].copy()
                cached_teacher_selected = p["teacher_selected_logits"].copy()
            if writable.dtype != np.int64 or not np.array_equal(writable, np.unique(field.labels)):
                raise ValueError("frozen writable columns disagree with field labels")
            result["model_files"] = verify_files(args.model_path, profile["model_files"])
            result["fit_observation"] = {
                "cloud_provider_success_claimed": False,
                "platform_state": "failed",
                "post_input_verification": "not_confirmed",
                "child_all_cached_checks": fit["all_cached_checks"],
                "rounded_coefficient_energy": fit["rounded_coefficient_energy"],
                "floating_dual_lower": fit["floating_dual_lower"],
                "rounded_energy_minus_floating_dual_lower":
                    fit["rounded_coefficient_energy"]-fit["floating_dual_lower"]}
        with phase(phases, "third_panel_derivation_after_candidate_freeze"):
            panels, prompt, targets, starts, provenance = derive_inputs(
                study, args.corpus, args.model_path/"tokenizer.json", protocol)
            if not np.array_equal(prompt, fit_prompt) or not np.array_equal(targets, fit_targets):
                raise ValueError("actual task differs from frozen candidate")
            result["third_panel_provenance"] = provenance
            result["third_inputs"] = save_npz(out, "THIRD64_INPUTS.npz",
                {"contexts": panels["third64"][0], "labels": panels["third64"][1],
                 "token_starts": starts}, gates["output_bytes"])
            result["evaluation_inputs"] = save_npz(out, "EVALUATION_INPUTS.npz",
                {"prompt": prompt, "targets": targets, "writable": writable}, gates["output_bytes"])
        with phase(phases, "model_load"):
            runtime, snapshot, head = load_model(args.model_path, profile, deadline)
            before_routes = routing_snapshot(runtime)
            result["parent_state_before"] = runtime.state_digest()
            result["backbone_state_before"] = runtime.state_digest(exclude_head=True)
            result["head_before"] = array_record(head)
        result["software"] = {"python": platform.python_version(),
            "packages": {k: importlib.metadata.version(k) for k in
                ("numpy", "scipy", "torch", "transformers", "tokenizers")},
            "torch_threads": runtime.torch.get_num_threads(),
            "torch_interop_threads": runtime.torch.get_num_interop_threads(),
            "deterministic_algorithms": runtime.torch.are_deterministic_algorithms_enabled(),
            "device": str(runtime.model.embed_out.weight.device),
            "attention": "eager", "use_cache": False}
        for name, (contexts, labels) in panels.items():
            with phase(phases, "panel_"+name, runtime):
                hidden, old, new, info = field_panel(runtime, field, timer, contexts)
                result["panels"][name] = save_observation(
                    out, name, hidden, old, new, labels, writable, field, info,
                    {"contexts": contexts})
        with phase(phases, "teacher_actual_prefixes", runtime):
            hidden, old = runtime.teacher(prompt, targets)
            new, info = timer.apply(field, hidden, old)
            result["teacher"] = save_observation(
                out, "teacher", hidden, old, new, targets, writable, field, info)
            result["teacher"]["path"] = path_metrics(new, targets, gates["path_floor"])
            result["teacher"]["all_target_top1"] = bool(np.array_equal(new.argmax(1), targets))
            result["teacher"]["parent_path"] = path_metrics(old, targets, gates["path_floor"])
            result["teacher"]["cached_hidden_bitwise_equal"] = exact_words(hidden, cached_teacher_hidden)
            result["teacher"]["max_abs_cached_hidden_difference"] = float(
                np.max(np.abs(hidden.astype(float)-cached_teacher_hidden.astype(float))))
            result["teacher"]["max_abs_cached_selected_logit_difference"] = float(
                np.max(np.abs(old[:, writable].astype(float)-cached_teacher_selected.astype(float))))
        with phase(phases, "baseline_free_greedy", runtime):
            hidden, old, new, generated, prefixes, trace, unused = free_greedy(
                runtime, prompt, None, timer, gates["maximum_generation_steps"], gates["eos_token"])
            arrays, metadata = parent_statistics(hidden, old, generated, writable)
            arrays.update(prefixes)
            arrays["generated"] = generated
            result["baseline_greedy"] = {"trace": trace, "parent": metadata,
                "generated_tokens": generated.tolist(),
                "exact_sequence_including_eos": bool(np.array_equal(generated, targets)),
                "arrays": save_npz(out, "baseline_greedy.npz", arrays, gates["output_bytes"])}
        with phase(phases, "field_free_greedy", runtime):
            hidden, old, new, generated, prefixes, trace, info = free_greedy(
                runtime, prompt, field, timer, gates["maximum_generation_steps"], gates["eos_token"])
            prefixes["generated"] = generated
            result["field_greedy"] = save_observation(
                out, "field_greedy", hidden, old, new, generated, writable, field, info, prefixes)
            result["field_greedy"].update(trace=trace, generated_tokens=generated.tolist(),
                exact_sequence_including_eos=bool(np.array_equal(generated, targets)))
        p, c, t = (result["panels"][key] for key in
                   ("protection16", "calibration64", "transfer32"))
        risk = (64*c["risk_half_mean_squared_logit_change"]+
                32*t["risk_half_mean_squared_logit_change"])/96
        checks = {
            "teacher_path_probability_at_least_floor": result["teacher"]["path"]["strict_path_floor_passed"],
            "teacher_target_is_full_vocabulary_top1": result["teacher"]["all_target_top1"],
            "protection_full_logit_drift": p["max_logit_drift"] <= gates["protection_max_logit_drift"],
            "protection_max_abs_nll_change": p["max_abs_nll_change"] <= gates["protection_max_abs_nll_change"],
            "protection_top1_unchanged": p["top1_changes"] == 0,
            "old96_risk_half_mean_squared": risk <= gates["old96_risk_half_mean_squared"],
            "all_zero_gate_rows_bitwise_equal": all(
                v["zero_gate_bitwise_equal"] for v in result["panels"].values()),
            "all_nonselected_logits_bitwise_reconstruct": all(
                v["reconstruction"]["exact_reconstruction"] for v in result["panels"].values()),
            "field_free_greedy_exact_including_eos": result["field_greedy"]["exact_sequence_including_eos"],
            "no_field_failures": timer.failed_calls == 0}
        for name, metrics in result["panels"].items():
            checks[name+"_mean_nll_increase"] = metrics["mean_nll_change"] <= gates["panel_mean_nll_increase"]
        result["old96_risk_half_mean_squared_logit_change"] = risk
        result["checks"] = checks
        result["completed"] = True
    except Exception as exc:
        fatal = exc
        message = str(exc)
        for value, replacement in ((args.model_path, "<model>"), (args.corpus, "<corpus>"),
                (args.candidate_dir, "<candidate>"), (study, "<study>")):
            message = message.replace(str(value), replacement)
        result["failure"] = {"type": type(exc).__name__, "message": message}
        partial = {} if runtime is None else runtime.partial_arrays()
        if runtime is not None:
            partial.update(getattr(runtime, "rollout_partial_arrays", {}))
            if hasattr(runtime, "rollout_failure_trace"):
                result["partial_rollout_trace"] = runtime.rollout_failure_trace
        partial.update({"field_"+k: v for k, v in timer.failure_arrays.items()})
        if partial:
            try:
                result["partial_arrays"] = save_npz(out, "PARTIAL_FAILURE.npz", partial, gates["output_bytes"])
            except Exception as retain_error:
                result["failure_retention_error"] = type(retain_error).__name__+": "+str(retain_error)
    finally:
        finalization_errors = {}
        checks = result.setdefault("checks", {})
        if runtime is not None and before_routes is not None:
            bytes_equal = routes_equal = False
            try:
                result["parent_state_after"] = runtime.state_digest()
                result["backbone_state_after"] = runtime.state_digest(exclude_head=True)
                bytes_equal = result["parent_state_after"] == result["parent_state_before"]
            except Exception as error:
                finalization_errors["state_readback"] = type(error).__name__+": "+str(error)
            try:
                result["routing"] = routing_summary(before_routes, routing_snapshot(runtime))
                routes_equal = result["routing"]["all_equal"]
            except Exception as error:
                finalization_errors["route_readback"] = type(error).__name__+": "+str(error)
            checks["parent_all_tensor_bytes_unchanged"] = bytes_equal
            checks["module_route_and_gradient_metadata_unchanged"] = routes_equal
            if not bytes_equal or not routes_equal:
                recovery = {"attempted": True, "original_checks_remain_failed": True}
                try:
                    restore_all(runtime, snapshot, profile["parent_state_sha256"])
                    recovery["parent_state_after_restore"] = runtime.state_digest()
                    recovery["routing_after_restore"] = routing_summary(before_routes, routing_snapshot(runtime))
                    recovery["fully_restored"] = (
                        recovery["parent_state_after_restore"] == profile["parent_state_sha256"]
                        and recovery["routing_after_restore"]["all_equal"])
                except Exception as error:
                    recovery["error"] = type(error).__name__+": "+str(error)
                    recovery["fully_restored"] = False
                result["recovery_after_failed_state_or_route_check"] = recovery
            result["model_counts"] = runtime.counter.copy()
        post = {}
        for name, base, mapping in (
            ("sources", study, manifest["source_sha256"]),
            ("inputs", study, manifest["input_sha256"]),
            ("candidate", args.candidate_dir, manifest["candidate_sha256"]),
            ("model_files", args.model_path, profile["model_files"])):
            try:
                post[name] = {"confirmed": True, "files": verify_files(base, mapping)}
            except Exception as error:
                post[name] = {"confirmed": False, "error": type(error).__name__+": "+str(error)}
        if "third_panel_provenance" in result:
            try:
                observed = file_sha(args.corpus)
                post["corpus"] = {"confirmed": observed == result["third_panel_provenance"]["corpus_sha256"],
                                  "sha256": observed}
            except Exception as error:
                post["corpus"] = {"confirmed": False, "error": type(error).__name__+": "+str(error)}
        result["post_execution_integrity"] = post
        checks["post_execution_file_bytes_unchanged"] = all(v["confirmed"] for v in post.values())
        checks["finalization_observations_completed"] = not finalization_errors
        if finalization_errors:
            result["finalization_errors"] = finalization_errors
        result["field_cost"] = timer.record()
        result["wall_seconds"] = time.monotonic()-start
        result["cpu_seconds"] = time.process_time()-cpu_start
        result["maximum_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["all_scientific_checks"] = bool(
            result["completed"] and result.get("checks") and all(result["checks"].values()))
        result["provider_postconditions_evaluated_by_this_runner"] = False
        write_new(out/"RESULTS.json", result)
        write_new(out/"COMPLETION.json", {k: result[k] for k in
            ("schema", "completed", "all_scientific_checks", "manifest_sha256")})
    print(json.dumps({"completed": result["completed"],
        "all_scientific_checks": result["all_scientific_checks"],
        "manifest_sha256": args.manifest_sha256}, allow_nan=False))
    return 1 if fatal is not None else 0


if __name__ == "__main__":
    raise SystemExit(main())
