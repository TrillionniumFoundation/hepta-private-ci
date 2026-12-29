"""One predeclared conditional-gradient proposal; no line search or solver.

All five shared-W columns are consumed. Their blend is not asserted to be a
common ascent direction for the conditional or the actual hard objective.
"""
import sw_contract as R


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
    before = np.frombuffer(old_weight, dtype='<f4').reshape(shape)
    if not np.isfinite(before).all(): raise ValueError('Finite actual original W')
    gradient_rows = []; summaries = []; direction = np.zeros(shape, dtype='<f8')
    C.keep(retain, 'sw.proposal.request', {'profile': R.PROFILE, 'rule': R.PROPOSAL,
        'step': R.STEP, 'old_W_f32le': old_weight, 'shape': shape,
        'point_run_identity': point['run_identity'], 'five_R_inputs': replays,
        'additional_context_average': False, 'hard_gradient_claim': False})
    for name in R.COLUMNS:
        check()
        full = aggregate_column(point, name, replays[name], retain=retain, check=check)
        value = full['value']
        if (value['parameter'] != R.PARAMETER or tuple(value['shape']) != shape
                or value['point_source_manifest_sha256'] != R.SAME_POINT_SOURCE
                or value['point_run_identity'] != point['run_identity']):
            raise ValueError('Every column is the same actual global N2 point')
        g = np.frombuffer(value['gradient_f64le'], dtype='<f8').reshape(shape)
        scale = max(1.0, float(np.max(np.abs(g), initial=0.0)))
        term = np.asarray(g / scale, dtype='<f8', order='C')
        term_ack = C.keep(retain, 'sw.proposal.normalized_column.return', {
            'column': name, 'original_column_receipt': full['receipt'], 'scale': scale, 'term': term})
        if not np.isfinite(term).all(): raise ValueError('Retained nonfinite proposal term')
        direction = np.asarray(direction + term, dtype='<f8', order='C')
        C.keep(retain, 'sw.proposal.partial_sum.return', {'column': name, 'sum': direction})
        gradient_rows.append(g)
        summaries.append({'column': name, 'source': full['receipt'],
            'gradient_words': value['gradient_words'], 'R_journals': value['R_journals'],
            'scale': scale, 'normalized_return': term_ack})
    direction = np.asarray(direction / 5.0, dtype='<f8', order='C')
    scale = max(1.0, float(np.max(np.abs(direction), initial=0.0)))
    direction = np.asarray(direction / scale, dtype='<f8', order='C')
    ack = C.keep(retain, 'sw.proposal.direction.return', {'direction': direction,
        'common_scale': scale, 'ordered_sources': tuple(summaries)})
    if not np.isfinite(direction).all(): raise ValueError('Retained nonfinite direction')
    trial64 = np.asarray(before.astype('<f8') + R.STEP * direction, dtype='<f8', order='C')
    C.keep(retain, 'sw.proposal.before_cast.return', {'trial_f64': trial64, 'direction_receipt': ack})
    with np.errstate(over='ignore', invalid='ignore'):
        trial32 = np.asarray(trial64, dtype='<f4', order='C')
    raw = trial32.tobytes(order='C')
    cast_ack = C.keep(retain, 'sw.proposal.actual_trial_W.return', {'actual_W_f32le': raw,
        'actual_W_words': pin(raw), 'shape': shape, 'cast': 'F64 trial to F32; not an IEEE derivative'})
    if not np.isfinite(trial32).all(): raise ValueError('Complete nonfinite cast retained; no trial')
    delta = np.asarray(trial32.astype('<f8') - before.astype('<f8'), dtype='<f8', order='C')
    slopes = tuple(float(np.sum(g * direction, dtype=np.float64)) for g in gradient_rows)
    actual_slopes = tuple(float(np.sum(g * delta, dtype=np.float64)) for g in gradient_rows)
    C.keep(retain, 'sw.proposal.conditional_slopes.return', {
        'columns': R.COLUMNS, 'direction_dot': slopes, 'actual_word_delta_dot': actual_slopes,
        'actual_delta': delta, 'uniform_error_bounds': None, 'hard_ascent_proved': False})
    if not np.isfinite(np.asarray(slopes + actual_slopes)).all():
        raise ValueError('Retained nonfinite diagnostics')
    result = {'schema': 'ndu.shared-W.one-proposal.v1', 'status':
        'NO_WORD_CHANGE' if raw == old_weight else 'CANDIDATE', 'rule': R.PROPOSAL,
        'parameter': R.PARAMETER, 'shape': shape, 'step': R.STEP,
        'old_W_words': pin(old_weight), 'trial_W_words': pin(raw),
        'trial_W_f32le': raw, 'trial_return': cast_ack,
        'point_source_manifest_sha256': R.SAME_POINT_SOURCE,
        'point_run_identity': point['run_identity'], 'column_sources': tuple(summaries),
        'conditional_direction_slopes': slopes, 'conditional_actual_delta_slopes': actual_slopes,
        'sign_tests_used_to_choose_step_or_weights': False,
        'only_shared_W_changed': True, 'checkpoint_or_installed_model_overwritten': False,
        'accepted': False, 'hard_improvement_or_common_ascent_claimed': False}
    receipt = C.keep(retain, 'sw.proposal.complete_return', result)
    return {'value': result, 'receipt': receipt}
