"""One fixed S3 phase; preparation and finite boundary qualification have separate actual receipts."""
import json
from pathlib import Path
from bootstrap import need

ENTRY={"science":"e96_backtrack_prototype"}
WORD_ADMISSION=json.loads("{\"schema\":\"hepta.e96.pure-interior.endpoint-admission-plan.v1\",\"saved_documents\":73,\"full_input_passes\":2,\"maximum_one_pass_bytes\":20971520,\"expected_IO_calls\":150,\"IO_call_cap\":256,\"IO_byte_cap\":44040192,\"document_cap\":8388608,\"word_API_document_cap\":1048576,\"actual_word_forms_consumed\":24,\"independent_word_checks_consumed\":24,\"independent_pure_interior_checks_consumed\":3,\"alpha\":[0,1],\"new_slot_formations\":0,\"new_word_verifications\":0,\"new_NPZ_reads\":0,\"new_model_calls\":0,\"new_AD_calls\":0,\"new_LP_calls\":0,\"new_exp_log_calls\":0,\"qualified_slots_are_not_assumed\":true,\"original_five_endpoint_gates_unchanged\":true}")


def plans(root):
    science=json.loads((root/"WORK_PLAN.proposed.json").read_bytes())
    need(science["schema"]=="hepta.e96.robust-vertex-finite-backtrack-work.v1"
         and science["seeds"]==[7103,8207,9301] and science["inputs_per_seed"]==512
         and science["steps_k"]==list(range(8)) and science["maximum_complete_trials"]==24
         and science["profile"]=="saved_pure_interior_alpha_zero_words"
         and science["old_cost_increasing_reference_mixing"] is False
         and science["observed"] is None and len(science["acceptance_per_seed"])==5
         and science["skip_after_first_accept"]=="not_run_after_first_accept"
         and science["CE_staging"]==dict(cheap_gates=["mean_quality_nondecrease",
             "mean_pixel_error_nonincrease","mean_path_MAC_nonincrease"],full_rows_before_gate=512,
             skipped_CE_value=None,skipped_CE_status="not_evaluated",physical_baseline_cache=True,
             staged_payload_bytes_per_trial=13107200)
         and science["historical_comparison"]==dict(applicable=False,
             reason="New pure-interior alpha-zero96 candidates are separate from all prior physical proposals and results.",historical_model_trace_reads=0)
         and science["fixed_robust_words"]==json.loads("{\"radius\":\"1/16\",\"new_bias_width\":32,\"old_bias_width\":64,\"epsilon\":[1,512],\"eta\":5,\"box_norm\":\"infinity\",\"actual_word_H\":{\"job_id\":\"1a2a9ce605a-d253-20178\",\"request_digest\":\"d6b59ac160ba2333af52f7194dfe1f2ff87839714f15e3784634ff355d85574d\",\"exit_code\":0,\"complete\":true,\"durable\":true,\"terminal_confirmed\":true,\"stdout_eof\":true,\"stderr_eof\":true},\"actual_result\":{\"bytes\":883879,\"sha256\":\"c05a5a07d44b3a359b715b3e67e9d1a6d2df27b2cc28d95ce463157f0ec99d22\"},\"actual_manifest\":{\"bytes\":7513,\"sha256\":\"917f072ee9535c90b90438bdaf08c4abc7a3e3b9f6197eef37dc9ebf8abea0f7\"},\"qualified_slots_are_consumed_without_assumption\":true,\"USPS_used_for_selection\":false,\"actual_result_publication\":\"0d5c595db30fe56c47ff292777046b4fe6baed00\",\"alpha\":[0,1]}")
         and science["direction_admission"]==WORD_ADMISSION
         and science["upstream_reverse_API_calls"]==9216
         and science["upstream_reverse_stages"]==dict(original_64_reference=4608,E96_reference=4608),
         "fixed_hard_MAC_S3_plan")
    need(science["started_seed_policy"]==json.loads("{\"minimum\":0,\"maximum\":3,\"cache_origin_only_after_first_completed_trial\":true,\"unstarted_seeds_have_no_origin_or_forward_fee\":true}")
         and science["finite_state_qualification"]==json.loads("{\"cases\":10,\"required_on_same_SOURCE_FREEZE\":true,\"actual_result_and_H\":\"External normal-publication receipt, consumed by gate.snapshot before physical prelaunch.\",\"fixture_counts_are_not_model_work\":true}")
         and science["actual_epsilon_robust_diagnostic"]==json.loads("{\"epsilon\":[1,512],\"eta\":5,\"performed_in_this_endpoint_stage\":false,\"required_success_claim\":false,\"saved_basis\":\"All512 signed cheap deltas and evaluated CE/moments remain original evidence; separate frozen postanalysis may classify robust physical results. Five original physical gates are unchanged.\"}"),
         "actual_started_sources_and_separate_robust_diagnostic_scope")
    need(science["baseline_forward_reuse"]==dict(maximum_origin_seeds=3,rows_per_origin=512,
         new_candidate_rows_per_trial=512,maximum_hit_trials=21,first_complete_origin_only=True,
         fallback_recomputation=False,CE_cache=False,
         child_cache_IO=dict(whole_file_reads=900,read_bytes=8589934592,
             NPZ_opens=336,selected_NPY_members=9408,uncompressed_NPY_bytes=3221225472)),
         "fixed_baseline_forward_reuse_scope")
    return dict(science=science)


def limits(phase,plan):
    need(phase=="science","only_new_S3_scientific_phase")
    value=dict(plan["limits_proposed"])
    value.update(leader_wait_seconds=5,adopted_wait_seconds=5,prelaunch_seconds=30)
    need(value==dict(child_cooperative_seconds=2400,owner_wait_seconds=2640,
         final_return_seconds=2990,outer_supervisor_seconds=3000,cpu_percent=200,
         memory_limit_bytes=2147483648,output_limit_bytes=4294967296,
         start_free_bytes=6442450944,keep_free_bytes=268435456,
         leader_wait_seconds=5,adopted_wait_seconds=5,prelaunch_seconds=30),
         "unchanged_preregistered_S3_caps")
    return value


def select(frozen,phase):
    need(phase in ENTRY and set(frozen["plan"])==set(ENTRY) and set(frozen["limits"])==set(ENTRY)
         and frozen["limits"][phase]==limits(phase,frozen["plan"][phase]),"frozen_phase_contract")
    locations=frozen["locations"][phase]
    need(set(locations)=={"outer_output","outer_cache","child_cache"}
         and all(Path(v).is_absolute() for v in locations.values())
         and len(set(locations.values()))==3,"separate_S3_locations")
    return frozen["plan"][phase],frozen["limits"][phase],locations
