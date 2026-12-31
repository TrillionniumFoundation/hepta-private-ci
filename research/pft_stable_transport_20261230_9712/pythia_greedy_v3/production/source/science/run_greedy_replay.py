"""One stored protected head patch and full official GPTNeoX greedy replays."""
import argparse
import json
import os
from pathlib import Path
import resource
import time
import greedy_io
import greedy_loader_compat
from greedy_io import (sha, read_bound, verify_roster, write_json, array_sha, array_record,
                       file_record, software_identity, append_event, sanitized_error, source_module_bindings)

SOURCE_NAMES = ("run_greedy_replay.py", "prepare_public_inputs.py", "greedy_core.py", "greedy_io.py", "greedy_lineage.py", "greedy_loader_compat.py")
STAGES = ("parent_target", "parent_protect", "parent_free",
          "candidate_teacher", "candidate_protect", "candidate_free")


def parameter_state(model):
    return {name: array_record(value.detach().cpu().contiguous().numpy())
            for name, value in model.state_dict().items()}


def save_npz(path, arrays):
    import numpy as np
    with Path(path).open("xb") as stream:
        np.savez(stream, **arrays)
    if Path(path).stat().st_size >= 32 * 1024**2:
        raise ValueError("output_file_exceeds_32_MiB")
    return file_record(path)


class NativeEvaluator:
    def __init__(self, model, torch, np, out, forward_cap, position_cap, edited_ids):
        self.model, self.torch, self.np, self.out = model, torch, np, out
        self.forward_cap, self.position_cap = forward_cap, position_cap
        self.edited_ids = edited_ids
        self.attempted = self.completed = self.positions = 0
        self.model_invocations = self.validated = 0
        self.stage_counts = {s: {"attempted": 0, "completed": 0, "model_invocations": 0, "validated": 0} for s in STAGES}
        self.pending = {s: [] for s in STAGES}
        self.artifacts, self.records = {}, []
        self.hook_values = []
        def capture(module, args):
            value = args[0]
            if value.ndim != 3 or value.shape[0] != 1 or value.shape[2] != 128 or value.dtype != torch.float32:
                raise ValueError("actual_head_input_contract")
            self.hook_values.append(value[0, -1].detach().cpu().contiguous().numpy().copy())
        self.hook = model.get_output_embeddings().register_forward_pre_hook(capture)

    def call(self, ids, stage, label, target, expected_h=None):
        from greedy_core import logits_metrics
        np, torch = self.np, self.torch
        if stage not in STAGES or not ids or len(ids) > 64 or any(type(i) is not int or not 0 <= i < 50304 for i in ids):
            raise ValueError("native_input_contract")
        if self.attempted + 1 > self.forward_cap or self.positions + len(ids) > self.position_cap:
            raise ValueError("predeclared_forward_or_position_cap")
        self.attempted += 1; self.positions += len(ids)
        self.stage_counts[stage]["attempted"] += 1
        record = {"call_id": self.attempted, "stage": stage, "label": label,
                  "input_ids": ids, "input_length": len(ids), "completed": False,
                  "model_invocation_attempted": False, "validated": False}
        append_event(self.out / "FORWARD_EVENTS.jsonl", {**record, "event": "started"})
        self.hook_values = []
        try:
            x = torch.tensor([ids], dtype=torch.long, device="cpu")
            with torch.inference_mode():
                mask = torch.ones_like(x)
                positions = torch.arange(len(ids), device="cpu").unsqueeze(0)
                self.model_invocations += 1
                self.stage_counts[stage]["model_invocations"] += 1
                record["model_invocation_attempted"] = True
                output = self.model(input_ids=x, attention_mask=mask,
                                    position_ids=positions,
                                    use_cache=False, return_dict=True)
            self.completed += 1
            self.stage_counts[stage]["completed"] += 1
            record["completed"] = True
            if len(self.hook_values) != 1 or output.logits.dtype != torch.float32 or tuple(output.logits.shape) != (1, len(ids), 50304):
                raise ValueError("native_output_or_hook_contract")
            record["nonnull_cache_fields"] = {k: getattr(output, k, None) is not None
                                                for k in ("past_key_values", "cache")}
            if any(record["nonnull_cache_fields"].values()):
                raise ValueError("unexpected_native_cache")
            h = self.hook_values[0]
            logits = output.logits[0, -1].detach().cpu().contiguous().numpy().copy()
            finite = bool(np.isfinite(h).all() and np.isfinite(logits).all())
            record.update(finite=finite, hidden_sha256=array_sha(h), logits_sha256=array_sha(logits),
                          expected_hidden_compared=expected_h is not None,
                          hidden_bitwise_equal=None if expected_h is None else bool(np.array_equal(h.view(np.uint32), expected_h.view(np.uint32))))
            self.pending[stage].append((record["call_id"], h, logits))
            if not finite:
                raise ValueError("nonfinite_native_output")
            if target is not None:
                record["metrics"] = logits_metrics(logits, target, self.edited_ids)
            record["validated"] = True
            self.validated += 1
            self.stage_counts[stage]["validated"] += 1
            self.records.append(record)
            append_event(self.out / "FORWARD_EVENTS.jsonl", {**record, "event": "returned"})
            return {"call_id": record["call_id"], "hidden": h, "logits": logits, "record": record}
        except Exception as error:
            record["failure"] = sanitized_error(error)
            if not any(x["call_id"] == record["call_id"] for x in self.records):
                self.records.append(record)
            append_event(self.out / "FORWARD_EVENTS.jsonl", {**record, "event": "failed"})
            raise

    def flush(self, stage):
        if stage in self.artifacts or not self.pending[stage]:
            return
        np, rows = self.np, self.pending[stage]
        arrays = {"call_ids": np.array([r[0] for r in rows], dtype=np.int64),
                  "hidden": np.stack([r[1] for r in rows]), "logits": np.stack([r[2] for r in rows])}
        self.artifacts[stage] = {**save_npz(self.out / (stage.upper() + ".npz"), arrays),
                                 "arrays": {k: array_record(v) for k, v in arrays.items()}}
        self.pending[stage] = []

    def close(self):
        errors = []
        try:
            self.hook.remove()
        except Exception as error:
            errors.append({"step": "remove_hook", **sanitized_error(error)})
        for stage in STAGES:
            try:
                self.flush(stage)
            except Exception as error:
                errors.append({"step": "flush_" + stage, **sanitized_error(error)})
        self.cleanup_details = errors
        if errors:
            raise ValueError("native_evaluator_cleanup_failed")


