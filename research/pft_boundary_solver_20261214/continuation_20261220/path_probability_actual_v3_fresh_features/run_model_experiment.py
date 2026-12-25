"""One fresh-feature whole-path probability-floor development case, with F32 readback.

The root controller publishes SOURCE_FREEZE.json before calling this file.
This runner neither schedules another case nor retries a rejected proposal.
"""
import argparse
from contextlib import contextmanager
import datetime
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import struct
import sys
import time

import registration


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def check_source_commit(value):
    if re.fullmatch(r"[0-9a-f]{40}", value) is None:
        raise ValueError("the controller must supply the published 40-hex source commit")
    return value


def preflight(source, model):
    """Hash all bound bytes without loading an array archive or model object."""
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    freeze = json.loads((source / "SOURCE_FREEZE.json").read_text())
    freeze_sha = registration.digest(source / "SOURCE_FREEZE.json")
    registration.validate_freeze(source, model, freeze, protocol)
    if freeze["input_files"].get(protocol["input_archive"]) != protocol["input_archive_sha256"]:
        raise ValueError("input archive is not the previously registered archive")
    return protocol, freeze, freeze_sha


def json_safe(value):
    """Keep diagnostic nonfinite numbers explicit instead of dropping a report."""
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if hasattr(value, "tolist"):
        return json_safe(value.tolist())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float": repr(value)}
    return value


@contextmanager
def timed_stage(phases, name):
    if name in phases:
        raise ValueError("a stage may not be silently replayed: " + name)
    entry = {"completed": False}
    phases[name] = entry
    started, cpu_started = time.monotonic(), time.process_time()
    try:
        yield entry
        entry["completed"] = True
    finally:
        entry.update(seconds=time.monotonic() - started,
                     process_cpu_seconds=time.process_time() - cpu_started)


def read_npz(path, np):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in archive.files}


def check_array(value, shape, dtype, name, np):
    if value.shape != tuple(shape) or value.dtype != np.dtype(dtype) or not np.isfinite(value).all():
        raise ValueError("registered array shape/dtype/finiteness differs: " + name)


