"""Complete N2 counts, native return pairs and conditional safety coverage."""


def integer(value, lower, upper, label):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(label)


def inspect_result(value, protocol):
    if type(value) is not dict:
        raise ValueError('RESULT object')
    completed, exit_code = value.get('scientific_completed'), value.get('exit_code')
    if type(completed) is not bool or type(exit_code) is not int:
        raise ValueError('strict completion and exit types')
    count, native = value.get('counts'), value.get('native_counts')
    for data in (count, native):
        if type(data) is not dict or any(type(k) is not str or type(v) is not int or v < 0 for k, v in data.items()):
            raise ValueError('nonnegative integer counters, excluding bool')
    unmatched = []
    for prefix, data, suffix in [('worker', count, '_completed'), ('native', native, '_returned')]:
        for k, v in data.items():
            if k.endswith('_started') and data.get(k[:-8]+suffix) != v:
                unmatched.append(dict(scope=prefix, started=k, value=v, completed=data.get(k[:-8]+suffix)))
    if not completed or exit_code != 0:
        return False, unmatched
    if value.get('scientific_key') != protocol.get('scientific_key'):
        raise ValueError('same scientific key')
    if value.get('all_inputs_sources_kernels_postverified') is not True or value.get('no_original_numpy_head_or_NDU_admission') is not True:
        raise ValueError('byte closure and limited claim')
    required = dict(storage_analysis_started=1, storage_analysis_completed=1,
        original_N1_metadata_bindings=1, saved_native_qualification_bindings=2,
        shared_problem_load_started=1, shared_problem_load_completed=1, shared_integer_decoder_calls=1,
        shared_integer_decoder_rows=13165, shared_integer_coefficient_word_checks=1935255,
        shared_integer_H_word_checks=619850, original_rational_values_decoded=38483,
        saved_old_constant_predicates_checked=11094, saved_new_constant_predicates_checked=6022,
        saved_fixed_B_trust_predicates_checked=16404, original_R3_head_word_checks=196,
        shared_R3_model_JSON_parses=1, native_setup_started=1, native_setup_completed=1,
        native_projection_stage_started=1, native_projection_stage_completed=1,
        host_projection_reference_started=1, host_projection_reference_completed=1,
        host_projection_coordinates=147, host_RN32_calls=147, host_inward_F32_endpoint_calls=294,
        host_query_neighbor_endpoint_calls=294, native_box_coordinates=147,
        stored_candidate_build_started=1, stored_candidate_build_completed=1,
        stored_source_model_JSON_parses=1, stored_e6_head_word_checks=196,
        stored_F32_to_F64_exact_lifts=147, candidate_checkpoint_writes_started=1,
        candidate_checkpoint_writes_completed=1, candidate_checkpoint_readbacks_started=1,
        candidate_checkpoint_readbacks_completed=1, stored_candidate_model_JSON_parses=1,
        stored_reloaded_head_word_checks=196, final_exact_candidate_checks_started=1,
        final_exact_candidate_checks_completed=1, final_original_old_active_comparisons=8865,
        final_original_new_active_comparisons=4300, final_original_active_comparisons=13165,
        final_head_norm_summands=196, final_head_radius_checks=1, stored_original_outer_box_checks=147,
        native_R4_stage_started=1, native_R4_stage_completed=1, native_R4_complete_coordinate_pairs=196,
        R4_wire_finite_word_checks=784)
    if any(count.get(k) != v for k, v in required.items()):
        raise ValueError('complete original/storage/native-stage coverage')
    expected_native = dict(libc_handles=1, elf_load_started=2, elf_load_returned=2,
                           fenv_get_started=6, fenv_get_returned=6, fenv_set_started=2,
                           fenv_set_returned=2, native_started=2, native_returned=2)
    if native != expected_native:
        raise ValueError('exact two native target calls and controls')
    return finish(value, count, unmatched)


