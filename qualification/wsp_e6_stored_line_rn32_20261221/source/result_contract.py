"""Strict complete-result coverage for a single stored-line enclosure."""


def inspect_result(value, protocol):
    if type(value) is not dict:
        raise ValueError('RESULT must be a JSON object')
    completed, exit_code, counts = (value.get(k) for k in ('scientific_completed', 'exit_code', 'counts'))
    if type(completed) is not bool or type(exit_code) is not int:
        raise ValueError('boolean completion and non-boolean integer exit code required')
    if type(counts) is not dict or any(type(k) is not str or type(v) is not int or v < 0 for k, v in counts.items()):
        raise ValueError('counts must map strings to nonnegative non-boolean integers')
    unmatched = []
    for name, started in counts.items():
        if name.endswith('_started') and counts.get(name[:-8]+'_completed') != started:
            unmatched.append(dict(started=name, started_value=started, completed=name[:-8]+'_completed',
                                  completed_value=counts.get(name[:-8]+'_completed')))
    complete = completed and exit_code == 0
    if complete:
        excluded = value.get('strict_stored_image_exclusion')
        if type(excluded) is not bool:
            raise ValueError('boolean strict exclusion result required')
        required = {
            'enclosure_analysis_started': 1, 'enclosure_analysis_completed': 1,
            'coordinate_analyses_started': 147, 'coordinate_analyses_completed': 147,
            'directed_F64_started': 884, 'directed_F64_completed': 884,
            'interval_endpoint_products': 588, 'original_box_endpoints_validated': 294,
            'RN32_endpoint_started': 294, 'RN32_endpoint_completed': 294,
            'score_bound_products': 49, 'linear_score_bounds_started': 1,
            'linear_score_bounds_completed': 1, 'source_F64_Fraction_decodes': 491}
        if any(counts.get(k) != v for k, v in required.items()):
            raise ValueError('missing exact fixed-enclosure work coverage')
        for name, upper in (('original_box_neighbor_probes', 588), ('stored_endpoint_clips', 294)):
            if name not in counts or not 0 <= counts[name] <= upper:
                raise ValueError('bounded lattice operation coverage required')
        expected = 'DECLARED_STORED_LINE_IMAGE_EXCLUDED' if excluded else 'DECLARED_STORED_LINE_BOUND_INCONCLUSIVE'
        if value.get('status') != expected:
            raise ValueError('status does not match the strict bound decision')
        if protocol.get('maximum_coordinate_analyses') != 147 or protocol.get('fixed_group') != 196:
            raise ValueError('frozen dimension and witness identity required')
    return complete, unmatched
