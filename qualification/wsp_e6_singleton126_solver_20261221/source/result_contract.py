"""Strict result schema and branch-specific actual coverage for one necessary SOCP."""


def inspect_result(value, protocol):
    if type(value) is not dict:
        raise ValueError('RESULT object required')
    completed, exit_code, counts = (value.get(k) for k in ('scientific_completed', 'exit_code', 'counts'))
    if type(completed) is not bool or type(exit_code) is not int:
        raise ValueError('boolean completion and non-boolean integer exit code required')
    if type(counts) is not dict or any(type(k) is not str or type(v) is not int or v < 0 for k, v in counts.items()):
        raise ValueError('nonnegative non-boolean integer work counts required')
    unmatched = [dict(started=k, started_value=v, completed=k[:-8]+'_completed',
                      completed_value=counts.get(k[:-8]+'_completed')) for k, v in counts.items()
                 if k.endswith('_started') and counts.get(k[:-8]+'_completed') != v]
    complete = completed and exit_code == 0
    if not complete:
        return False, unmatched
    if value.get('scientific_key') != protocol.get('scientific_key'):
        raise ValueError('same frozen scientific key required')
    if value.get('all_inputs_and_sources_postverified') is not True or value.get('no_full_safe_action_or_quality_admission') is not True:
        raise ValueError('complete byte verification and limited claim required')
    required = dict(necessary_solve_analysis_started=1, necessary_solve_analysis_completed=1,
        shared_problem_load_started=1, shared_problem_load_completed=1, shared_integer_decoder_calls=1,
        shared_integer_decoder_rows=13165, shared_integer_coefficient_word_checks=13165*147,
        shared_integer_H_word_checks=12650*49, original_rational_values_decoded=38483,
        saved_old_constant_predicates_checked=11094, saved_new_constant_predicates_checked=6022,
        saved_fixed_B_trust_predicates_checked=16404, original_R3_head_word_checks=196,
        selected_binding_started=1, selected_binding_completed=1, selected_groups=126,
        selected_original_states=179, selected_comparisons=479, selected_active_rows=377,
        selected_constant_predicates_checked=102, selected_strict_metadata=300,
        selected_H49_Fraction_values=6174, selected_terminal_Fraction_values=252,
        conic_compile_started=1, conic_compile_completed=1, fixed_B_radius_squared_terms=49,
        original_outward_rhs=13165, selected_outward_rhs=377, directed_F64_endpoints=13836,
        original_outer_box_endpoint_count=294, numerical_constraint_rows=13984,
        selected_A_coefficient_words=377*147, solver_constructions_started=1,
        solver_constructions_completed=1, solver_calls_started=1, solver_calls_completed=1, solver_calls=1,
        terminal_vector_writes_started=3, terminal_vector_writes_completed=3)
    if any(counts.get(k) != v for k, v in required.items()):
        raise ValueError('complete input, compilation and unique solver/vector coverage required')
    if not 0 <= counts.get('optimizer_internal_iterations', -1) <= 200:
        raise ValueError('bounded observed solver iterations required')
    for name in ('new_weight_candidates', 'new_F32_conversions', 'new_head_calls', 'new_argmax_calls',
                 'new_Actor_calls', 'new_value_DP_calls', 'new_advantage_rows', 'training_steps'):
        if type(value.get(name)) is not int or value[name] != 0:
            raise ValueError('forbidden scientific work not zero: '+name)
    point, dual = value.get('real_terminal_point'), value.get('exact_dual')
    if type(point) is not dict or type(dual) is not dict:
        raise ValueError('both terminal branch decisions required')
    if any(type(point.get(k)) is not bool for k in ('checked', 'weak_pass', 'strict_pass')):
        raise ValueError('strict point decision booleans required')
    if any(type(dual.get(k)) is not bool for k in ('checked', 'excluded')):
        raise ValueError('strict dual decision booleans required')
    if point['strict_pass'] and not point['weak_pass'] or point['weak_pass'] and not point['checked']:
        raise ValueError('point logical implication failed')
    if type(value.get('new_real_parameter_points_checked')) is not int or value['new_real_parameter_points_checked'] != int(point['checked']):
        raise ValueError('exactly the declared finite terminal point count required')
    if counts.get('terminal_finite_point_checks_started', 0) != int(point['checked']):
        raise ValueError('terminal point intent coverage')
    if point['checked']:
        if any(type(point.get(k)) is not bool for k in ('original46686_pass', 'original147_box_pass')):
            raise ValueError('complete original point decisions required')
        nw, ns = point.get('selected_weak_failed_count'), point.get('selected_strict_failed_count')
        if type(nw) is not int or type(ns) is not int or not 0 <= nw <= ns <= 479:
            raise ValueError('selected weak/strict failure counts required')
        original_pass = point['original46686_pass'] and point['original147_box_pass']
        if point['weak_pass'] != (original_pass and nw == 0) or point['strict_pass'] != (original_pass and ns == 0):
            raise ValueError('point residual decisions inconsistent')
        point_required = dict(terminal_finite_point_checks_completed=1, final_exact_candidate_checks_started=1,
            final_exact_candidate_checks_completed=1, final_original_old_active_comparisons=8865,
            final_original_new_active_comparisons=4300, final_original_active_comparisons=13165,
            final_head_norm_summands=196, final_head_radius_checks=1,
            terminal_original_outer_box_checks=147, terminal_selected_pairwise_checks=479)
        if any(counts.get(k) != v for k, v in point_required.items()):
            raise ValueError('complete original and selected terminal point coverage')
        old_forms, new_forms = counts.get('final_Q_exact_dot_products', -1), counts.get('selected_point_forms_completed', -1)
        if not 0 <= old_forms <= 26330 or counts.get('final_Q_exact_dot_terms') != 49*old_forms:
            raise ValueError('bounded complete old real-point forms')
        if not 0 <= new_forms <= 378 or counts.get('selected_point_coefficient_products') != 49*new_forms:
            raise ValueError('bounded complete selected real-point forms')
    if point['weak_pass'] and dual['checked'] or dual['excluded'] and not dual['checked']:
        raise ValueError('frozen mutually exclusive branch rule')
    if counts.get('terminal_dual_checks_started', 0) != int(dual['checked']):
        raise ValueError('terminal dual intent coverage')
    if dual['checked']:
        dual_required = dict(terminal_dual_checks_completed=1, dual_F64_Fraction_values=13836,
            dual_old_rows_started=13165, dual_old_rows_completed=13165, dual_old_RHS_products=13165,
            dual_old_dense_coefficient_numeric_checks=13165*147, dual_new_rows_started=377,
            dual_new_rows_completed=377, dual_new_RHS_products=377, dual_support_batches_started=1,
            dual_support_batches_completed=1, dual_support_checks_completed=3,
            dual_support_center_products=147, dual_support_norm_products=294)
        if any(counts.get(k) != v for k, v in dual_required.items()):
            raise ValueError('complete original-row dual aggregation and support coverage')
        products = counts.get('dual_old_coefficient_products', -1)+counts.get('dual_new_coefficient_products', -1)
        if products < 0 or products > 1878072 or products % 49:
            raise ValueError('bounded dual coefficient products')
        checks = dual.get('checks')
        if type(checks) is not dict or set(checks) != {'box_only', 'R4_only', 'fixed_dual_split'}:
            raise ValueError('all frozen support checks required')
        flags = [x.get('contradiction') if type(x) is dict else None for x in checks.values()]
        if any(type(x) is not bool for x in flags) or any(flags) != dual['excluded']:
            raise ValueError('support decision mismatch')
    excluded = value.get('exact_original_necessary_real_domain_excluded')
    if type(excluded) is not bool or excluded != dual['excluded']:
        raise ValueError('exact exclusion flag mismatch')
    expected = ('EXACT_REAL_NECESSARY_SUBSYSTEM_FEASIBLE' if point['weak_pass'] else
                'EXACT_NECESSARY_DOMAIN_EXCLUDED' if dual['excluded'] else
                'NUMERICAL_OR_EXACT_POSTCHECK_UNRESOLVED')
    if value.get('status') != expected:
        raise ValueError('terminal status inconsistent with exact decisions')
    return complete, unmatched