def validate_inputs(inputs, protocol):
    target, protect = inputs["targets"], inputs["protected_prefixes"]
    eos = inputs["eos_id"]
    if len(target) != 4 or len(protect) != 32 or type(eos) is not int:
        raise ValueError("input_count_or_eos")
    expected = []
    for row in target:
        p, y = row["prompt_ids"], row["target_ids"]
        if not p or not y or y[-1] != eos or eos in p + y[:-1] or row["K"] != len(y):
            raise ValueError("input_target_sequence_contract")
        for step, token in enumerate(y):
            expected.append({"id": row["id"] + "_step_" + str(step), "sequence_id": row["id"],
                             "step": step, "input_ids": p + y[:step], "target_id": token})
    if expected != inputs["target_prefixes"] or len(expected) != inputs["N"] or not 1 <= len(expected) <= 32:
        raise ValueError("input_target_prefix_binding")
    all_prefixes = [r["input_ids"] for r in expected + protect]
    if any(not ids or len(ids) > 64 or any(type(t) is not int or not 0 <= t < 50304 for t in ids) for ids in all_prefixes):
        raise ValueError("input_prefix_token_contract")
    if len({tuple(p) for p in all_prefixes}) != len(all_prefixes):
        raise ValueError("input_prefix_overlap")
    if any(eos in row["input_ids"] for row in protect):
        raise ValueError("protected_prefix_contains_eos")
    ids = sorted({r["target_id"] for r in expected})
    positions = 4 * sum(r["K"] * len(r["prompt_ids"]) + r["K"] * (r["K"] - 1) // 2 for r in target)
    positions += 2 * sum(len(r["input_ids"]) for r in protect)
    if ids != inputs["edited_token_ids"] or protocol["N"] != len(expected) or protocol["max_complete_model_forward_attempts"] != 4 * len(expected) + 64 or protocol["max_processed_token_positions"] != positions:
        raise ValueError("input_count_cap_or_edited_ids_binding")
    return target, expected, protect


def perform(args, result):
    loads = result.setdefault("load_counts", {
        "config_attempted": 0, "config_completed": 0,
        "model_init_attempted": 0, "model_init_completed": 0,
        "model_to_f32_cpu_attempted": 0, "model_to_f32_cpu_completed": 0,
        "safetensors_load_attempted": 0, "safetensors_load_completed": 0,
        "strict_state_load_attempted": 0, "strict_state_load_completed": 0})
    if Path(greedy_io.__file__).resolve() != Path(__file__).with_name("greedy_io.py").resolve():
        raise ValueError("executing_module_outside_sealed_source")
    import prepare_public_inputs
    import greedy_lineage
    from greedy_lineage import verify_preflight_lineage
    bound_modules = [(greedy_io, "greedy_io.py"),
                     (prepare_public_inputs, "prepare_public_inputs.py"), (greedy_lineage, "greedy_lineage.py"),
                     (greedy_loader_compat, "greedy_loader_compat.py")]
    module_before = source_module_bindings(Path(__file__).parent, bound_modules)
    from prepare_public_inputs import MODEL, REVISION, RAW_SHA, MODEL_SHA
    source = read_bound(args.source_manifest, args.source_sha256)
    source_before = verify_roster(Path(__file__).parent, source, SOURCE_NAMES)
    protocol = read_bound(args.protocol, args.protocol_sha256)
    if protocol["source_manifest_sha256"] != args.source_sha256 or protocol["model_repository"] != MODEL or protocol["model_revision"] != REVISION or protocol["model_sha256"] != MODEL_SHA or protocol["raw_sha256"] != RAW_SHA:
        raise ValueError("protocol_source_or_model_identity")
    fixed = {"candidate_count": 1, "storage_dtype": "float32", "construct_margin": "1.0002",
             "native_margin": "1", "protection_logit_difference": "1/5000", "radius_constraint": None,
             "device": "cpu", "attention_implementation": "eager", "use_cache": False,
             "threads": 1, "batch_size": 1, "sampling": False, "logit_processors": False}
    if any(protocol.get(k) != v for k, v in fixed.items()):
        raise ValueError("fixed_scientific_protocol_changed")
    inputs = read_bound(args.prepared / "INPUTS.json", protocol["inputs_sha256"])
    software = read_bound(args.prepared / "SOFTWARE_LOCK.json", protocol["software_lock_sha256"])
    assets = read_bound(args.assets_manifest, protocol["assets_manifest_sha256"])
    result["tokenization_lineage"] = verify_preflight_lineage(args.prepared, protocol, inputs, software, assets)
    model_assets = read_bound(args.model_assets_manifest, protocol["model_load_assets_manifest_sha256"])
    if model_assets["model_repository"] != MODEL or model_assets["model_revision"] != REVISION or [r["path"] for r in model_assets["files"]] != ["config.json"]:
        raise ValueError("model_load_asset_roster")
    if model_assets["files"] != [r for r in assets["files"] if r["path"] == "config.json"]:
        raise ValueError("model_config_changed_from_original_assets")
    asset_before = verify_roster(args.cache, model_assets, ("config.json",), allow_symlink=False)
    target, prefix_rows, protect_rows = validate_inputs(inputs, protocol)
    if inputs["assets_manifest_sha256"] != protocol["assets_manifest_sha256"] or inputs["raw_sha256"] != RAW_SHA:
        raise ValueError("prepared_inputs_identity")
    import greedy_core
    bound_modules.append((greedy_core, "greedy_core.py"))
    module_before.update(source_module_bindings(
        Path(__file__).parent, [(greedy_core, "greedy_core.py")]))
    import numpy as np
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.set_float32_matmul_precision("highest")
    from transformers import GPTNeoXConfig, GPTNeoXForCausalLM, GPTNeoXTokenizerFast
    from safetensors.torch import load_file
    from greedy_core import construct_patch, verify_patch, greedy_decode, protection_metrics
    actual_software = software_identity(GPTNeoXForCausalLM, GPTNeoXTokenizerFast, GPTNeoXConfig)
    if actual_software != software:
        raise ValueError("software_or_official_model_source_changed")
    result["software"] = actual_software
    result["executing_module_bindings"] = module_before
    result["phase"] = "load_public_checkpoint"
    model_path = args.cache / "model.safetensors"
    result["checkpoint_access_attempted"] = True
    if model_path.stat().st_size != protocol["model_bytes"]:
        raise ValueError("checkpoint_identity")
    model_digest = sha(model_path)
    result["checkpoint_weights_read"] = True
    if model_digest != MODEL_SHA:
        raise ValueError("checkpoint_identity")
    loads["config_attempted"] += 1
    config = GPTNeoXConfig.from_dict(json.loads((args.cache / "config.json").read_text()))
    loads["config_completed"] += 1
    if config.tie_word_embeddings or config.hidden_size != 128 or config.vocab_size != 50304:
        raise ValueError("official_model_config_contract")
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
    head_parameter_key, schema_head = greedy_loader_compat.load_checkpoint_strict(
        model, checkpoint, torch.Tensor, protocol["loader_compatibility"], args.out, result, loads)
    result["output_head_parameter_key"] = head_parameter_key
    del checkpoint
    model.eval()
    model.requires_grad_(False)
    head, embedding = model.get_output_embeddings(), model.get_input_embeddings()
    if head is not schema_head or getattr(head, "bias", None) is not None or tuple(head.weight.shape) != (50304, 128):
        raise ValueError("official_output_head_contract")
    if head.weight.untyped_storage().data_ptr() == embedding.weight.untyped_storage().data_ptr():
        raise ValueError("tied_embedding_storage")
    if any(p.dtype != torch.float32 or p.device.type != "cpu" for p in model.parameters()) or any(m.training for m in model.modules()):
        raise ValueError("model_f32_cpu_eval_contract")
    parent_head = head.weight.detach().cpu().contiguous().numpy().copy()
    if array_sha(parent_head) != protocol["parent_f32_head_sha256"]:
        raise ValueError("loaded_parent_head_identity")
    before_state = parameter_state(model)
    result["parent_parameter_state"] = before_state
    result["native_settings"] = {"attention": model.config._attn_implementation,
                                 "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
                                 "cache": False, "batch": 1, "untied_storage": True,
                                 "deterministic_algorithms": torch.are_deterministic_algorithms_enabled()}
    if model.config._attn_implementation != "eager" or config.eos_token_id != inputs["eos_id"] or protocol["eos_id"] != inputs["eos_id"]:
        raise ValueError("attention_or_eos_binding")
    ev = NativeEvaluator(model, torch, np, args.out, protocol["max_complete_model_forward_attempts"],
                         protocol["max_processed_token_positions"], inputs["edited_token_ids"])
    applied, stored, patch_index = False, None, None
    counts = {"protection_svd_calls": 0, "target_svd_calls": 0, "f64_full_vocab_reference_batches": 0}
    result["construction_counts"] = counts
    result["parent_free"], result["candidate_free"] = [], []
    result["protection_comparisons"], result["cleanup_errors"] = [], []
    target_h, protected = {}, []
    try:
        result["phase"] = "parent_capture"
        for row in prefix_rows:
            observation = ev.call(row["input_ids"], "parent_target", row["id"], row["target_id"])
            target_h[tuple(row["input_ids"])] = observation["hidden"]
        ev.flush("parent_target")
        for row in protect_rows:
            protected.append(ev.call(row["input_ids"], "parent_protect", row["id"], None))
        ev.flush("parent_protect")
        result["phase"] = "parent_free_greedy"
        for row in target:
            def predict(ids, step, wanted, row=row):
                return ev.call(ids, "parent_free", row["id"] + "_step_" + str(step), wanted, target_h.get(tuple(ids)))
            result["parent_free"].append({"id": row["id"], **greedy_decode(predict, row["prompt_ids"], row["target_ids"], inputs["eos_id"])})
        ev.flush("parent_free")
        if parameter_state(model) != before_state:
            raise ValueError("parent_forward_changed_persistent_parameters")
        result["phase"] = "construct_and_store"
        result["construction_attempts"] = 1
        h = np.stack([target_h[tuple(r["input_ids"])] for r in prefix_rows])
        p = np.stack([r["hidden"] for r in protected])
        patch, details = construct_patch(h, p, parent_head, [r["target_id"] for r in prefix_rows], counts)
        result["construction"] = details
        patch_path = args.out / "CANDIDATE_PATCH.npz"
        patch_file = save_npz(patch_path, patch)
        patch_manifest = {"schema": "hepta.public_greedy_replay.patch.v1",
                          "model_sha256": MODEL_SHA, "parent_head_sha256": array_sha(parent_head),
                          "protocol_sha256": args.protocol_sha256, "source_manifest_sha256": args.source_sha256,
                          "file": patch_file, "arrays": {k: array_record(v) for k, v in patch.items()}}
        manifest_path = args.out / "CANDIDATE_MANIFEST.json"
        write_json(manifest_path, patch_manifest)
        result["candidate_manifest_sha256"] = sha(manifest_path)
        if not details["stored_finite"]:
            raise ValueError("stored_candidate_nonfinite")
        reloaded_manifest = read_bound(manifest_path, result["candidate_manifest_sha256"])
        if sha(patch_path) != reloaded_manifest["file"]["sha256"]:
            raise ValueError("stored_patch_file_changed")
        with np.load(patch_path, allow_pickle=False) as archive:
            stored = {k: archive[k].copy() for k in archive.files}
        expected_head = verify_patch(stored, reloaded_manifest, parent_head)
        if stored["row_ids"].tolist() != inputs["edited_token_ids"]:
            raise ValueError("stored_patch_wrong_token_rows")
        result["reconstructed_candidate_head_sha256"] = array_sha(expected_head)
        patch_index = torch.tensor(stored["row_ids"], dtype=torch.long, device="cpu")
        applied = True
        with torch.inference_mode():
            head.weight.index_copy_(0, patch_index, torch.from_numpy(stored["rows"]))
        expected_state = dict(before_state)
        expected_state[head_parameter_key] = array_record(expected_head)
        result["after_patch_parameter_state"] = parameter_state(model)
        result["all_fields_match_expected_after_patch"] = result["after_patch_parameter_state"] == expected_state
        if not result["all_fields_match_expected_after_patch"]:
            raise ValueError("native_patch_or_other_field_binding")
        result["phase"] = "candidate_teacher_forced"
        for row in prefix_rows:
            ev.call(row["input_ids"], "candidate_teacher", row["id"], row["target_id"], target_h[tuple(row["input_ids"])])
        ev.flush("candidate_teacher")
        result["phase"] = "candidate_protection"
        for row, old in zip(protect_rows, protected):
            current = ev.call(row["input_ids"], "candidate_protect", row["id"], None, old["hidden"])
            result["protection_comparisons"].append({"id": row["id"], **protection_metrics(old["logits"], current["logits"])})
        ev.flush("candidate_protect")
        result["phase"] = "candidate_free_greedy"
        for row in target:
            def predict(ids, step, wanted, row=row):
                return ev.call(ids, "candidate_free", row["id"] + "_step_" + str(step), wanted, target_h.get(tuple(ids)))
            result["candidate_free"].append({"id": row["id"], **greedy_decode(predict, row["prompt_ids"], row["target_ids"], inputs["eos_id"])})
        ev.flush("candidate_free")
        result["candidate_parameters_unchanged_during_replay"] = parameter_state(model) == expected_state
        teacher = [r for r in ev.records if r["stage"] == "candidate_teacher"]
        result["native_teacher_all_margin_gates"] = len(teacher) == protocol["N"] and all(r["metrics"]["margin_at_least_one"] for r in teacher)
        result["all_compressed_full_margin_checks_agree"] = all(r.get("metrics", {}).get("compressed_margin_exactly_matches", True) for r in ev.records)
        result["all_compared_hidden_bitwise_equal"] = all(r.get("hidden_bitwise_equal") is not False for r in ev.records)
        result["parent_exact_sequences"] = sum(r["exact_sequence_including_eos"] for r in result["parent_free"])
        result["candidate_exact_sequences"] = sum(r["exact_sequence_including_eos"] for r in result["candidate_free"])
        result["protected_prefixes_passed"] = sum(r["passed"] for r in result["protection_comparisons"])
        result["candidate_patch_unchanged_after_replay"] = sha(patch_path) == patch_file["sha256"] and sha(manifest_path) == result["candidate_manifest_sha256"]
        result["science_phases_completed"] = True
    except Exception as error:
        result["science_failure"] = sanitized_error(error)
        raise
    finally:
        try:
            if applied:
                with torch.inference_mode():
                    head.weight.index_copy_(0, patch_index, torch.from_numpy(stored["original_rows"]))
            result["restored_parent_parameter_state"] = parameter_state(model)
            result["parent_restored_bitwise"] = result["restored_parent_parameter_state"] == before_state
        except Exception as error:
            result["cleanup_errors"].append({"step": "restore_parent", **sanitized_error(error)})
        try:
            ev.close()
            result["hook_removed_and_partial_artifacts_saved"] = True
        except Exception as error:
            result["cleanup_errors"].append({"step": "remove_hook_and_flush", **sanitized_error(error)})
            result["evaluator_cleanup_details"] = getattr(ev, "cleanup_details", [])
        result["forward_counts"] = {"attempted": ev.attempted, "completed": ev.completed,
                                     "model_invocation_attempted": ev.model_invocations,
                                     "returned_before_validation": ev.completed, "validated": ev.validated,
                                    "processed_token_positions": ev.positions, "by_stage": ev.stage_counts}
        result["forward_records"] = ev.records
        result["native_stage_artifacts"] = ev.artifacts
        try:
            result["source_and_assets_unchanged"] = (source_before == verify_roster(Path(__file__).parent, source, SOURCE_NAMES)
                and asset_before == verify_roster(args.cache, model_assets, ("config.json",), allow_symlink=False)
                and sha(args.model_assets_manifest) == protocol["model_load_assets_manifest_sha256"]
                and result["tokenization_lineage"] == verify_preflight_lineage(args.prepared, protocol, inputs, software, assets)
                and sha(args.protocol) == args.protocol_sha256 and sha(args.source_manifest) == args.source_sha256
                and sha(args.prepared / "INPUTS.json") == protocol["inputs_sha256"]
                and sha(args.prepared / "SOFTWARE_LOCK.json") == protocol["software_lock_sha256"]
                and sha(args.assets_manifest) == protocol["assets_manifest_sha256"] and sha(model_path) == MODEL_SHA
                and module_before == source_module_bindings(Path(__file__).parent, bound_modules)
                and software_identity(GPTNeoXForCausalLM, GPTNeoXTokenizerFast, GPTNeoXConfig) == actual_software)
        except Exception as error:
            result["cleanup_errors"].append({"step": "final_identities", **sanitized_error(error)})
    if result["cleanup_errors"] or not result.get("parent_restored_bitwise") or not result.get("source_and_assets_unchanged"):
        raise ValueError("cleanup_or_final_identity_failed")
    result["finite_protected_greedy_replay_passed"] = (result["native_teacher_all_margin_gates"]
        and result["candidate_exact_sequences"] == 4 and result["protected_prefixes_passed"] == 32
        and result["all_compared_hidden_bitwise_equal"] and result["all_compressed_full_margin_checks_agree"]
        and result["candidate_parameters_unchanged_during_replay"] and result["candidate_patch_unchanged_after_replay"])


def main():
    parser = argparse.ArgumentParser()
    for key in ("cache", "prepared", "assets-manifest", "model-assets-manifest", "source-manifest", "protocol", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--source-sha256", required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    started = time.perf_counter()
    result = {"schema": "hepta.public_greedy_replay.result.v1", "completed": False,
              "finite_protected_greedy_replay_passed": False, "phase": "identity",
              "protocol_sha256": args.protocol_sha256, "source_manifest_sha256": args.source_sha256,
              "checkpoint_weights_read": False, "checkpoint_access_attempted": False,
              "construction_attempts": 0, "optimizer_updates": 0, "autograd_calls": 0,
              "production_writes": 0, "independent_holdout_reads": 0,
              "quality_admission": "NOT_EVALUATED",
              "forward_counts": {"attempted": 0, "completed": 0, "processed_token_positions": 0,
                                  "model_invocation_attempted": 0, "returned_before_validation": 0, "validated": 0,
                                 "by_stage": {s: {"attempted": 0, "completed": 0, "model_invocations": 0, "validated": 0} for s in STAGES}},
              "scope": "Four public synthetic sequences and 32 fitted protected prefixes only."}
    try:
        perform(args, result)
        result["completed"] = True
    except Exception as error:
        result["failure"] = sanitized_error(error)
        greedy_loader_compat.record_exception(error, args.out, result)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result["status"] = ("completed_passed" if result["finite_protected_greedy_replay_passed"] else
                        "completed_with_failed_scientific_gates" if result["completed"] else "execution_failed")
    result["cost"] = {"wall_seconds_from_main_including_scientific_imports": time.perf_counter() - started,
                      "cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
                      "peak_rss_kib": usage.ru_maxrss}
    write_json(args.out / "RESULTS.json", result)
    files = [file_record(p) for p in sorted(args.out.iterdir()) if p.is_file()]
    write_json(args.out / "OUTPUT_MANIFEST.json",
               {"schema": "hepta.public_greedy_replay.outputs.v1", "files": files,
                "completed": result["completed"], "scientific_gates_passed": result["finite_protected_greedy_replay_passed"]})
    print(json.dumps({"status": result["status"], "counts": result["forward_counts"],
                      "result_sha256": sha(args.out / "RESULTS.json"),
                      "manifest_sha256": sha(args.out / "OUTPUT_MANIFEST.json")}, sort_keys=True))
    # A completed negative experiment remains a completed execution; its gates stay false.
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
