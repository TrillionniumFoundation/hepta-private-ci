"""One J-only dyadic proxy proposal and an exact original-word slope filter.

All five real columns are retained for attribution and diagnostics. Only J
selects the direction and controls the word-linear filter. No QP or H floor
is applied. Conditional adjoints are not hard-generator derivatives.
"""
import json
import sw_contract as R
import word_direction as W


def propose(point, replays, old_weight, *, retain, check):
    import numpy as np
    import gc_contract as C
    from eg_replay_sum import aggregate_column
    from eg_sources import pin
    shape = tuple(point['shared_projection']['shape'])
    if (len(shape) != 2 or shape[0] != 768 or not 1 <= shape[1] <= R.MAX_D
            or type(old_weight) is not bytes or len(old_weight) != 4 * 768 * shape[1]
            or pin(old_weight) != {k: point['shared_projection'][k] for k in ('bytes', 'sha256')}
            or type(replays) is not dict or set(replays) != set(R.COLUMNS)):
        raise ValueError('Five complete real R pairs at the one shared-W baseline')
    count = 768 * shape[1]
    before = np.frombuffer(old_weight, dtype='<f4').reshape(shape)
    if not np.isfinite(before).all(): raise ValueError('Finite actual original W')
    records = 0; metadata_bytes = 0
    def keep(label, value):
        nonlocal records
        check(); records += 1
        if records > R.DIRECTION_CAPTURE_CAP:
            raise ValueError('Fixed complete direction-capture count')
        return C.keep(retain, label, value)
    def exact_keep(label, value):
        nonlocal metadata_bytes
        projected = W.exact_projection(value)
        raw = json.dumps(projected, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')
        metadata_bytes += len(raw)
        if (len(raw) > R.DIRECTION_METADATA_RECORD_CAP
                or metadata_bytes > R.DIRECTION_METADATA_TOTAL_CAP):
            raise ValueError('Complete exact scalar records exceed their fixed budget')
        return keep(label, projected)
    summaries = []; original_columns = []
    keep('sw.proposal.request', {'profile': R.PROFILE, 'rule': R.PROPOSAL,
        'step': R.STEP, 'old_W_f32le': old_weight, 'shape': shape,
        'point_run_identity': point['run_identity'], 'five_R_inputs': replays,
        'additional_context_average': False, 'direction_columns': ('J',),
        'quality_columns_role': 'retained attribution and diagnostics only',
        'hard_gradient_claim': False})
    for name in R.COLUMNS:
        check()
        full = aggregate_column(point, name, replays[name], retain=retain, check=check)
        value = full['value']
        if (value['parameter'] != R.PARAMETER or tuple(value['shape']) != shape
                or value['point_source_manifest_sha256'] != R.SAME_POINT_SOURCE
                or value['point_run_identity'] != point['run_identity']):
            raise ValueError('Every original column is the same actual global N2 point')
        original_columns.append(value['gradient_f64le'])
        summaries.append({'column': name, 'source': full['receipt'],
            'gradient_words': value['gradient_words'], 'R_journals': value['R_journals'],
            'used_for_direction': name == 'J'})
    if R.COLUMNS[0] != 'J' or len(original_columns) != 5:
        raise ValueError('The one predeclared J column and four diagnostic columns')
    keep('sw.word_proxy.request', {'column': 'J', 'gradient_f64le': original_columns[0],
        'original_column_receipt': summaries[0]['source'], 'coordinates': count})
    proxy = W.proxy_column(original_columns[0], count, check=check)
    proxy_ack = keep('sw.word_proxy.return', dict(proxy, column='J'))
    actual_slopes = None; slope_ack = None; direction_ack = None
    raw = old_weight; filter_passed = False
    if proxy['all_zero']:
        status = 'HOLD_ZERO_CONDITIONAL_J'
        cast_ack = keep('sw.proposal.unmodified_W.return', {'old_W_f32le': old_weight,
            'shape': shape, 'status': status, 'J_proxy_return': proxy_ack,
            'global_stationarity_claimed': False})
    else:
        check()
        direction = np.frombuffer(proxy['proxy_i32le'], dtype='<i4').astype('<f8').reshape(shape)
        direction = np.asarray(direction / W.PROXY_SCALE, dtype='<f8', order='C')
        common = max(1.0, float(np.max(np.abs(direction), initial=0.0)))
        direction = np.asarray(direction / common, dtype='<f8', order='C')
        direction_ack = keep('sw.proposal.direction.return', {'direction': direction,
            'common_f64_scale': common, 'J_proxy_return': proxy_ack,
            'ordered_sources': tuple(summaries), 'direction_columns': ('J',),
            'original_word_J_slope_checked_at_actual_F32_displacement': True})
        if not np.isfinite(direction).all() or common != 1.0:
            raise ValueError('Complete finite dyadic J direction with original fixed scale')
        trial64 = np.asarray(before.astype('<f8') + R.STEP * direction, dtype='<f8', order='C')
        keep('sw.proposal.before_cast.return', {'trial_f64': trial64, 'direction_receipt': direction_ack})
        with np.errstate(over='ignore', invalid='ignore'):
            trial32 = np.asarray(trial64, dtype='<f4', order='C')
        raw = trial32.tobytes(order='C')
        cast_ack = keep('sw.proposal.actual_trial_W.return', {'actual_W_f32le': raw,
            'actual_W_words': pin(raw), 'shape': shape,
            'cast': 'actual F64 operation then F32; not an IEEE derivative'})
        if not np.isfinite(trial32).all(): raise ValueError('Complete nonfinite F32 cast retained')
        exact_keep('sw.original_word_slopes.request', {'original_columns': tuple(summaries),
            'old_W': pin(old_weight), 'actual_trial_W_return': cast_ack,
            'coordinates': count, 'complete_inputs_previously_retained': True,
            'only_J_sign_used_for_candidate_filter': True})
        actual_slopes = W.exact_actual_slopes(tuple(original_columns), old_weight, raw, count,
                                              check=check, retain_block=exact_keep)
        slope_ack = exact_keep('sw.original_word_slopes.return', actual_slopes)
        filter_passed = (actual_slopes['word_change']
                         and actual_slopes['exact_original_word_slopes'][0] > 0)
        status = ('CANDIDATE' if filter_passed else 'NO_WORD_CHANGE' if raw == old_weight
                  else 'HOLD_CONDITIONAL_J_WORD_SLOPE')
    result = {'schema': 'ndu.shared-W.one-proposal.v1', 'status': status,
        'rule': R.PROPOSAL, 'parameter': R.PARAMETER, 'shape': shape, 'step': R.STEP,
        'old_W_words': pin(old_weight), 'trial_W_words': pin(raw),
        'trial_W_f32le': raw, 'trial_return': cast_ack,
        'point_source_manifest_sha256': R.SAME_POINT_SOURCE,
        'point_run_identity': point['run_identity'], 'column_sources': tuple(summaries),
        'J_proxy_return': proxy_ack, 'direction_receipt': direction_ack,
        'conditional_actual_delta_slopes': None if actual_slopes is None else W.exact_projection(actual_slopes),
        'conditional_actual_delta_slopes_receipt': slope_ack,
        'exact_original_word_J_strict_filter_passed': bool(filter_passed),
        'H_slopes_used_as_filter': False, 'H_columns_used_for_direction': False,
        'proxy_Gram_calls': 0, 'direction_QP_calls': 0,
        'sign_tests_used_to_choose_step_or_weights': False, 'sign_filter_used_only_to_skip_trial': True,
        'only_shared_W_changed': True, 'checkpoint_or_installed_model_overwritten': False,
        'accepted': False, 'hard_improvement_or_common_ascent_claimed': False,
        'new_direction_records_before_complete_return': records,
        'new_exact_metadata_bytes': metadata_bytes,
        'conditional_word_linear_filter_not_hard_J_improvement_proof': True}
    receipt = keep('sw.proposal.complete_return', result)
    return {'value': result, 'receipt': receipt}