def finish(value, count, unmatched):
    integer(count.get('native_box_search_steps'), 1, 96*147, 'bounded actual native searches')
    internal = count.get('host_RN32_internal_endpoint_calls')
    integer(internal, 0, 294, 'host reference internal endpoints')
    if internal % 2 or count.get('host_total_F32_boundary_search_calls') != 588+internal:
        raise ValueError('host reference search accounting')
    forms = count.get('final_Q_exact_dot_products')
    integer(forms, 0, 26330, 'bounded original cached Q forms')
    if count.get('final_Q_exact_dot_terms') != 49*forms:
        raise ValueError('complete original exact products')
    for name in ('new_solver_calls', 'new_training_steps', 'new_Actor_calls', 'new_value_DP_calls',
                 'new_advantage_rows', 'new_floating_head_calls', 'new_H_or_B_forward_calls', 'new_HIA_emissions'):
        integer(value.get(name), 0, 0, 'forbidden work '+name)
    integer(value.get('new_weight_candidates'), 1, 1, 'one stored vector')
    integer(value.get('new_full_checkpoints_written'), 1, 1, 'one full checkpoint')
    gate = value.get('stored_original_contract_pass')
    original, radius = value.get('original46686'), value.get('native_R4')
    if type(original) is not dict or type(radius) is not dict:
        raise ValueError('original and native radius summaries')
    for flag in (gate, value.get('original147_box_pass'), original.get('passed'), radius.get('passed')):
        if type(flag) is not bool:
            raise ValueError('strict original gate flags')
    if gate != (original['passed'] and value['original147_box_pass'] and radius['passed']):
        raise ValueError('original conjunction')
    safety = value.get('full_safe')
    if type(safety) is not dict or type(safety.get('checked')) is not bool or safety['checked'] != gate:
        raise ValueError('only admitted stored original gate enters full safety')
    if not gate:
        if value.get('status') != 'STORED_ORIGINAL_CONTRACT_REJECTED' or count.get('full_safe_scan_started', 0) != 0:
            raise ValueError('original rejection stops new exact heads')
    else:
        full_safe_schema(value, count, safety)
    return True, unmatched


def full_safe_schema(value, count, safety):
    required = dict(full_group_binding_started=1, full_group_binding_completed=1,
        full_safe_row_mask_binding_checks=76984, full_group_mask_binding_checks=48139,
        full_safe_F32_word_decodes=147, full_safe_scan_started=1, full_safe_scan_completed=1,
        full_safe_H48_word_decodes=2310672, full_safe_Q49_forms_started=144417,
        full_safe_Q49_forms_completed=144417, full_safe_integer_products=7076433,
        full_safe_terminal_word_decodes=96278, full_safe_exact_argmax_started=48139,
        full_safe_exact_argmax_completed=48139, full_safe_group_membership_checks=48139,
        full_safe_state_mapping_started=1, full_safe_state_mapping_completed=1,
        full_safe_actual_state_action_checks=76984)
    if any(count.get(k) != v for k, v in required.items()):
        raise ValueError('complete real group/state safety coverage')
    integer(count.get('full_safe_legal_comparisons'), 0, 240695, 'bounded legal comparisons')
    integer(safety.get('unsafe_groups'), 0, 48139, 'unsafe group count')
    integer(safety.get('unsafe_states'), 0, 76984, 'unsafe state count')
    for name in ('complete', 'all_groups_safe', 'all_rows_safe', 'conditional_exact_policy_R3_nondecrease'):
        if type(safety.get(name)) is not bool:
            raise ValueError('strict safety flags')
    if (safety['complete'] is not True or safety['all_groups_safe'] != (safety['unsafe_groups'] == 0)
            or safety['all_rows_safe'] != (safety['unsafe_states'] == 0)
            or safety['all_groups_safe'] != safety['all_rows_safe']
            or safety['conditional_exact_policy_R3_nondecrease'] != safety['all_groups_safe']):
        raise ValueError('consistent safety scope')
    if safety['score_storage']['bytes'] != 25417392 or safety['score_storage']['signed_slot_bytes'] != 176:
        raise ValueError('full stored exact scores')
    expected = 'STORED_EXACT_FULL_SAFE_PASSED' if safety['all_groups_safe'] else 'STORED_EXACT_FULL_SAFE_FAILED'
    if value.get('status') != expected:
        raise ValueError('exact safety terminal status')
