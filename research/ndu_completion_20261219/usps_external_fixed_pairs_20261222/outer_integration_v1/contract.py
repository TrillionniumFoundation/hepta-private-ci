"""Fixed external comparison; original physical budgets and owner contract remain."""
import json
from pathlib import Path
from bootstrap import need

ENTRY = {"science": "external_prototype"}
EXPECTED_PLAN = json.loads("{\"schema\":\"ndu.external-fixed-three-work.v1\",\"source_only\":true,\"seeds\":[7103,8207,9301],\"selected_pairs\":[[7103,4],[8207,6],[9301,4]],\"inputs_per_seed\":512,\"full_external_source_rows\":7291,\"maximum_complete_trials\":3,\"schedule\":\"fixed_seed_ascending_no_selection_no_early_metric_stop\",\"limits_proposed\":{\"child_cooperative_seconds\":2400,\"owner_wait_seconds\":2640,\"final_return_seconds\":2990,\"outer_supervisor_seconds\":3000,\"memory_limit_bytes\":2147483648,\"cpu_percent\":200,\"output_limit_bytes\":4294967296,\"start_free_bytes\":6442450944,\"keep_free_bytes\":268435456},\"profile\":\"fresh_external_pair_for_each_preselected_96_word_candidate\",\"mean_comparisons\":[\"joint_root_CE_strict_increase\",\"mean_quality_nondecrease\",\"mean_pixel_error_nonincrease\",\"mean_selected_path_MAC_nonincrease\"],\"robust_comparisons\":[\"same_weight_root_gain_lower>0\",\"robust_quality_delta>=0\",\"robust_pixel_error_delta<=0\",\"robust_MAC_delta<=0\"],\"epsilon\":[1,512],\"eta\":5,\"new_domain_Armijo\":null,\"new_domain_Armijo_status\":\"not_evaluated\",\"new_nine_gate_pass_claimed\":false,\"training_step_admission_claimed\":false,\"selection_source\":\"FIXED_MODEL_PAIRS.json original actual training selection precedes USPS acquisition\",\"data_admission\":\"Actual official archive and complete known-exposure index, then frozen original-order first512 with no replacement or padding; exact dedup does not establish writer/semantic/private-history independence.\",\"failure\":\"Technical failure is incomplete with retained primary, partial work and unstarted fixed pairs; a metric failure is a completed comparison and does not skip the other fixed pairs.\",\"CE\":{\"policy\":\"original full512 cheap predicates then conditional CE; not_evaluated retained when rejected\",\"maximum_endpoint_interval_calls\":3072,\"maximum_reward_exp_keys\":983040,\"new_exp_log_for_added_robust_predicates\":0},\"maximum_work\":{\"attempts\":3102,\"dense_calls\":1179894,\"forward_macs\":1986174720,\"qplus_nodes\":433254,\"paired_rows\":1536,\"volumes\":48,\"role_assignments\":6207,\"parameter_copies\":12414,\"parameter_copy_payload_bytes\":4766976,\"new_reverse_api_calls\":0,\"upstream_reverse_api_calls\":9216,\"optimizer_steps\":0,\"explicit_sampler_draws\":0},\"upstream_reverse_stages\":{\"original_64_reference\":4608,\"E96_reference\":4608},\"new_robust_arithmetic\":{\"Fraction\":12351,\"integer_operations\":24576,\"integer_checks\":36888,\"scope\":\"3 copies of the previously hand-derived per evaluated trial arithmetic; existing scorer, CE, parsing and IO separate\"},\"source_admission\":{\"each_child_and_parent\":{\"whole_file_reads_on_success\":48,\"NPZ_opens\":4,\"NPY_members\":10,\"file_read_cap\":64,\"file_byte_cap\":67108864,\"NPY_byte_cap\":2097152},\"model_NPZ_reads\":9,\"source_gate_runtime_reads_separate\":true,\"conversion_stage_outside_scientific_H\":true},\"parent_saved_array_refold\":{\"maximum_volumes\":48,\"selected_NPY_members_per_volume\":37,\"maximum_selected_member_reads\":1776,\"physical_array_hashes\":39936,\"physical_array_bytes_hashed\":264118272,\"saved_CE_payloads_checked\":3072,\"saved_law_integer_products\":1443840,\"new_models\":0,\"new_exp_log\":0,\"output_headroom_bytes\":33554432,\"uncompressed_NPY_bytes_cap\":3221225472},\"output_inventory\":{\"child_files\":\"130+16*actual_CE_evaluated_pairs\",\"child_files_maximum\":178,\"child_gzip_streams\":\"51+16*actual_CE_evaluated_pairs\",\"child_gzip_records\":\"1566+512*actual_CE_evaluated_pairs\",\"parent_attachments\":9,\"outer_files_additional\":6,\"total_files_maximum\":193},\"finite_interface_qualification\":{\"same_complete_SOURCE_FREEZE_required\":true,\"old32_not_substituted\":true,\"physical_acceptance_proved\":false,\"case_plan\":\"EXTERNAL_BOUNDARY_PLAN.json\",\"result_receipt_field\":\"external_qualification\"},\"real_holdout_qualified\":false,\"production_adopted\":false,\"observed\":null}")


def plans(root):
    science = json.loads((root / "WORK_PLAN.proposed.json").read_bytes())
    need(science == EXPECTED_PLAN, "exact_fixed_external_three_pair_work_plan")
    return dict(science=science)


def limits(phase,plan):
    need(phase=="science","only_fixed_external_scientific_phase")
    value=dict(plan["limits_proposed"])
    value.update(leader_wait_seconds=5,adopted_wait_seconds=5,prelaunch_seconds=30)
    need(value==dict(child_cooperative_seconds=2400,owner_wait_seconds=2640,
         final_return_seconds=2990,outer_supervisor_seconds=3000,cpu_percent=200,
         memory_limit_bytes=2147483648,output_limit_bytes=4294967296,
         start_free_bytes=6442450944,keep_free_bytes=268435456,
         leader_wait_seconds=5,adopted_wait_seconds=5,prelaunch_seconds=30),
         "unchanged_physical_scientific_caps")
    return value


def select(frozen,phase):
    need(phase in ENTRY and set(frozen["plan"])==set(ENTRY) and set(frozen["limits"])==set(ENTRY)
         and frozen["limits"][phase]==limits(phase,frozen["plan"][phase]),"frozen_phase_contract")
    locations=frozen["locations"][phase]
    need(set(locations)=={"outer_output","outer_cache","child_cache"}
         and all(Path(v).is_absolute() for v in locations.values())
         and len(set(locations.values()))==3,"separate_external_locations")
    return frozen["plan"][phase],frozen["limits"][phase],locations
