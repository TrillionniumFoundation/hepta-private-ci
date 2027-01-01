"""One new native KL candidate compared with the fixed V3 patch, no refitting."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
import greedy_io
import greedy_loader_compat
import kl_io
import kl_metadata
from kl_io import ROWS, require, array_record, array_sha, identity, read_bound, write_json, fraction_record


def perform(args, result):
    source, out = Path(args.source).resolve(), Path(args.out)
    require(source/"science/run_kl_comparison.py" == Path(__file__).resolve(), "RUNNER_SOURCE_PATH")
    freeze = protocol = software = classes = None
    model = head = parent_head = evaluator = before_state = None
    bound_modules = [(greedy_io, "greedy_io.py"), (greedy_loader_compat, "greedy_loader_compat.py"),
                     (kl_io, "kl_io.py"), (kl_metadata, "kl_metadata.py")]
    module_before = {}
    result["parent_restore_attempted"] = 0
    result["parent_restore_completed"] = 0
    try:
        result["phase"] = "stdlib_metadata_admission"
        protocol, freeze, capsule, views, texts, software, assets = kl_metadata.load_contract(source, args.freeze_sha256, result)
        require(kl_metadata.typed_same(protocol["loader_compatibility"], greedy_loader_compat.POLICY), "FROZEN_LOADER_POLICY")
        module_before = greedy_io.source_module_bindings(source/"science", bound_modules)
        for name, sha in module_before.items():
            require(freeze["files"]["science/"+name]["sha256"] == sha, "IMPORTED_METADATA_MODULE_PIN")
        result["module_before"] = dict(module_before)
        result["phase"] = "numeric_import_and_version_gate"
        import numpy as np
        import torch
        from safetensors.torch import load_file
        from transformers import GPTNeoXForCausalLM, GPTNeoXConfig, GPTNeoXTokenizerFast
        import compressed_projection
        import kl_candidate
        import kl_metrics
        import kl_native
        bound_modules += [(compressed_projection, "compressed_projection.py"), (kl_candidate, "kl_candidate.py"),
                          (kl_metrics, "kl_metrics.py"), (kl_native, "kl_native.py")]
        module_before.update(greedy_io.source_module_bindings(source/"science", bound_modules[-4:]))
        result["module_before"] = dict(module_before)
        for name, sha in module_before.items():
            require(freeze["files"]["science/"+name]["sha256"] == sha, "IMPORTED_NUMERIC_MODULE_PIN")
        classes = (GPTNeoXForCausalLM, GPTNeoXTokenizerFast, GPTNeoXConfig)
        actual_software = greedy_io.software_identity(*classes)
        require(kl_metadata.typed_same(actual_software, software), "FROZEN_OFFICIAL_SOFTWARE_IDENTITY")
        result["software"] = actual_software
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        require(torch.get_num_threads() == torch.get_num_interop_threads() == 1, "ACTUAL_TORCH_THREADS")
        result["phase"] = "inline_tokenizer_before_model"
        require(all(v == 0 for v in result["load_counts"].values()) and result["forward_counts"]["attempted"] == 0,
                "TOKEN_STAGE_BEFORE_ANY_MODEL")
        new_inputs, token_record = kl_metadata.tokenize_new(args.cache, texts, capsule, assets,
                                                           GPTNeoXTokenizerFast, result, out)
        arrays = {}
        for name, shape, dtype in kl_metadata.LAYOUT:
            arrays[name] = np.frombuffer(views[name], dtype="<i8" if dtype == "int64" else "<f4").reshape(shape)
            require(array_record(arrays[name]) == {k:capsule["arrays"][name][k]
                    for k in ("shape", "dtype", "bytes", "sha256")}, "DECODED_CAPSULE_ARRAY_IDENTITY")
        result["capsule_arrays_decoded"] = len(arrays)
        result["old_npz_decodes_in_this_science"] = 0
        result["phase"] = "checkpoint_and_model_load"
        model_path = Path(args.cache)/"model.safetensors"
        result["checkpoint_file_identity_before"] = identity(read_bound(model_path, protocol["policy"]["checkpoint"], result["io"]))
        loads = result["load_counts"]
        loads["config_attempted"] += 1
        config = GPTNeoXConfig.from_dict(kl_io.strict_json(read_bound(Path(args.cache)/"config.json",
            {"bytes":698,"sha256":"f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17"}, result["io"])))
        loads["config_completed"] += 1
        require(not config.tie_word_embeddings and config.hidden_size == 128 and config.vocab_size == 50304,
                "OFFICIAL_CONFIG")
        config._attn_implementation = "eager"
        torch.manual_seed(0)
        loads["model_init_attempted"] += 1
        model = GPTNeoXForCausalLM(config)
        loads["model_init_completed"] += 1
        loads["model_to_f32_cpu_attempted"] += 1
        model = model.to(device="cpu", dtype=torch.float32)
        loads["model_to_f32_cpu_completed"] += 1
        loads["safetensors_load_attempted"] += 1
        checkpoint = load_file(str(model_path), device="cpu")
        loads["safetensors_load_completed"] += 1
        head_key, schema_head = greedy_loader_compat.load_checkpoint_strict(
            model, checkpoint, torch.Tensor, protocol["loader_compatibility"], out, result, loads)
        result["head_parameter_key"] = head_key
        del checkpoint
        model.eval()
        model.requires_grad_(False)
        head, embedding = model.get_output_embeddings(), model.get_input_embeddings()
        require(head is schema_head and getattr(head, "bias", None) is None and tuple(head.weight.shape) == (50304,128),
                "ACTUAL_HEAD_ROLE")
        require(head.weight.untyped_storage().data_ptr() != embedding.weight.untyped_storage().data_ptr(), "UNTIED_HEAD")
        require(all(p.dtype == torch.float32 and p.device.type == "cpu" for p in model.parameters()) and
                not any(m.training for m in model.modules()), "F32_CPU_EVAL_MODEL")
        parent_head = head.weight.detach().cpu().contiguous().numpy().copy()
        require(array_sha(parent_head) == protocol["policy"]["parent_head_sha256"], "FULL_PARENT_HEAD_SHA")
        require(np.array_equal(parent_head[list(ROWS)].view(np.uint32), arrays["parent_rows"].view(np.uint32)), "CAPSULE_ORIGINAL_HEAD_ROWS")
        def state(label):
            rec = {"label":label,"attempted":1,"completed":0}
            result["parameter_state_observations"].append(rec)
            value = kl_native.parameter_state(model)
            rec.update(completed=1, fields=len(value), raw_memory_bytes_hashed=sum(x["bytes"] for x in value.values()))
            return value
        before_state = state("parent_before_new_forwards")
        require(before_state == capsule["parent_parameter_state"], "COMPLETE_76_FIELD_PARENT_BINDING")
        result["parent_parameter_state"] = before_state
        result["phase"] = "construct_and_freeze_candidate_before_new32"
        result["construction"] = {}
        patch = kl_candidate.construct(arrays["target_hidden"], arrays["protect_hidden"], arrays["parent_rows"],
                                       capsule, trace=result["construction"])
        patch_record = kl_io.save_npz(out/"KL_PATCH.npz", patch, result["io"], "patch")
        result["new_patch"] = patch_record
        construction_record = write_json(out/"CONSTRUCTION.private.json", result["construction"], result["io"], 524288)
        manifest = {"schema":"pft.pythia-kl-patch.v1", "patch":patch_record,
                    "parent_head_sha256":protocol["policy"]["parent_head_sha256"],
                    "model_sha256":protocol["policy"]["checkpoint"]["sha256"],
                    "capsule_pin":protocol["inputs"]["data/CAPSULE.json"], "source_freeze_sha256":args.freeze_sha256,
                    "construction":construction_record, "new32_outputs_seen_at_freeze":0}
        result["new_patch_manifest"] = write_json(out/"KL_PATCH_MANIFEST.json", manifest, result["io"], 16384)
        result["new_patch_reloads_attempted"] += 1
        read_bound(out/"KL_PATCH.npz", {k:patch_record[k] for k in ("bytes","sha256")}, result["io"])
        with np.load(out/"KL_PATCH.npz", allow_pickle=False) as archive:
            require(set(archive.files) == {"row_ids","rows","original_rows"}, "NEW_PATCH_RELOAD_ROSTER")
            stored = {k:archive[k].copy() for k in archive.files}
        result["new_patch_reloads_completed"] += 1
        require({k:array_record(a) for k,a in stored.items()} == patch_record["arrays"] and
                np.array_equal(stored["original_rows"].view(np.uint32), arrays["parent_rows"].view(np.uint32)),
                "STORED_PATCH_FULL_IDENTITY")
        require(result["forward_counts"]["attempted"] == 0, "CANDIDATE_FROZEN_BEFORE_NEW32")
        result["candidate_fixed_before_any_new_prefix_output"] = True
        result["old_baseline_origin"] = {"patch_sha256":protocol["policy"]["old_patch_sha256"],
                                         "stored_rows":capsule["arrays"]["v3_rows"],
                                         "reconstruction_attempts":0}
        result["baseline_target_statistics"] = []
        for i,row in enumerate(capsule["target_prefixes"]):
            require(capsule["v3_teacher"][i]["outside_sha256"] == row["outside_sha256"], "BASELINE_OUTSIDE_CAPSULE_GATE")
            result["baseline_target_statistics"].append({"id":row["id"],"source":"original V3 cached teacher, no new call",
                "approximate_KL":kl_metrics.four_mass_kl(row, arrays["v3_teacher_edited"][i], result["measurement_work"], row["target_id"])})
        evaluator = kl_native.NativeEvaluator(model, torch, np, out, new_inputs["exact_forward_position_upper_bound"], result["io"])
        patch_index = torch.tensor(ROWS, dtype=torch.long, device="cpu")
        def install(rows, label):
            rec = {"label":label,"attempted":1,"completed":0}
            result["head_row_writes"].append(rec)
            require(rows.dtype == np.float32 and rows.shape == (3,128) and np.isfinite(rows).all(), "INSTALL_ROWS")
            with torch.no_grad():
                head.weight.index_copy_(0, patch_index, torch.from_numpy(rows.copy()))
            rec["completed"] = 1
            expected = parent_head.copy()
            expected[list(ROWS)] = rows
            observed = state(label)
            require(observed[head_key] == array_record(expected) and
                    all(observed[k] == v for k,v in before_state.items() if k != head_key), "ONLY_THREE_HEAD_ROWS_CHANGED")
            result.setdefault("parameter_state_after_installs", {})[label] = observed
            return observed
        result["phase"] = "parent_new32"
        parent_new, parent_summaries = [], []
        for row in new_inputs["prefixes"]:
            observed = evaluator.call(row["input_ids"], "parent_new32", row["id"])
            parent_new.append(observed)
            parent_summaries.append(kl_metrics.approximate_summary(observed["logits"], result["measurement_work"]))
        evaluator.flush("parent_new32")
        require(state("parent_after_new32") == before_state, "PARENT_FORWARD_CHANGED_STATE")
        result["new_parent_probability_summaries"] = parent_summaries
        result["phase"] = "v3_new32"
        installed_v3 = install(arrays["v3_rows"], "stored_v3_rows")
        require(installed_v3 == capsule["old_v3_parameter_state"], "ORIGINAL_V3_FULL_FIELD_STATE")
        result["v3_new32"] = []
        for i,row in enumerate(new_inputs["prefixes"]):
            observed = evaluator.call(row["input_ids"], "v3_new32", row["id"], expected_h=parent_new[i]["hidden"])
            metrics = kl_metrics.measured_retention(parent_new[i]["logits"], observed["logits"])
            metrics["approximate_KL"] = kl_metrics.four_mass_kl(parent_summaries[i], observed["logits"][list(ROWS)], result["measurement_work"])
            result["v3_new32"].append({"id":row["id"], "parent_call_id":parent_new[i]["call_id"],
                                       "call_id":observed["call_id"], **metrics})
        evaluator.flush("v3_new32")
        require(state("v3_after_new32") == installed_v3, "V3_FORWARD_CHANGED_STATE")
        result["phase"] = "kl_teacher"
        installed_kl = install(stored["rows"], "stored_kl_rows")
        result["kl_teacher"] = []
        for i,row in enumerate(capsule["target_prefixes"]):
            observed = evaluator.call(row["input_ids"], "kl_teacher", row["id"], row["target_id"], arrays["target_hidden"][i])
            changes = kl_metrics.cached_retention(row, arrays["target_native_edited"][i], observed["logits"])
            # Target changes are measured, never subjected to the protection threshold.
            changes["protection_gate_applies"] = False
            changes.pop("passed")
            result["kl_teacher"].append({"id":row["id"], "call_id":observed["call_id"],
                "native_margin":observed["record"]["metrics"], "target_logits_change":changes,
                "approximate_KL":kl_metrics.four_mass_kl(row, observed["logits"][list(ROWS)], result["measurement_work"], row["target_id"])})
        evaluator.flush("kl_teacher")
        result["phase"] = "kl_protect"
        result["kl_protect"] = []
        for i,row in enumerate(capsule["protected_prefixes"]):
            observed = evaluator.call(row["input_ids"], "kl_protect", row["id"], expected_h=arrays["protect_hidden"][i])
            result["kl_protect"].append({"id":row["id"], "call_id":observed["call_id"],
                **kl_metrics.cached_retention(row, arrays["protect_native_edited"][i], observed["logits"])})
        evaluator.flush("kl_protect")
        result["phase"] = "kl_free"
        result["kl_free"] = []
        cached_h = {tuple(r["input_ids"]):arrays["target_hidden"][i] for i,r in enumerate(capsule["target_prefixes"])}
        for row in capsule["targets"]:
            def predict(ids, step, wanted):
                return evaluator.call(ids, "kl_free", row["id"]+"_step_"+str(step), wanted, cached_h.get(tuple(ids)))
            decoded = kl_native.greedy_decode(predict, row["prompt_ids"], row["target_ids"], 0)
            result["kl_free"].append({"id":row["id"], **decoded})
        evaluator.flush("kl_free")
        result["phase"] = "kl_new32"
        result["kl_new32"] = []
        for i,row in enumerate(new_inputs["prefixes"]):
            observed = evaluator.call(row["input_ids"], "kl_new32", row["id"], expected_h=parent_new[i]["hidden"])
            metrics = kl_metrics.measured_retention(parent_new[i]["logits"], observed["logits"])
            metrics["approximate_KL"] = kl_metrics.four_mass_kl(parent_summaries[i], observed["logits"][list(ROWS)], result["measurement_work"])
            result["kl_new32"].append({"id":row["id"], "parent_call_id":parent_new[i]["call_id"],
                                       "call_id":observed["call_id"], **metrics})
        evaluator.flush("kl_new32")
        require(state("kl_after_all_stages") == installed_kl, "KL_FORWARD_CHANGED_STATE")
        expected_counts = dict(kl_native.STAGE_CAPS)
        expected_counts["kl_free"] = sum(x["forward_calls"] for x in result["kl_free"])
        require(all(evaluator.stage_counts[stage][key] == number for stage,number in expected_counts.items()
                    for key in ("attempted","returned","invocations","validated")), "ALL_PLANNED_STAGE_CALLS")
        require(evaluator.positions == sum(len(r["input_ids"]) for r in evaluator.records) and
                evaluator.attempted == sum(expected_counts.values()), "TOTAL_CALL_POSITION_COVERAGE")
        result["scientific_gates"] = {
            "teacher_native_margin":all(x["native_margin"]["margin_at_least_one"] for x in result["kl_teacher"]),
            "original_32_protection":all(x["passed"] for x in result["kl_protect"]),
            "free_exact_four_sequences_including_eos":all(x["exact_sequence_including_eos"] and
                x["stopped_on_eos"] and all(s["margin_at_least_one"] for s in x["steps"]) for x in result["kl_free"]),
            "new32_used_for_fit":False}
        result["finite_target_and_fitted_protection_passed"] = all(result["scientific_gates"][k] for k in
            ("teacher_native_margin", "original_32_protection", "free_exact_four_sequences_including_eos"))
        result["new32_comparison"] = {"v3_threshold_count":sum(x["passed"] for x in result["v3_new32"]),
            "kl_threshold_count":sum(x["passed"] for x in result["kl_new32"]), "count":32,
            "is_candidate_acceptance_gate":False, "adaptive_selection":False,
            "general_knowledge_or_iid_claim":False}
        result["old_v3_update_squared_source"] = capsule["v3_update_norm_from_prior_independent_audit"]
        result["all_new_model_stages_completed"] = True
        result["phase"] = "complete_before_cleanup"
    finally:
        if evaluator is not None:
            try:
                evaluator.close()
            except Exception as error:
                result["cleanup_errors"].append({"phase":"native_capture_cleanup", "type":type(error).__name__, "message":str(error)})
            result["forward_counts"] = evaluator.counts()
            result["forward_records"] = evaluator.records
            result["native_stage_artifacts"] = evaluator.artifacts
            result["native_cleanup_details"] = evaluator.cleanup_errors
        if head is not None and parent_head is not None:
            result["parent_restore_attempted"] += 1
            try:
                with torch.no_grad():
                    head.weight.copy_(torch.from_numpy(parent_head))
                result["parent_restore_completed"] += 1
                restored = kl_native.parameter_state(model)
                result["restored_parent_parameter_state"] = restored
                result["parent_restored_bitwise"] = before_state is not None and restored == before_state
                require(result["parent_restored_bitwise"], "COMPLETE_PARENT_RESTORATION")
            except Exception as error:
                result["cleanup_errors"].append({"phase":"parent_restore", "type":type(error).__name__, "message":str(error)})
        if freeze is not None:
            try:
                result["source_after"] = kl_metadata.verify_source(source, freeze, result["io"])
                require(result["source_after"] == result["source_before"], "SOURCE_OR_CAPSULE_CHANGED")
                raw = (source/"SOURCE_FREEZE.json").read_bytes()
                require(identity(raw)["sha256"] == args.freeze_sha256, "SOURCE_FREEZE_CHANGED")
                module_after = greedy_io.source_module_bindings(source/"science", bound_modules)
                result["module_after"] = module_after
                require(module_after == module_before, "IMPORTED_MODULE_CHANGED")
                if classes is not None:
                    require(kl_metadata.typed_same(greedy_io.software_identity(*classes), software), "SOFTWARE_CHANGED_AFTER")
            except Exception as error:
                result["cleanup_errors"].append({"phase":"source_software_after", "type":type(error).__name__, "message":str(error)})
        if protocol is not None and result.get("checkpoint_file_identity_before") is not None:
            try:
                result["checkpoint_file_identity_after"] = identity(read_bound(Path(args.cache)/"model.safetensors",
                    protocol["policy"]["checkpoint"], result["io"]))
            except Exception as error:
                result["cleanup_errors"].append({"phase":"checkpoint_after", "type":type(error).__name__, "message":str(error)})
        if result.get("new_patch"):
            try:
                pin = {k:result["new_patch"][k] for k in ("bytes","sha256")}
                read_bound(out/"KL_PATCH.npz", pin, result["io"])
                result["new_patch_unchanged_after"] = True
            except Exception as error:
                result["new_patch_unchanged_after"] = False
                result["cleanup_errors"].append({"phase":"new_patch_after", "type":type(error).__name__, "message":str(error)})


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "cache", "out", "freeze-sha256"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {"schema":"pft.pythia-kl-comparison-result.v1", "phase":"entry", "completed":False,
        "all_new_model_stages_completed":False, "finite_target_and_fitted_protection_passed":False,
        "source_freeze_sha256":args.freeze_sha256, "io":{}, "cleanup_errors":[],
        "io_count_scope":"instrumented reads/writes and event writes only; library-internal I/O and final output inventory reads are outside these counters",
        "load_counts":{name:0 for name in ("config_attempted","config_completed","model_init_attempted",
            "model_init_completed","model_to_f32_cpu_attempted","model_to_f32_cpu_completed",
            "safetensors_load_attempted","safetensors_load_completed","strict_state_load_attempted","strict_state_load_completed")},
        "tokenizer_counts":{name:0 for name in ("init_attempted","init_returned","init_validated",
            "encode_attempted","encode_returned","encode_validated","decode_attempted","decode_returned","decode_validated")},
        "forward_counts":{"attempted":0,"model_invocations":0,"returned_before_validation":0,"validated":0,
                          "processed_token_positions":0},
        "measurement_work":{}, "parameter_state_observations":[], "head_row_writes":[],
        "new_patch_reloads_attempted":0, "new_patch_reloads_completed":0,
        "model_optimizer_or_backprop_calls":0, "old_parent_or_v3_teacher_protect_free_calls_repeated":0,
        "original_npz_decodes":0,
        "scope":"one fixed parent, one stored KL patch and unchanged V3 patch; 32 new synthetic comparison prefixes only",
        "quality_admission":"GENERAL_KNOWLEDGE_NOT_EVALUATED", "new32_results_used_for_refit":False,
        "automatic_retry":False}
    try:
        perform(args, result)
        require(result["all_new_model_stages_completed"] and not result["cleanup_errors"] and
                result.get("parent_restored_bitwise") is True, "COMPLETE_RESULT_AFTER_CLEANUP")
        result["completed"] = True
    except Exception as error:
        result["failure"] = {"type":type(error).__name__, "detail":"EXCEPTION.private.json or explicit stderr fallback record"}
        greedy_loader_compat.record_exception(error, out, result)
    result["status"] = ("completed_passed" if result["completed"] and result["finite_target_and_fitted_protection_passed"]
        else "completed_with_failed_scientific_gates" if result["completed"] else "execution_failed")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result["cost"] = {"wall_seconds_from_main":time.perf_counter()-started,
                      "cpu_user_seconds":usage.ru_utime,"cpu_system_seconds":usage.ru_stime,
                      "peak_rss_kib":usage.ru_maxrss,
                      "scope":"nested in complete owned science child; not additive to outer wait4"}
    result_record = write_json(out/"RESULTS.json", result, result["io"], 1024**2)
    files = []
    for path in sorted(out.iterdir()):
        if path.is_file():
            raw = path.read_bytes()
            files.append({"path":path.name, **identity(raw)})
    write_json(out/"OUTPUT_MANIFEST.json", {"schema":"pft.pythia-kl-outputs.v1", "files":files,
        "completed":result["completed"], "scientific_gates_passed":result["finite_target_and_fitted_protection_passed"],
        "source_freeze_sha256":args.freeze_sha256}, result["io"], 65536)
    print(json.dumps({"status":result["status"], "completed":result["completed"],
                      "forward_counts":result["forward_counts"], "result":result_record}, sort_keys=True))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