def read_registered_inputs(source, protocol, item, freeze, np, helpers):
    selection = json.loads((source / protocol["input_selection"]).read_text())
    if selection["cases"] != protocol["cases"]:
        raise ValueError("case selection differs from the original registration")
    inputs = read_npz(source / protocol["input_archive"], np)
    for name, spec in selection["arrays"].items():
        if name not in inputs:
            raise ValueError("registered input array is missing: " + name)
        check_array(inputs[name], spec["shape"], spec["dtype"], name, np)
        if helpers.array_digest(inputs[name]) != spec["sha256"]:
            raise ValueError("registered array bytes differ: " + name)
    prompt, targets = inputs[item["prompt_key"]], inputs[item["target_key"]]
    if targets.tolist() != item["target_tokens"] or targets[-1] != protocol["eos_token"]:
        raise ValueError("registered target sequence or terminal EOS differs")
    if prompt.shape != (item["prompt_length"],) or len(targets) != item["target_length"]:
        raise ValueError("registered prompt or target length differs")
    if any(np.any(value < 0) or np.any(value >= protocol["vocabulary"])
           for value in inputs.values()):
        raise ValueError("an input token is outside the registered vocabulary")
    paths = registration.case_paths(item["id"])
    margin = read_npz(source / paths["margin_candidate"], np)
    archived = read_npz(source / paths["archived_exact_candidate"], np)
    writable = np.asarray(item["writable_tokens"], dtype=np.int64)
    if not np.array_equal(writable, np.unique(targets)):
        raise ValueError("writable rows differ from sorted unique target IDs")
    width, rows = protocol["hidden_width"], protocol["protection"]["rows"]
    for label, candidate in [("margin", margin), ("archived_exact_q", archived)]:
        if not np.array_equal(candidate["targets"], targets) or not np.array_equal(candidate["writable"], writable):
            raise ValueError(label + " candidate targets or writable identities differ")
        check_array(candidate["parent_rows"], (len(writable), width), "float32", label + "/parent_rows", np)
        check_array(candidate["installed_rows"], (len(writable), width), "float32", label + "/installed_rows", np)
        check_array(candidate["update"], (width, len(writable)), "float64", label + "/update", np)
        for key, shape in [("hidden", (len(targets), width)), ("protection_hidden", (rows, width))]:
            value = candidate[key]
            if value.shape != shape or value.dtype not in (np.dtype("float32"), np.dtype("float64")) or not np.isfinite(value).all():
                raise ValueError(label + "/" + key + " dimensions or finite float dtype differ")
        expected = (candidate["parent_rows"].astype(np.float64) + candidate["update"].T).astype(np.float32)
        if not np.array_equal(expected.view(np.uint32), candidate["installed_rows"].view(np.uint32)):
            raise ValueError(label + " archived installation does not match its recorded proposal")
    margin_results = json.loads((source / "../output_margin/actual_run_v1/RESULTS.json").read_text())
    margin_receipt = json.loads((source / "../output_margin/actual_run_v1/EXECUTION_RECEIPT.json").read_text())
    old_results = json.loads((source / paths["archived_exact_results"]).read_text())
    old_receipt = json.loads((source / paths["archived_exact_receipt"]).read_text())
    old_arm = json.loads((source / paths["archived_exact_arm"]).read_text())
    for label, result, receipt in [("margin", margin_results, margin_receipt), ("archived_exact_q", old_results, old_receipt)]:
        if not all(result.get(key) is True for key in ("complete", "final_parent_restored", "sources_unchanged")):
            raise ValueError(label + " archive lacks a complete, restored, source-bound terminal result")
        if receipt.get("returncode") != 0 or receipt.get("timed_out") is not False:
            raise ValueError(label + " archive lacks a successful process receipt")
        check_source_commit(receipt["source_commit"])
        records = [record for record in result["cases"] if record["id"] == item["id"]]
        if len(records) != 1 or records[0]["target_tokens"] != item["target_tokens"] or records[0]["writable_tokens"] != item["writable_tokens"]:
            raise ValueError(label + " terminal case identity differs")
        method = "margin_qp" if label == "margin" else "exact_logodds_minimum_energy"
        arms = [arm for arm in records[0]["arms"] if arm["method"] == method]
        if len(arms) != 1 or arms[0].get("evaluated") is not True or arms[0].get("parent_restored") is not True:
            raise ValueError(label + " selected archive arm is not evaluated and restored")
        if label == "archived_exact_q" and arms[0] != old_arm:
            raise ValueError("archived exact arm differs between its standalone and terminal records")
    previous_freeze = protocol["frozen_dependency_sha256"]["../probability_resume_v2/SOURCE_FREEZE.json"]
    if old_results["source_freeze_sha256"] != previous_freeze or old_receipt["source_freeze_sha256"] != previous_freeze:
        raise ValueError("archived exact-q provenance differs from its frozen source")
    parent_state = old_results["parent_state_sha256"]
    if parent_state != margin_results["parent_state_sha256"] or re.fullmatch(r"[0-9a-f]{64}", parent_state) is None:
        raise ValueError("archived complete parent-state identities disagree")
    metadata = {"npz_archives_read": 3, "selected_case": item["id"],
                "archive_sha256": freeze["input_files"][protocol["input_archive"]],
                "candidate_sources": {key: {"path": path, "sha256": freeze["input_files"][path]}
                                      for key, path in paths.items()},
                "inherited_parent_state_sha256": parent_state,
                "margin_source_commit": margin_receipt["source_commit"],
                "archived_exact_source_commit": old_receipt["source_commit"],
                "previous_model_outcomes_are_not_reused_as_new_results": True,
                "archived_failed_protection_or_probability_is_not_an_exclusion_rule": True}
    return inputs, margin, archived, writable, metadata


def read_parent_head(model_path, protocol, np, details=None):
    """Read the hashed checkpoint head and exactly promote it to parent F32."""
    with (model_path / "model.safetensors").open("rb") as stream:
        size_bytes = stream.read(8)
        if len(size_bytes) != 8:
            raise ValueError("truncated safetensors header")
        header_size = struct.unpack("<Q", size_bytes)[0]
        if header_size > 16 * 1024 * 1024:
            raise ValueError("unexpected safetensors header size")
        header = json.loads(stream.read(header_size))
        spec = header["embed_out.weight"]
        shape = [protocol["vocabulary"], protocol["hidden_width"]]
        start, end = spec["data_offsets"]
        storage = {"F16": ("<f2", 2), "F32": ("<f4", 4)}.get(spec["dtype"])
        if storage is None or spec["shape"] != shape or end - start != math.prod(shape) * storage[1] or start < 0:
            raise ValueError("pinned parent output-head tensor shape or dtype differs")
        stream.seek(8 + header_size + start)
        data = stream.read(end - start)
        if len(data) != end - start:
            raise ValueError("truncated parent output head")
    # Every finite F16 value is exactly representable in F32, matching the
    # registered from_pretrained(torch_dtype=torch.float32) checkpoint promotion.
    head = np.frombuffer(data, dtype=storage[0]).reshape(shape).astype(np.float32)
    if details is not None:
        details.update(checkpoint_head_storage_dtype=spec["dtype"], checkpoint_head_bytes_read=len(data),
                       F32_parent_head_bytes=head.nbytes, checkpoint_promotion="exact_F16_or_F32_to_F32")
    if head.dtype != np.float32 or not np.isfinite(head).all():
        raise ValueError("finite native F32 parent head required")
    return head


