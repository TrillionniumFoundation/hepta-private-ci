"""Synthetic counter fixtures only; these never represent measured scientific work."""
import copy


def fixture(key='synthetic-n2-control', safe=None):
    c = {}
    for name in ('storage_analysis_started storage_analysis_completed original_N1_metadata_bindings '
        'shared_problem_load_started shared_problem_load_completed shared_integer_decoder_calls '
        'shared_R3_model_JSON_parses native_setup_started native_setup_completed '
        'native_projection_stage_started native_projection_stage_completed '
        'host_projection_reference_started host_projection_reference_completed '
        'stored_candidate_build_started stored_candidate_build_completed stored_source_model_JSON_parses '
        'candidate_checkpoint_writes_started candidate_checkpoint_writes_completed '
        'candidate_checkpoint_readbacks_started candidate_checkpoint_readbacks_completed '
        'stored_candidate_model_JSON_parses final_exact_candidate_checks_started '
        'final_exact_candidate_checks_completed final_head_radius_checks '
        'native_R4_stage_started native_R4_stage_completed').split():
        c[name] = 1
    for name in ('host_projection_coordinates host_RN32_calls native_box_coordinates '
                 'stored_F32_to_F64_exact_lifts stored_original_outer_box_checks').split():
        c[name] = 147
    for name in ('original_R3_head_word_checks stored_e6_head_word_checks '
                 'stored_reloaded_head_word_checks final_head_norm_summands native_R4_complete_coordinate_pairs').split():
        c[name] = 196
    c.update(saved_native_qualification_bindings=2, shared_integer_decoder_rows=13165,
        shared_integer_coefficient_word_checks=1935255, shared_integer_H_word_checks=619850,
        original_rational_values_decoded=38483, saved_old_constant_predicates_checked=11094,
        saved_new_constant_predicates_checked=6022, saved_fixed_B_trust_predicates_checked=16404,
        host_inward_F32_endpoint_calls=294, host_query_neighbor_endpoint_calls=294,
        host_RN32_internal_endpoint_calls=294, host_total_F32_boundary_search_calls=882,
        native_box_search_steps=882, final_Q_exact_dot_products=8727, final_Q_exact_dot_terms=427623,
        final_original_old_active_comparisons=8865, final_original_new_active_comparisons=4300,
        final_original_active_comparisons=13165, R4_wire_finite_word_checks=784)
    native = dict(libc_handles=1, elf_load_started=2, elf_load_returned=2,
        fenv_get_started=6, fenv_get_returned=6, fenv_set_started=2, fenv_set_returned=2,
        native_started=2, native_returned=2)
    r = dict(scientific_key=key, scientific_completed=True, exit_code=0, counts=c, native_counts=native,
        all_inputs_sources_kernels_postverified=True, no_original_numpy_head_or_NDU_admission=True,
        new_weight_candidates=1, new_full_checkpoints_written=1, original147_box_pass=True,
        original46686={'passed': safe is not None}, native_R4={'passed': True},
        stored_original_contract_pass=safe is not None, full_safe={'checked': False},
        status='STORED_ORIGINAL_CONTRACT_REJECTED', synthetic_fixture_not_actual_scientific_cost=True)
    for name in ('new_solver_calls new_training_steps new_Actor_calls new_value_DP_calls '
                 'new_advantage_rows new_floating_head_calls new_H_or_B_forward_calls new_HIA_emissions').split():
        r[name] = 0
    if safe is not None:
        c.update(full_group_binding_started=1, full_group_binding_completed=1,
            full_safe_row_mask_binding_checks=76984, full_group_mask_binding_checks=48139,
            full_safe_F32_word_decodes=147, full_safe_scan_started=1, full_safe_scan_completed=1,
            full_safe_H48_word_decodes=2310672, full_safe_Q49_forms_started=144417,
            full_safe_Q49_forms_completed=144417, full_safe_integer_products=7076433,
            full_safe_terminal_word_decodes=96278, full_safe_exact_argmax_started=48139,
            full_safe_exact_argmax_completed=48139, full_safe_group_membership_checks=48139,
            full_safe_state_mapping_started=1, full_safe_state_mapping_completed=1,
            full_safe_actual_state_action_checks=76984, full_safe_legal_comparisons=200000)
        r['full_safe'] = dict(checked=True, complete=True, all_groups_safe=safe, all_rows_safe=safe,
            conditional_exact_policy_R3_nondecrease=safe, unsafe_groups=0 if safe else 1,
            unsafe_states=0 if safe else 2, score_storage={'bytes':25417392, 'signed_slot_bytes':176})
        r['status'] = 'STORED_EXACT_FULL_SAFE_PASSED' if safe else 'STORED_EXACT_FULL_SAFE_FAILED'
    return r


def mutations():
    base = fixture(safe=True)
    cases = []
    for name, where, field, value in [
        ('completion_int', '', 'scientific_completed', 1), ('exit_bool', '', 'exit_code', False),
        ('count_bool', 'counts', 'host_RN32_calls', True), ('negative_count', 'counts', 'host_RN32_calls', -1),
        ('native_bool', 'native_counts', 'native_returned', True),
        ('native_pending', 'native_counts', 'native_returned', 1),
        ('missing_group', 'counts', 'full_safe_group_membership_checks', 48138),
        ('inconsistent_safety', 'full_safe', 'all_rows_safe', False),
        ('extra_candidate', '', 'new_weight_candidates', 2)]:
        item = copy.deepcopy(base); (item[where] if where else item)[field] = value
        cases.append((name, item))
    return cases
