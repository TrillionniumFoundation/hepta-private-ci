#!/usr/bin/env python3
"""Freeze source/data for one diagnostic run. Does not import the target runtime."""
from pathlib import Path
import ast
import base64
import copy
import difflib
import hashlib
import json
import os
import zipfile

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "wsp_E3_B_recovered_v89"
KEY = "wsp601614-e3-capital-eight-subsets-20261220-d8"
ORDER = ("worker_common.py", "public_support.py", "scoring.py", "candidate_words.py",
         "candidate_binding.py", "validation_worker.py")
MASKS = [format(i, "03b") for i in range(8)]
BOUNDS = {"forwards": 1248, "rows": 30288, "input_slots": 245022,
          "mask_slots": 1068408, "hashes": 18}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                       separators=(",", ":")) + "\n").encode()


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def put(name, raw):
    with (ROOT / name).open("xb") as stream:
        os.chmod(ROOT / name, 0o600)
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def main():
    original_raw = (BASE / "CONFIG_B_ACTUAL_BOUND_RECOVERED.json").read_bytes()
    assert identity(original_raw) == {"bytes": 103061,
        "sha256": "630db9db947045a2f857b06460d7db922f0854216ee0a0374b5643fc6c8bafb4"}
    old = json.loads(original_raw)
    archive = (BASE / "recovered/artifacts/SOURCE_EVIDENCE.zip").read_bytes()
    assert identity(archive) == {"bytes": 198270,
        "sha256": "ddf7df9cacaa525539b81182483b83cfe110f96f221cb8761c88d211452d774c"}
    with zipfile.ZipFile(BASE / "recovered/artifacts/SOURCE_EVIDENCE.zip") as z:
        originals = {name: z.read("source/" + name) for name in ORDER}
        for name, pin in old["worker_sources"].items(): assert identity(originals[name]) == pin
        for name, item in old["inputs"].items():
            raw = base64.b64decode(item["base64"], validate=True)
            assert identity(raw) == {k: item[k] for k in ("bytes", "sha256")}
            assert z.read("input/" + name) == raw
    sources = {name: (ROOT / "source" / name).read_text(encoding="utf-8") for name in ORDER}
    for name, source in sources.items(): ast.parse(source, filename=name)
    pins = {name: identity(source.encode()) for name, source in sources.items()}
    for name in ("scoring.py", "candidate_words.py", "candidate_binding.py"):
        assert sources[name].encode() == originals[name]
    wrapper = (ROOT / "cloud_wrapper_D8.py").read_text(encoding="utf-8")
    ast.parse(wrapper)
    artifacts = ["CLOUD_PROCESS.json", "CLOUD_STDOUT.bin", "CLOUD_STDERR.bin", "OUTPUT_INDEX.json",
        "PROTOCOL.json", "RESULT.json", "FAILURE.json", "COSTS.json", "RUNTIME.json", "DOWNLOADS.jsonl",
        "INSTALL.json", "PIP_REPORT.json", "PIP_STDOUT.bin", "PIP_STDERR.bin", "SOURCE_EVIDENCE.zip",
        "MODEL_IDENTITIES.jsonl", "MODULES_BEFORE.json", "MODULES_AFTER.json", "FORWARDS.jsonl",
        *[f"GENERATIONS_{i}.jsonl" for i in range(8)], "WIKITEXT.jsonl", "EDIT.jsonl",
        "EDIT_SLICES.bin", "RESTORATIONS.jsonl", "SECONDARY_SCORES.json"]
    assert len(artifacts) == len(set(artifacts)) == 32
    input_pins = {name: {k: item[k] for k in ("bytes", "sha256")}
                  for name, item in old["inputs"].items()}
    op = old["protocol"]
    budget = {
        "generation_conditions": 8 * 4 + 1,
        "generation_batches": 8 * 4 * 4 + 4,
        "generation_rows": 8 * 4 * 114 + 114,
        "generation_root_forwards_max": (8 * 4 * 4 + 4) * 8,
        "PPL_root_forwards": 8 * 24,
        "teacher_root_forwards": 0,
        "tokenizer_call_sites": (8 * 4 * 4 + 4) + 1,
        "batch_decode_calls": 8 * 4 * 4 + 4,
        "full_parameter_hash_passes": 1 + 2 * 8 + 1,
        "whole_parameter_hash_raw_bytes_if_complete": (1 + 2 * 8 + 1) * 1976131072,
        "additional_non_support_reconstituted_copy_hash_bytes": 8 * 52297728,
        "buffer_hash_raw_bytes_if_complete": (1 + 2 * 8 + 1) * 128,
        "support_snapshot_count": 8 * 3,
        "support_snapshot_bytes": 8 * 3 * 10752,
        "support_host_read_calls_if_complete": 1 + 4 * 8 + 1,
        "support_host_read_bytes_if_complete": (1 + 4 * 8 + 1) * 10752,
        "original_full_candidate_admission_calls": 1,
        "whole_slice_subset_admission_calls": 8,
        "runtime_manifest_passes_max": 2,
        "runtime_manifest_hashed_bytes_each_max": 8 * 1024**3,
        "model_loads": 1, "tokenizer_loads": 1,
        "public_GET_attempts_max": 10,
        "public_GET_completed_bytes_if_all_complete": 1000340605,
        "backwards": 0, "optimizer_steps": 0, "new_editor_calls": 0,
        "candidate_program_executions": 0, "automatic_model_or_batch_retries": 0,
    }
    assert budget["generation_rows"] == 3762
    assert BOUNDS == {"forwards": budget["generation_root_forwards_max"] + budget["PPL_root_forwards"],
        "rows": budget["generation_rows"] * 8 + budget["PPL_root_forwards"],
        "input_slots": budget["generation_rows"] * (32 + 7) + budget["PPL_root_forwards"] * 512,
        "mask_slots": budget["generation_rows"] * sum(range(32, 40)),
        "hashes": budget["full_parameter_hash_passes"]}
    protocol = {
        "schema": "wsp-E3-eight-subset-diagnostic-frozen-protocol-v1",
        "scientific_key": KEY, "phase": "D", "status": "SOURCE_FROZEN_NOT_EXECUTED",
        "purpose": "All eight whole-slice interventions on the one retained E3 candidate; diagnostic only.",
        "chronology": {
            "this_protocol_declared_after_original_B_quality_was_observed": True,
            "declared_before_any_D8_target_calls": True,
            "D8_is_not_a_pre_B_preregistered_success_test": True,
            "all_114_examples_already_exposed": True,
            "no_C_quality_used_by_this_source_preparation": True,
            "original_B_negative_gate_and_all_costs_remain_unchanged": True},
        "model": copy.deepcopy(op["model"]), "support": copy.deepcopy(op["support"]),
        "environment": copy.deepcopy(op["environment"]),
        "data": {"task": "country-capital", "test_rows_per_condition": 114,
            "formats": ["train", "qa", "arrow", "word_answer"],
            "format_named_train_means_prompt_template_not_gradient_training": True,
            "unchanged_frozen_train16_present_in_input_but_not_used_for_teacher_or_training": True,
            "test114_already_exposed": True, "blind_holdout_claim": False, "dev_rows": 0,
            "original_split_sha256": op["data"]["original_split_sha256"]},
        "frozen_input_identities": input_pins,
        "source_base": {"original_B_config": identity(original_raw), "original_B_source_archive": identity(archive),
            "original_B_cloud_sha256": "bab511a57a577d22b205484ee14ca61ebf6e4bb170cc118dcdf9bda16f5206df",
            "original_B_collected_archive_sha256": "535051165e88da3a25e0ac505add82bf139637dab7ea048b44a9016ed4cb0973",
            "original_B_result_sha256": identity((BASE / "recovered/artifacts/RESULT.json").read_bytes())["sha256"],
            "unchanged_modules": ["scoring.py", "candidate_words.py", "candidate_binding.py"],
            "installed_runtime_release_is_not_modified": True},
        "fixed_candidate": {
            "candidate_sha256": input_pins["CANDIDATE_2688.f32le"]["sha256"],
            "program_sha256": input_pins["CANDIDATE_PROGRAM.json"]["sha256"],
            "binding_sha256": input_pins["CANDIDATE_BINDING.json"]["sha256"],
            "binding_is_original_E3_actual_evidence": True,
            "same_original_F32_words": True, "new_editor_proposals": 0,
            "program_execution_or_new_solve": False, "norm_rescaling_projection_repair": False},
        "arms": {"fixed_order": MASKS, "bit_order": ["gate", "up", "down"],
            "selection": "Each 3584-byte slice comes entirely from original or retained candidate according to its bit.",
            "slice_words": 896, "full_support_words": 2688, "support_bytes": 10752,
            "zero_mask_assigns_original_words": True,
            "all_one_mask_is_exact_original_B_candidate": True,
            "changed_words_if_complete": {mask: 896 * mask.count("1") for mask in MASKS},
            "all_masks_evaluated_and_reported_no_best_of": True,
            "after_each_mask_restore_before_next_mask": True,
            "no_new_acceptance_gate_or_candidate_selection": True},
        "generation": {"batch_size": 32, "batch_rows": [32, 32, 32, 18],
            "padded_prompt_tokens_max": 32, "max_new_tokens": 8, "do_sample": False,
            "use_cache": True, "same_zero_shot_prompts_and_greedy_decoding_as_B": True,
            "generation_rows_each_mask": 456,
            "final_restored_check": {"template": "train", "rows": 114, "compare_to": "000/train",
                "generated_token_ids_and_raw_strings_equal_required": True,
                "all_original_input_and_scoring_fields_equal_required": True,
                "new_work_deadline_applies": True}},
        "WikiText": copy.deepcopy(op["WikiText"]),
        "scoring": {"source_sha256": pins["scoring.py"]["sha256"],
            "primary": op["primary_and_secondary"]["primary"],
            "strict_firstline": op["primary_and_secondary"]["firstline_strict"],
            "strict_whole_generation": op["primary_and_secondary"]["whole_generation_strict"],
            "these_three_scoring_rules_precede_original_A_and_editor": True,
            "all_scores_diagnostic_no_B_gate_rewrite": True},
        "factorial": {"performed_only_from_saved_complete_all_eight_outputs": True,
            "root_model_calls": 0, "metrics": ["correct", "strict_firstline_exact", "strict_fullgeneration_exact"],
            "per_row_and_aggregate": True,
            "definition": "c(T)=sum_{U subset T} (-1)^(|T|-|U|) f(U), other bits zero",
            "all_seven_nonempty_terms_reported": True,
            "exact_reconstruction": "sum_{nonempty T}c(T)=f(111)-f(000)",
            "saved_losses": "Exact rational arithmetic on retained float window losses and separately on retained rounded-F32 PPL.",
            "not_a_continuous_weight_gradient_or_proof_of_complete_circuit_understanding": True,
            "no_additional_forward_from_this_diagnostic": True},
        "restoration": {"each_arm_assigns_saved_original_words_not_subtraction": True,
            "candidate_full_manifest_and_non_support_hash_before_any_arm_forward": True,
            "restored_full_manifest_after_each_of_eight_arms": True,
            "final_full_manifest_after_final_behavior_check": True,
            "copy_all_three_saved_slices_before_deadline_check_or_logging": True,
            "one_restoration_attempt_per_arm_no_automatic_retry": True,
            "ordinary_Python_finally_only": True,
            "process_kill_device_loss_concurrent_service_atomicity_claim": False},
        "target_bounds": BOUNDS, "operation_budget": budget,
        "bounds": {"provider_cloud_wall_seconds": 600, "outer_worker_deadline_seconds": 585,
            "worker_new_work_seconds": 530, "worker_cleanup_seconds": 580,
            "SIGINT_grace_seconds": 5, "SIGKILL_wait_seconds": 2,
            "outer_ROG_controller_deadline_proposed_seconds": 1500,
            "outer_controller_wait_does_not_extend_cloud_or_science_budget": True,
            "dependency_install_attempts_max": 1, "dependency_install_seconds_max": 100,
            "dependency_resolution": False, "provider_Torch_NumPy_reinstall": False,
            "public_GET_excludes": "PyPI wheels, provider traffic, controller transport and historical editor traffic",
            "observed_host_RSS_peak_bytes_max": 12 * 1024**3,
            "observed_GPU_allocated_peak_bytes_max": 10 * 1024**3,
            "observed_GPU_reserved_peak_bytes_max": 12 * 1024**3,
            "memory_enforcement": "cooperative observed peaks, not instantaneous cgroup or OOM prevention",
            "source_bytes_max": 262144, "artifact_bytes_max": 4 * 1024**2,
            "worker_evidence_bytes_max": 24 * 1024**2,
            "collection_bytes_max_including_index": 32 * 1024**2,
            "artifacts_count": 32, "controller_and_index_each_bytes_max": 65536,
            "cloud_stdout_stderr_each_monitor_and_terminal_bytes_max": 1024**2,
            "generation_jsonl_row_bytes_max": 12264, "decoded_row_UTF8_bytes_max": 8192,
            "generation_shards": 8, "generation_rows_per_shard_max": 512,
            "generation_shard_all_row_maxima_do_not_statically_fit_4MiB": True,
            "all_file_and_total_evidence_limits_checked_before_write": True,
            "limit_exceeded_policy": "Stop, preserve bounded partial evidence, restore once; do not truncate, retry or claim complete.",
            "model_identity_lines": 18, "model_identity_jsonl_line_bytes_max": 131072,
            "missing_markers_are_not_original_scientific_outputs": True,
            "attention_mask_slots_are_not_total_attention_work_or_FLOPs": True,
            "runtime_failed_hash_pass_partial_bytes_unknown": True},
        "cost_reporting": copy.deepcopy(op["cost_reporting"]),
        "requested_resource_profile": op["requested_resource_profile"],
        "requested_resource_contract_sha256": op["requested_resource_contract_sha256"],
        "execution_policy": {"target_runs_max": 1, "new_editor_or_DAG_calls": 0,
            "fresh_normal_resource_evaluation_and_plan_required": True,
            "actual_plan_review_required_before_unique_execute": True,
            "unknown_outcomes_observed_under_original_identity": True,
            "no_key_change_or_account_change_to_bypass_unknown_or_authentication": True,
            "normal_collected_outputs_and_release_evidence_required": True},
        "nonclaims": ["new GPT discovery", "automatic whole-network localization", "new blind holdout",
            "causal benefit outside these exact whole-slice interventions", "global optimality",
            "total editor discovery cost parity", "HeptaTrader checkpoint repair or financial return",
            "production or native Runtime model adoption", "reversal of the original B failure"],
        "worker_sources": pins, "artifacts": artifacts,
    }
    config = {"key": KEY, "phase": "D", "protocol": protocol, "artifacts": artifacts,
        "worker_sources": pins, "inputs": copy.deepcopy(old["inputs"]),
        "public_objects": copy.deepcopy(old["public_objects"]),
        "dependency_versions": copy.deepcopy(old["dependency_versions"])}
    assert config["inputs"] == old["inputs"] and config["public_objects"] == old["public_objects"]
    program = ("CONFIG = " + repr(config) + "\nSOURCES = " + repr(sources) + "\n" + wrapper).encode()
    assert len(program) <= 262144
    tree = ast.parse(program)
    assert ast.literal_eval(tree.body[0].value) == config
    assert ast.literal_eval(tree.body[1].value) == sources
    differences = []
    for name in ORDER:
        differences.extend(difflib.unified_diff(originals[name].decode().splitlines(True), sources[name].splitlines(True),
            fromfile="actual_B/source/" + name, tofile="D8/source/" + name))
    old_wrapper = (ROOT.parent / "wsp_gpt_discovery_v4_workers/source/cloud_wrapper_template.py").read_text()
    differences.extend(difflib.unified_diff(old_wrapper.splitlines(True), wrapper.splitlines(True),
        fromfile="actual_B/cloud_wrapper_template.py", tofile="D8/cloud_wrapper_D8.py"))
    put("PROTOCOL_FROZEN.json", encoded(protocol))
    put("CONFIG_D8_FROZEN.json", encoded(config))
    put("CLOUD_PROGRAM_D8.py", program)
    put("D8_FINAL_FROM_ACTUAL_B.diff", "".join(differences).encode())
    put("BUDGET_DERIVATION.json", encoded({"target_bounds": BOUNDS, "operations": budget,
        "formulae": {"generate_batches": "8*4*ceil(114/32)+ceil(114/32)=132",
            "generation_rows": "8*4*114+114=3762", "forwards": "132*8+8*24=1248",
            "forward_rows": "3762*8+8*24=30288", "input_slots": "3762*(32+7)+8*24*512=245022",
            "mask_slots": "3762*sum(32..39)=1068408; PPL passes no attention_mask",
            "hashes": "1+8*(candidate+restored)+1=18", "support_reads": "1+8*4+1=34"},
        "no_new_target_editor_DAG_training": True}))
    names = ["PROTOCOL_FROZEN.json", "CONFIG_D8_FROZEN.json", "CLOUD_PROGRAM_D8.py",
             "D8_FINAL_FROM_ACTUAL_B.diff", "BUDGET_DERIVATION.json", "cloud_wrapper_D8.py",
             "freeze_source_proposal.py", "BASE_PROVENANCE.json"] + ["source/" + name for name in ORDER]
    put("SOURCE_FREEZE.json", encoded({"schema": "wsp-D8-source-freeze-v1", "scientific_key": KEY,
        "status": "FROZEN_SOURCE_ONLY_NO_NEW_TARGET_EDITOR_DAG_TRAINING",
        "files": [{"path": name, **identity((ROOT / name).read_bytes())} for name in names],
        "inputs_unchanged_from_exact_B": input_pins, "candidate_data_not_executed": True,
        "cloud_source_identity": identity(program), "target_bounds": BOUNDS,
        "root_source_and_local_qualification_review_still_required": True}))
    directory = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(directory)
    finally: os.close(directory)
    print(json.dumps({"scientific_key": KEY, "cloud_source": identity(program), "artifacts": 32,
        "frozen": identity((ROOT / "SOURCE_FREEZE.json").read_bytes()), "new_target_calls": 0}))


if __name__ == "__main__":
    main()
