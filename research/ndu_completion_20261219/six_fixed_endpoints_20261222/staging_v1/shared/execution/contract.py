"""Fixed training ray k0 comparison; original physical budgets and owner remain."""
import json
from pathlib import Path
from bootstrap import need

ENTRY = {"science": "ray_fixed_prototype"}
EXPECTED_PLAN = json.loads("{\"schema\":\"ndu.fixed-training-ray-work.v1\",\"source_only\":true,\"seeds\":[7103,8207,9301],\"selected_pairs\":[[7103,0],[8207,0],[9301,0]],\"inputs_per_seed\":512,\"maximum_complete_trials\":3,\"schedule\":\"fixed_seed_ascending_no_selection_no_early_metric_stop\",\"limits_proposed\":{\"child_cooperative_seconds\":2400,\"owner_wait_seconds\":2640,\"final_return_seconds\":2990,\"outer_supervisor_seconds\":3000,\"memory_limit_bytes\":2147483648,\"cpu_percent\":200,\"output_limit_bytes\":4294967296,\"start_free_bytes\":6442450944,\"keep_free_bytes\":268435456},\"profile\":\"fresh_baseline_per_seed_k0_in_one_fixed_ray_profile\",\"robust_comparisons\":[\"same_weight_root_gain_lower>0\",\"robust_quality_delta>=0\",\"robust_pixel_error_delta<=0\",\"robust_MAC_delta<=0\"],\"epsilon\":[1,512],\"eta\":5,\"new_nine_gate_pass_claimed\":false,\"training_step_admission_claimed\":false,\"selection_source\":\"Original completed old/sharp_quarter ray form/check; seed-ascending k0 fixed before this physical measurement.\",\"data_admission\":\"Original data.npz, all original512 IDs in order; exact f32-to-f64 widening, unchanged label/id bytes, no new noise or normalization.\",\"failure\":\"Technical failure is incomplete with retained primary, partial work and unstarted fixed pairs; a metric failure is a completed comparison and does not skip the other fixed pairs.\",\"CE\":{\"policy\":\"original full512 cheap predicates then conditional CE; not_evaluated retained when rejected\",\"maximum_endpoint_interval_calls\":3072,\"maximum_reward_exp_keys\":983040,\"new_exp_log_for_added_robust_predicates\":0},\"maximum_work\":{\"attempts\":3102,\"dense_calls\":1179894,\"forward_macs\":1986174720,\"qplus_nodes\":433254,\"paired_rows\":1536,\"volumes\":48,\"role_assignments\":6207,\"parameter_copies\":12414,\"parameter_copy_payload_bytes\":4766976,\"new_reverse_api_calls\":0,\"upstream_reverse_api_calls\":9216,\"optimizer_steps\":0,\"explicit_sampler_draws\":0},\"upstream_reverse_stages\":{\"original_64_reference\":4608,\"E96_reference\":4608},\"new_robust_arithmetic\":{\"Fraction\":12351,\"integer_operations\":24576,\"integer_checks\":36888,\"scope\":\"3 copies of the previously hand-derived per evaluated trial arithmetic; existing scorer, CE, parsing and IO separate\"},\"source_admission\":{\"each_child_and_parent\":{\"whole_file_reads_on_success\":38,\"NPZ_opens\":1,\"NPY_members\":4,\"file_read_cap\":64,\"file_byte_cap\":67108864,\"NPY_byte_cap\":2097152},\"model_NPZ_reads\":9,\"source_gate_runtime_reads_separate\":true,\"conversion_stage_outside_scientific_H\":false,\"original_inputs_snapshot_whole_reads\":20,\"exact_widening_each_child_and_parent\":{\"values\":98304,\"roundtrip_checks\":98304,\"raw_payload_bytes\":401408,\"converted_payload_bytes\":794624,\"header_parses\":4,\"row_checks\":512},\"original_reference_reads_each_child_and_parent\":3},\"parent_saved_array_refold\":{\"maximum_volumes\":48,\"selected_NPY_members_per_volume\":37,\"maximum_selected_member_reads\":1776,\"physical_array_hashes\":39936,\"physical_array_bytes_hashed\":264118272,\"saved_CE_payloads_checked\":3072,\"saved_law_integer_products\":1443840,\"new_models\":0,\"new_exp_log\":0,\"output_headroom_bytes\":33554432,\"uncompressed_NPY_bytes_cap\":3221225472},\"output_inventory\":{\"child_files\":\"133+16*actual_CE_evaluated_pairs\",\"child_files_maximum\":181,\"child_gzip_streams\":\"51+16*actual_CE_evaluated_pairs\",\"child_gzip_records\":\"1566+512*actual_CE_evaluated_pairs\",\"parent_attachments\":9,\"outer_files_additional\":6,\"total_files_maximum\":196},\"finite_interface_qualification\":{\"same_complete_SOURCE_FREEZE_required\":true,\"both_profile_trees_checked\":true,\"qualifier_runs\":1,\"shared_sources_equal_except\":[\"RAY_DISPATCH.json\",\"RAY_H_STATUS.json\",\"RAY_INPUTS.json\"],\"old32_and_external24_not_substituted\":true,\"physical_acceptance_proved\":false,\"case_plan\":\"RAY_BOUNDARY_PLAN.json\",\"result_receipt_field\":\"ray_qualification\"},\"real_holdout_qualified\":false,\"production_adopted\":false,\"observed\":null,\"training_source_rows\":512,\"coefficient_profile\":\"Exactly old or sharp_quarter from the frozen RAY_INPUTS.json; no point selection.\",\"original_five_checks\":[\"root_net_CE_strict_increase\",\"mean_quality_nondecrease\",\"mean_pixel_error_nonincrease\",\"mean_path_MAC_nonincrease\",\"actual_reference_Armijo_quarter\"],\"training_Armijo\":\"Original same-context full96 actual-word prediction p>0 and gain_lower>=p/4.\"}")


def plans(root):
    science = json.loads((root / "WORK_PLAN.proposed.json").read_bytes())
    need(science == EXPECTED_PLAN, "exact_fixed_training_ray_three_pair_work_plan")
    return dict(science=science)


def limits(phase,plan):
    need(phase=="science","only_fixed_training_ray_scientific_phase")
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
         and len(set(locations.values()))==3,"separate_ray_profile_locations")
    return frozen["plan"][phase],frozen["limits"][phase],locations
