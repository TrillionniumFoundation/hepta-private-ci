"""Strict complete-result and actual-work coverage for one necessary subset."""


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
    if complete:
        excluded = value.get('strict_support_contradiction')
        if type(excluded) is not bool or protocol.get('selected_group_count') != 126:
            raise ValueError('boolean proof outcome and frozen subset required')
        required = dict(necessary_analysis_started=1, necessary_analysis_completed=1,
            complete_group_load_started=1, complete_group_load_completed=1,
            metadata_rows_joined=76984, complete_input_groups=48139, full_safe_masks_validated=48139,
            original_active_mapping_rows=63733, original_constant_mapping_rows=72756,
            cached_old_Fraction_values=445, original_parent_F64_Fraction_checks=147,
            selected_groups=126, selected_group_checks_started=126, selected_group_checks_completed=126,
            selected_H49_Fraction_values=6174, selected_terminal_Fraction_values=252,
            support_check_batches_started=1, support_check_batches_completed=1, support_checks_completed=3,
            support_center_products=147, support_norm_products=294)
        if any(counts.get(k) != v for k, v in required.items()):
            raise ValueError('complete original identity and selected work coverage required')
        rows = counts.get('selected_comparisons', 0)
        active = counts.get('selected_active_rows_completed', -1)
        constant = counts.get('selected_constant_rows_checked', -1)
        products = counts.get('new_coefficient_products', -1)
        if not 126 <= rows <= 630 or active < 0 or constant < 0 or active+constant != rows:
            raise ValueError('full selected active/constant pairwise coverage required')
        if any(counts.get(k) != active for k in ('selected_active_rows_started', 'saved_dual_words_decoded', 'new_rhs_products')):
            raise ValueError('one saved dual and exact RHS product per active row required')
        if not 0 <= counts.get('selected_strict_rows', -1) <= rows or not 0 <= products <= 126*147 or products % 49:
            raise ValueError('bounded strict metadata and per-block product accounting required')
        support = value.get('support_checks')
        if type(support) is not dict or set(support) != {'box_only', 'R4_only', 'fixed_dual_split'}:
            raise ValueError('all three frozen support decisions required')
        flags = [item.get('contradiction') if type(item) is dict else None for item in support.values()]
        if any(type(flag) is not bool for flag in flags) or excluded != any(flags):
            raise ValueError('exact support result flags disagree')
        expected = 'EXACT_SINGLETON126_NECESSARY_DOMAIN_EXCLUDED' if excluded else 'FIXED_SAVED_MULTIPLIER_NOT_PROVEN'
        if value.get('status') != expected:
            raise ValueError('proof status inconsistent with fixed support checks')
    return complete, unmatched
