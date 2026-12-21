"""Strict completion and bounded work parsing for one prefix witness scan."""


def inspect_result(value, protocol):
    if type(value) is not dict:
        raise ValueError('RESULT must be a JSON object')
    completed,exit_code,counts=(value.get(k) for k in ('scientific_completed','exit_code','counts'))
    if type(completed) is not bool or type(exit_code) is not int:
        raise ValueError('boolean completion and non-boolean integer exit code required')
    if type(counts) is not dict or any(type(k) is not str or type(v) is not int or v < 0 for k,v in counts.items()):
        raise ValueError('counts must map strings to nonnegative non-boolean integers')
    unmatched=[]
    for name,started in counts.items():
        if name.endswith('_started') and counts.get(name[:-8]+'_completed') != started:
            unmatched.append(dict(started=name,started_value=started,completed=name[:-8]+'_completed',
                                  completed_value=counts.get(name[:-8]+'_completed')))
    complete=completed and exit_code == 0
    if complete:
        n=counts.get('group_checks_completed',0);found=value.get('witness_found')
        if type(found) is not bool or not 1 <= n <= protocol['maximum_groups_checked']:
            raise ValueError('bounded prefix and boolean witness result required')
        if not found and n != protocol['maximum_groups_checked']:
            raise ValueError('inconclusive result must finish the frozen prefix')
        required={'witness_analysis_started':1,'witness_analysis_completed':1,
                  'group_checks_started':n,'exact_Q_endpoint_forms_started':6*n,
                  'exact_Q_endpoint_forms_completed':6*n,'exact_Q_product_terms':294*n,
                  'metadata_rows_joined':protocol['states'],'complete_groups_validated':protocol['complete_input_groups']}
        if any(counts.get(k) != v for k,v in required.items()):
            raise ValueError('missing exact prefix work coverage')
        pairs=counts.get('safe_action_pairs_completed',0)
        if not n <= pairs <= 5*n or counts.get('safe_action_pairs_started') != pairs or counts.get('endpoint_margin_comparisons') != 2*pairs:
            raise ValueError('incomplete or inconsistent allowed-action comparisons')
        expected='EXACT_REAL_PROTECTED_LINE_EXCLUDED' if found else 'FROZEN_PREFIX_INCONCLUSIVE'
        if value.get('status') != expected:
            raise ValueError('completion status does not match witness result')
        if found and (type(value.get('first_witness_prefix_position')) is not int or value['first_witness_prefix_position'] != n-1):
            raise ValueError('first witness must be the last actually checked prefix group')
    return complete,unmatched