def protection_passed(measured, protocol):
    gate = protocol["protection"]
    return bool(measured["rows"] == gate["rows"] and measured["max_logit_drift"] <= gate["max_logit_drift"]
                and measured["max_abs_nll_change"] <= gate["max_abs_nll_change"]
                and measured["top1_changes"] == gate["top1_changes"])


def output_bytes(output):
    return sum(path.stat().st_size for path in output.rglob("*") if path.is_file())


def save_npz(output, name, arrays, np, limit):
    path = output / name
    # Reserve space for JSON results and numerical traces; never delete evidence.
    if output_bytes(output) + sum(value.nbytes for value in arrays.values()) + 2 * 1024 * 1024 > limit:
        raise ValueError("the registered output budget cannot hold the planned evidence")
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": name, "bytes": path.stat().st_size, "sha256": registration.digest(path),
            "arrays": {key: {"shape": list(value.shape), "dtype": str(value.dtype)} for key, value in arrays.items()}}


def run_actual_arm(runtime, parent_head, update, data, modules, protocol, output, results, progress):
    """Always restore every named parameter/buffer, including failed evaluations."""
    np, helpers, inherited, metrics = modules
    inputs, margin, writable, item, snapshot, parent_state = data
    phases, arm = results["phases"], results["arm"]
    prompt, targets = inputs[item["prompt_key"]], inputs[item["target_key"]]
    def observed(name, call):
        progress(name + ":start")
        value = helpers.stage_call(runtime, phases, name, call)
        progress(name + ":complete")
        return value
    try:
        parent_h, parent_logits = observed("parent_teacher", lambda: runtime.teacher(prompt, targets))
        parent_p, parent_protected = observed("parent_protection", lambda: runtime.panel(inputs["protection_contexts"]))
        _, parent_observation = observed("parent_observation", lambda: runtime.panel(inputs["holdout_contexts"]))
        with timed_stage(phases, "parent_feature_and_state_checks"):
            arm["design_to_fresh_parent_features"] = {
                "teacher_max_abs_difference": float(np.max(np.abs(margin["hidden"].astype(np.float64) - parent_h))),
                "protection_max_abs_difference": float(np.max(np.abs(margin["protection_hidden"].astype(np.float64) - parent_p))),
                "teacher_exact_equal": bool(np.array_equal(margin["hidden"], parent_h)),
                "protection_exact_equal": bool(np.array_equal(margin["protection_hidden"], parent_p)),
                "design_was_not_refit": True}
            if not (arm["design_to_fresh_parent_features"]["teacher_exact_equal"] and
                    arm["design_to_fresh_parent_features"]["protection_exact_equal"]):
                raise ValueError("fresh design features differ from independent parent features; no refit")
            if runtime.state_digest() != parent_state:
                raise ValueError("fresh parent observations changed a named parameter or buffer")
            readonly_before = helpers.readonly_model_digest(runtime.model)
            helpers.verify_head_words(runtime, parent_head)
        with timed_stage(phases, "f32_installation_and_full_head_readback"):
            parent_rows, installed, expected_head = helpers.installation_arrays(parent_head, writable, update)
            arm["installation_started"] = True
            with runtime.torch.no_grad():
                runtime.model.embed_out.weight.index_copy_(0, runtime.torch.from_numpy(writable.copy()),
                                                          runtime.torch.from_numpy(installed))
            arm["installed_full_head_sha256_before_observations"] = helpers.verify_head_words(runtime, expected_head)
            if helpers.readonly_model_digest(runtime.model) != readonly_before:
                raise ValueError("a non-head parameter or buffer changed during installation")
            stored_delta = installed.astype(np.float64) - parent_rows.astype(np.float64)
            arm.update(installed_increment_energy=float(np.sum(stored_delta * stored_delta) / 2),
                       installation_error_frobenius=float(np.linalg.norm(stored_delta - update.T)))
        candidate_h, candidate_logits = observed("candidate_teacher", lambda: runtime.teacher(prompt, targets))
        with timed_stage(phases, "candidate_teacher_complete_vocabulary_metrics"):
            if not np.array_equal(candidate_h, parent_h):
                raise ValueError("candidate true-prefix features differ from fresh parent features")
            arm["candidate_teacher_features_exactly_equal_fresh_parent"] = True
            arm["teacher"] = helpers.path_metrics(candidate_logits, targets, protocol["rho"], inherited.full_log_probabilities)
            arm["teacher_parent_comparison"] = metrics.panel_metrics(parent_logits, candidate_logits, targets)
        arm["greedy"] = observed("candidate_greedy", lambda: runtime.greedy(prompt, targets, protocol["eos_token"]))
        candidate_p, candidate_protected = observed("candidate_protection", lambda: runtime.panel(inputs["protection_contexts"]))
        _, candidate_observation = observed("candidate_observation", lambda: runtime.panel(inputs["holdout_contexts"]))
        with timed_stage(phases, "candidate_panel_complete_vocabulary_metrics"):
            if not np.array_equal(candidate_p, parent_p):
                raise ValueError("candidate protection features differ from fresh parent features")
            arm["protection"] = metrics.panel_metrics(parent_protected, candidate_protected, inputs["protection_labels"])
            arm["observation"] = metrics.panel_metrics(parent_observation, candidate_observation, inputs["holdout_labels"])
            arm["observation"].update(used_for_fit=False, used_for_selection=False, acceptance_threshold=None,
                                      panel="old exposed holdout_contexts/labels")
            arm["protection_passed"] = protection_passed(arm["protection"], protocol)
            arm["strict_path_floor_passed"] = arm["teacher"]["strict_path_floor_passed"]
            arm["strict_joint_actual_gates_passed"] = bool(arm["strict_path_floor_passed"] and arm["protection_passed"]
                                                          and arm["greedy"]["exact_sequence_including_eos"])
        with timed_stage(phases, "post_observation_full_head_and_readonly_seals"):
            arm["installed_full_head_sha256_after_observations"] = helpers.verify_head_words(runtime, expected_head)
            if helpers.readonly_model_digest(runtime.model) != readonly_before:
                raise ValueError("a non-head named parameter or buffer changed during observations")
            arm["non_head_parameters_and_all_buffers_unchanged"] = True
        with timed_stage(phases, "save_actual_evidence"):
            arrays = {"update": update, "parent_rows": parent_rows, "installed_rows": installed,
                      "hidden": margin["hidden"], "protection_hidden": margin["protection_hidden"],
                      "targets": targets, "writable": writable, "fresh_parent_teacher_hidden": parent_h,
                      "candidate_teacher_hidden": candidate_h, "parent_teacher_logits": parent_logits,
                      "candidate_teacher_logits": candidate_logits, "parent_protection_logits": parent_protected,
                      "candidate_protection_logits": candidate_protected}
            arm["evidence"] = save_npz(output, item["id"] + "_path_probability_candidate.npz", arrays, np,
                                       protocol["resource_limit"]["new_output_bytes"])
            arm["observation_raw_logits_saved"] = False
            arm["observation_evidence_scope"] = "per-row metrics and complete-logit hash; no offline re-forward claim"
        arm["evaluated"] = True
    except BaseException as error:
        arm["evaluation_error"] = repr(error)
        raise
    finally:
        # The outer controller retains the hard 1200-second limit during cleanup.
        signal.setitimer(signal.ITIMER_REAL, 0)
        try:
            with timed_stage(phases, "arm_complete_state_restoration"):
                arm["parent_restored"] = helpers.restore_all(runtime, snapshot, parent_state)
                arm["restored_full_head_sha256"] = helpers.verify_head_words(runtime, parent_head)
            progress("arm_complete_state_restored")
        except BaseException as error:
            arm["parent_restored"] = False
            arm["restoration_error"] = repr(error)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--case-id", choices=registration.CASE_IDS, required=True)
    parser.add_argument("--source-commit", required=True, type=check_source_commit)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    if not args.check_only and args.output is None:
        parser.error("--output is required for execution")
    source, args.model = Path(__file__).resolve().parent, args.model.resolve()
    start, cpu_start, started_utc = time.monotonic(), time.process_time(), utc_now()
    protocol, freeze, freeze_sha = preflight(source, args.model)
    if args.check_only:
        print(json.dumps({"registered_bytes_verified": True, "source_freeze_sha256": freeze_sha,
                          "source_commit": args.source_commit, "actual_npz_reads": 0, "actual_model_runs": 0,
                          "publication_verification_is_the_root_controllers_responsibility": True}), flush=True)
        return 0
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    for key, value in protocol["environment_overrides"].items():
        os.environ[key] = value
    results = {"schema": "pft.path-probability-actual-results.v1", "protocol": protocol["id"],
               "source_commit": args.source_commit, "source_freeze_sha256": freeze_sha,
               "started_utc": started_utc, "case_id": args.case_id, "complete": False,
               "scientific_success": False, "phases": {}, "integrity_errors": [],
               "source_input_model_initial_hash_seconds": time.monotonic() - start,
               "arm": {"method": protocol["new_actual_arms_per_case"][0], "evaluated": False,
                       "installation_started": False, "parent_restored": None},
               "new_reverse_ad_calls": 0, "physical_owner_jobs": 0, "hia_native_executions": 0,
               "cloud_jobs": 0, "model_counts": {"backbone_calls": 0, "head_calls": 0, "prompts": 0, "input_tokens": 0},
               "scope": protocol["scope"], "no_probability_buffer_retry_or_posthoc_refit": True,
               "low_level_blas_operations_are_not_instrumented": True}
    registration.write_json(args.output / "STARTED.json", {"protocol": protocol["id"], "case_id": args.case_id,
                            "source_commit": args.source_commit, "source_freeze_sha256": freeze_sha, "started_utc": started_utc})
    runtime = snapshot = parent_state = parent_head = helpers = np = limits = np_errors = None
    failure = None
    def progress(stage):
        event = {"stage": stage, "wall_seconds": time.monotonic() - start, "case_id": args.case_id,
                 "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 "model_counts": runtime.counter.copy() if runtime is not None else results["model_counts"]}
        with (args.output / "EVENTS.jsonl").open("a") as stream:
            stream.write(json.dumps(event, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    def soft_stop(signum, frame):
        signal.setitimer(signal.ITIMER_REAL, 0)
        raise TimeoutError("registered soft stop; complete-state restoration is now required")
    previous_alarm = signal.signal(signal.SIGALRM, soft_stop)
    signal.setitimer(signal.ITIMER_REAL, max(.001, protocol["resource_limit"]["soft_stop_seconds"] - (time.monotonic() - start)))
    try:
        progress("registered_inputs_and_sources_verified_before_numerical_imports")
        phases = results["phases"]
        with timed_stage(phases, "numerical_imports_and_environment"):
            import numpy as np
            import scipy
            from threadpoolctl import threadpool_limits, threadpool_info
            versions = {"numpy": np.__version__, "scipy": scipy.__version__,
                        "torch": importlib.metadata.version("torch"), "transformers": importlib.metadata.version("transformers")}
            for name, actual in versions.items():
                if actual != protocol["runtime"][name]:
                    raise ValueError("registered runtime version differs: " + name + "=" + actual)
            limits = threadpool_limits(limits=protocol["runtime"]["blas_threads"])
            np_errors = np.seterr(over="raise", invalid="raise", divide="raise")
            helpers = registration.load_bound_module("path_actual_helpers", source, "runner_helpers.py", freeze)
            inherited = registration.load_bound_module("path_actual_inherited_runtime", source, "../probability_resume_v2/run_model_experiment.py", freeze)
            metrics = registration.load_bound_module("path_actual_bounded_metrics", source, "../probability_resume_v2/bounded_metrics.py", freeze)
            kernel = registration.load_bound_module("path_actual_probability_kernel", source, "../probability_resume_v2/probability_boundary.py", freeze)
            registration.load_bound_module("newton_cg_refinement", source, "../path_probability_floor/v2/newton_cg_refinement.py", freeze)
            floor = registration.load_bound_module("path_actual_floor", source, "../path_probability_floor/v2/path_probability_floor.py", freeze)
            results["environment"] = {**versions, "python": sys.version, "environment_overrides": protocol["environment_overrides"],
                                      "threadpools_after_limit": threadpool_info(), "device": "cpu", "attention": "eager", "use_cache": False}
        item = next(value for value in protocol["cases"] if value["id"] == args.case_id)
        with timed_stage(phases, "registered_feature_archive_reads") as costs:
            inputs, margin, archived, writable, provenance = read_registered_inputs(source, protocol, item, freeze, np, helpers)
            results["input_provenance"] = provenance
            costs["npz_archives_read"] = provenance["npz_archives_read"]
        with timed_stage(phases, "parent_head_tensor_read_and_archived_parent_checks") as costs:
            parent_head = read_parent_head(args.model, protocol, np, details=costs)
            for label, candidate in [("margin", margin), ("archived_exact_q", archived)]:
                if not np.array_equal(parent_head[writable].view(np.uint32), candidate["parent_rows"].view(np.uint32)):
                    raise ValueError(label + " candidate parent rows differ from the pinned complete head")
            results["parent_full_head_sha256"] = helpers.array_digest(parent_head)
            costs["checkpoint_head_tensor_reads"] = 1
        with timed_stage(phases, "model_loading_and_complete_state_seals"):
            import torch
            import transformers
            from transformers import GPTNeoXForCausalLM
            if torch.__version__ != protocol["runtime"]["torch"] or transformers.__version__ != protocol["runtime"]["transformers"]:
                raise ValueError("imported model-library versions differ")
            torch.set_num_threads(protocol["runtime"]["torch_threads"])
            torch.set_num_interop_threads(protocol["runtime"]["interop_threads"])
            torch.use_deterministic_algorithms(True)
            model = GPTNeoXForCausalLM.from_pretrained(str(args.model), local_files_only=True, use_safetensors=True,
                torch_dtype=torch.float32, attn_implementation="eager").eval()
            model.requires_grad_(False)
            runtime = inherited.ActualModel(model, np, torch, start + protocol["resource_limit"]["soft_stop_seconds"])
            parent_state = runtime.state_digest()
            snapshot = helpers.snapshot_all(model)
            results["arm"]["restoration_required"] = True
            if parent_state != provenance["inherited_parent_state_sha256"]:
                raise ValueError("fresh complete parent state differs from inherited identity")
            if model.config.tie_word_embeddings or model.embed_out.weight.data_ptr() == model.gpt_neox.embed_in.weight.data_ptr():
                raise ValueError("the registered model requires an untied output head")
            if model.config.eos_token_id != protocol["eos_token"] or model.embed_out.bias is not None:
                raise ValueError("registered EOS or output-head bias differs")
            helpers.verify_head_words(runtime, parent_head)
            results.update(parent_state_sha256=parent_state, parameter_count=sum(value.numel() for value in model.parameters()),
                           snapshot_parameter_and_buffer_count=len(snapshot))
            results["environment"].update(torch_threads=torch.get_num_threads(), interop_threads=torch.get_num_interop_threads(),
                                           threadpools_after_model_load=threadpool_info())
            results["environment"]["precision_diagnostics"] = {
                "default_dtype": str(torch.get_default_dtype()),
                "float32_matmul_precision": torch.get_float32_matmul_precision(),
                "deterministic_algorithms_enabled": torch.are_deterministic_algorithms_enabled(),
                "mkldnn_enabled": bool(torch.backends.mkldnn.enabled),
                "precision_settings_changed_for_this_development": False}
            results["arm"]["restoration_required"] = True
        progress("model_loaded_and_complete_parent_state_sealed")
        targets = inputs[item["target_key"]]
        progress("design_parent_teacher:start")
        design_h, design_parent_logits = helpers.stage_call(runtime, phases, "design_parent_teacher",
            lambda: runtime.teacher(inputs[item["prompt_key"]], targets))
        progress("design_parent_teacher:complete")
        progress("design_parent_protection:start")
        design_p, design_protection_logits = helpers.stage_call(runtime, phases, "design_parent_protection",
            lambda: runtime.panel(inputs["protection_contexts"]))
        progress("design_parent_protection:complete")
        with timed_stage(phases, "fresh_design_feature_binding_and_archive_comparison"):
            check_array(design_h, (len(targets), protocol["hidden_width"]), "float32", "current_parent_H", np)
            check_array(design_p, (protocol["protection"]["rows"], protocol["hidden_width"]), "float32", "current_parent_P", np)
            if runtime.state_digest() != parent_state:
                raise ValueError("fresh design observations changed the sealed parent state")
            helpers.verify_head_words(runtime, parent_head)
            results["archived_design_to_current_parent_features"] = {
                "teacher_max_abs_difference": float(np.max(np.abs(margin["hidden"].astype(np.float64) - design_h))),
                "protection_max_abs_difference": float(np.max(np.abs(margin["protection_hidden"].astype(np.float64) - design_p))),
                "teacher_exact_equal": bool(np.array_equal(margin["hidden"], design_h)),
                "protection_exact_equal": bool(np.array_equal(margin["protection_hidden"], design_p)),
                "archived_features_used_for_fitting": False,
                "feature_source": "current sealed parent before any proposal or observation panel"}
            design_margin = dict(margin)
            design_margin["hidden"] = design_h.astype(np.float64)
            design_margin["protection_hidden"] = design_p.copy()
            results["design_parent_forward_logits"] = {
                "teacher_sha256": helpers.array_digest(design_parent_logits),
                "protection_sha256": helpers.array_digest(design_protection_logits),
                "used_for_objective": False,
                "objective_logits_rule": "F64 current H times the complete pinned parent F32 head promoted to F64"}
            del design_h, design_p, design_parent_logits, design_protection_logits
        with timed_stage(phases, "save_fresh_design_features"):
            results["design_feature_evidence"] = save_npz(args.output, "FRESH_DESIGN_FEATURES.npz",
                {"hidden": design_margin["hidden"], "protection_hidden": design_margin["protection_hidden"],
                 "targets": targets, "writable": writable}, np, protocol["resource_limit"]["new_output_bytes"])
        hidden = design_margin["hidden"].astype(np.float64)
        protection = design_margin["protection_hidden"].astype(np.float64)
        targets = inputs[item["target_key"]]
        with timed_stage(phases, "F64_full_parent_head_design_product") as costs:
            logits = hidden @ parent_head.astype(np.float64).T
            costs.update(full_head_F64_design_products=1, output_rows=len(targets), vocabulary=protocol["vocabulary"])
            results["design"] = {"hidden_sha256": helpers.array_digest(hidden), "protection_sha256": helpers.array_digest(protection),
                                  "logits_sha256": helpers.array_digest(logits), "metric": "identity", "rho": protocol["rho"],
                                  "archived_features_refit": False, "archived_features_used_for_fitting": False,
                                  "feature_source": "current sealed parent before numerical solve",
                                  "fresh_features_acquired_before_solve": True}
        with timed_stage(phases, "same_problem_exact_q_reference"):
            exact_update, exact_boundary, exact_report = helpers.same_problem_exact_q(hidden, protection, logits, targets,
                writable, protocol["rho"], kernel, inherited.full_log_probabilities)
            results["same_problem_exact_q"] = json_safe(exact_report)
        with timed_stage(phases, "archived_exact_q_reference_checks"):
            old_report = helpers.assess_design_update(hidden, protection, logits, targets, writable, archived["update"],
                                                      protocol["rho"], inherited.full_log_probabilities)
            old_report.update(actual_model_evaluated=False, same_new_H_P_Z_S_rho_and_identity_Q=True,
                              old_design_hidden_max_abs_difference=float(np.max(np.abs(hidden - archived["hidden"]))),
                              old_design_protection_max_abs_difference=float(np.max(np.abs(protection - archived["protection_hidden"]))),
                              inherited_model_success_flags_not_used=True)
            results["archived_exact_q"] = old_report
        progress("floor_solve:start")
        with timed_stage(phases, "floor_solve_and_inner_evaluations") as costs:
            update, report = floor.solve_probability_floor(hidden, logits, targets, writable, protection=protection,
                                                          metric=None, rho=protocol["rho"], **protocol["solver_options"])
            costs["solver_counts"] = report["counts"]
        registration.write_json(args.output / "FLOOR_SOLVER.json", json_safe(report))
        results["floor_solver"] = {"path": "FLOOR_SOLVER.json", "sha256": registration.digest(args.output / "FLOOR_SOLVER.json"),
                                   "accepted": report["accepted"], "status": report["status"], "counts": report["counts"]}
        progress("floor_solve:complete")
        with timed_stage(phases, "save_numerical_references"):
            reference_arrays = {"same_problem_exact_q_update": exact_update, "same_problem_exact_q_boundary": exact_boundary,
                                "archived_exact_q_update": archived["update"], "targets": targets, "writable": writable}
            if update is not None:
                reference_arrays["floor_update"] = update
            results["reference_evidence"] = save_npz(args.output, "NUMERICAL_REFERENCES.npz", reference_arrays, np,
                                                       protocol["resource_limit"]["new_output_bytes"])
        if update is None:
            if report["accepted"]:
                raise ValueError("solver accepted without returning an update")
            results["arm"].update(rejection="frozen_floor_solver_rejected_no_installation_or_retry", restoration_required=True)
            results["final_parent_restored"] = None
        else:
            if not report["accepted"]:
                raise ValueError("solver returned an update while rejecting it")
            with timed_stage(phases, "floor_original_coordinate_complete_vocabulary_check"):
                results["floor_design_check"] = helpers.assess_design_update(hidden, protection, logits, targets, writable,
                    update, protocol["rho"], inherited.full_log_probabilities)
                results["arm"]["proposal_energy"] = float(np.sum(update * update) / 2)
                if not results["floor_design_check"]["strict_probability_and_numerical_protection_feasible"]:
                    results["arm"]["rejection"] = "independent_original_coordinate_floor_check_failed_no_installation"
                    raise ValueError("accepted numerical proposal failed independent full-vocabulary primal consistency check")
            # Both numerical references are now complete. Neither is installed.
            del logits, archived, exact_update, exact_boundary
            run_actual_arm(runtime, parent_head, update, (inputs, design_margin, writable, item, snapshot, parent_state),
                           (np, helpers, inherited, metrics), protocol, args.output, results, progress)
        results["complete"] = True
    except BaseException as error:
        failure = error
        results["error"] = repr(error)
        results["complete"] = False
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if runtime is not None:
            results["model_counts"] = runtime.counter.copy()
            try:
                with timed_stage(results["phases"], "outer_complete_state_restoration"):
                    if snapshot is None or parent_state is None:
                        raise ValueError("complete parent snapshot was not available")
                    results["final_parent_restored"] = helpers.restore_all(runtime, snapshot, parent_state)
                    results["final_full_head_sha256"] = helpers.verify_head_words(runtime, parent_head)
                    if not results["arm"].get("installation_started") and results["arm"].get("parent_restored") is None:
                        results["arm"]["parent_restored"] = results["final_parent_restored"]
                        results["arm"]["restoration_scope"] = "outer_finally_without_candidate_installation"
            except BaseException as error:
                results["final_parent_restored"] = False
                results["integrity_errors"].append("outer complete restoration: " + repr(error))
        with timed_stage(results["phases"], "final_source_input_model_hashes"):
            if helpers is not None:
                helpers.final_integrity(results, source, args.model, freeze, freeze_sha, registration.digest)
            else:
                try:
                    preflight(source, args.model)
                    if registration.digest(source / "SOURCE_FREEZE.json") != freeze_sha:
                        raise ValueError("source freeze changed")
                    results.update(source_freeze_unchanged=True, sources_unchanged=True, inputs_unchanged=True, model_files_unchanged=True)
                except BaseException as error:
                    results["integrity_errors"].append("final preflight: " + repr(error))
        if results["arm"].get("restoration_required") and results["arm"].get("parent_restored") is not True:
            results["integrity_errors"].append("arm complete-state restoration was not verified")
        results.update(wall_seconds=time.monotonic() - start, process_cpu_seconds=time.process_time() - cpu_start,
                       max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, finished_utc=utc_now())
        results["whole_process_budget_passed"] = results["wall_seconds"] <= protocol["resource_limit"]["whole_process_seconds"]
        if not results["whole_process_budget_passed"]:
            results["integrity_errors"].append("registered whole-process budget exceeded")
        if results["integrity_errors"] or failure is not None:
            results["complete"] = False
        results["scientific_success"] = bool(results["complete"] and results["arm"].get("strict_joint_actual_gates_passed")
                                             and results.get("final_parent_restored") is True)
        # The wrapper independently counts logs, its receipt and all output files.
        results = json_safe(results)
        results["output_size_within_budget"] = output_bytes(args.output) + len(json.dumps(results, allow_nan=False).encode()) + 131072 <= protocol["resource_limit"]["new_output_bytes"]
        if not results["output_size_within_budget"]:
            results["complete"] = results["scientific_success"] = False
            results["integrity_errors"].append("registered output budget exceeded")
        try:
            registration.write_json(args.output / "RESULTS.json", results)
        finally:
            if limits is not None:
                limits.restore_original_limits()
            if np_errors is not None:
                np.seterr(**np_errors)
            signal.signal(signal.SIGALRM, previous_alarm)
    print(json.dumps({"case_id": args.case_id, "complete": results["complete"], "scientific_success": results["scientific_success"],
                      "strict_path_probability": results["arm"].get("teacher", {}).get("teacher_path_probability"),
                      "output": str(args.output)}), flush=True)
    return 0 if results["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
