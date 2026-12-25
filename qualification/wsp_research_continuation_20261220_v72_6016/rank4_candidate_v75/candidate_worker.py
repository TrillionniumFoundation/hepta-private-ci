"""One fixed SVD construction and exact dyadic stored-factor diagnostics.

No full model, autograd, production loader, new data or search is invoked.
"""
import hashlib
import json
import math
import struct
from fractions import Fraction

from modular_cloud_binding import factors

CAPS = {'svd_calls': 1, 'exact_integer_product_terms': 3112704,
        'numpy_matmul_calls': 589, 'numpy_matmul_scalar_product_terms': 531657984}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def i149(word):
    exponent, mantissa = (word >> 23) & 255, word & 0x7fffff
    require(exponent != 255, 'finite_original_F32_word')
    value = mantissa if exponent == 0 else ((1 << 23) | mantissa) << (exponent - 1)
    return -value if word >> 31 else value


def integer_rows(raw, rows, columns):
    require(len(raw) == rows * columns * 4, 'exact_F32_array_extent')
    words = [i149(w[0]) for w in struct.iter_unpack('<I', raw)]
    return [words[i * columns:(i + 1) * columns] for i in range(rows)]


def dyadic_float(value, negative_exponent):
    return float(Fraction(value, 1 << negative_exponent))


def safetensors_packet(original, a_raw, b_raw):
    entries = factors(original)
    entries['model.scorer.1.A'] = {'shape': [4, 768], 'bytes': a_raw}
    entries['model.scorer.1.B'] = {'shape': [4, 4], 'bytes': b_raw}
    header = {'__metadata__': {'format': 'pt', 'execution_scope':
        'ISOLATED_DIAGNOSTIC_RANK4_NOT_PRODUCTION_PROFILE',
        'original_adapter_sha256': hashlib.sha256(original).hexdigest()}}
    payload = bytearray()
    for name, item in sorted(entries.items()):
        start = len(payload)
        payload.extend(item['bytes'])
        header[name] = {'dtype': 'F32', 'shape': item['shape'],
                        'data_offsets': [start, len(payload)]}
    raw_header = json.dumps(header, sort_keys=True, separators=(',', ':')).encode()
    raw_header += b' ' * (-len(raw_header) % 8)
    return struct.pack('<Q', len(raw_header)) + raw_header + bytes(payload)


def experiment(np, original, save, event, budget):
    counts = {key: 0 for key in CAPS}
    returns = {key: 0 for key in CAPS}

    def reserve(name, value):
        require(type(value) is int and value >= 0, 'logical_operation_count')
        require(counts[name] + value <= CAPS[name], 'fixed_operation_cap:' + name)
        counts[name] += value

    def mm(label, a, b):
        budget()
        require(a.ndim == b.ndim == 2 and a.shape[1] == b.shape[0], 'matmul_shape')
        terms = int(a.shape[0] * a.shape[1] * b.shape[1])
        reserve('numpy_matmul_calls', 1)
        reserve('numpy_matmul_scalar_product_terms', terms)
        event('MATMUL_BEGIN', {'label': label, 'a': list(a.shape), 'b': list(b.shape),
                              'dtype': str(a.dtype), 'scalar_product_terms': terms})
        result = a @ b
        require(bool(np.isfinite(result).all()), 'finite_matmul:' + label)
        returns['numpy_matmul_calls'] += 1
        returns['numpy_matmul_scalar_product_terms'] += terms
        event('MATMUL_RETURN', {'label': label})
        return result

    def exact_mm(label, a_rows, b_columns):
        inner = len(a_rows[0])
        require(all(len(row) == inner for row in a_rows) and
                all(len(col) == inner for col in b_columns), 'exact_matrix_shape')
        output = []
        for i, row in enumerate(a_rows):
            budget()
            terms = inner * len(b_columns)
            reserve('exact_integer_product_terms', terms)
            event('EXACT_ROW_BEGIN', {'label': label, 'row': i, 'product_terms': terms})
            values = []
            for j, col in enumerate(b_columns):
                if j % 16 == 0:
                    budget()
                values.append(sum(x * y for x, y in zip(row, col)))
                returns['exact_integer_product_terms'] += inner
            output.append(values)
            event('EXACT_ROW_RETURN', {'label': label, 'row': i})
        return output

    def exact_save(name, rows, exponent):
        save(name, {'shape': [len(rows), len(rows[0])], 'scale': '2^-' + str(exponent),
                    'integer_rows': [[str(v) for v in row] for row in rows]})

    def arr(name, array):
        require(array.dtype.kind == 'f' and bool(np.isfinite(array).all()), 'finite_saved_array')
        dtype = '<f4' if array.dtype.itemsize == 4 else '<f8'
        raw = np.ascontiguousarray(array, dtype=dtype).tobytes()
        save(name, raw, {'shape': list(array.shape), 'dtype': dtype})

    try:
        packed = original['scorer1_packed']
        original_columns = integer_rows(packed, 504, 768)
        columns = original_columns[224:] + original_columns[:224]
        x32 = np.frombuffer(packed, dtype='<f4').reshape(72, 7, 768)
        require(bool(np.isfinite(x32).all()), 'finite_original_inputs')
        k = np.concatenate((x32[32:], x32[:32]), axis=0).reshape(504, 768).T.astype(np.float64)
        ff = {key: factors(original[key + '_adapter']) for key in ('current', 'parent')}
        aa32 = {key: np.frombuffer(ff[key]['model.scorer.1.A']['bytes'], dtype='<f4').reshape(2, 768)
                for key in ff}
        bb32 = {key: np.frombuffer(ff[key]['model.scorer.1.B']['bytes'], dtype='<f4').reshape(4, 2)
                for key in ff}
        aa_int = {key: integer_rows(ff[key]['model.scorer.1.A']['bytes'], 2, 768) for key in ff}
        bb_int = {key: integer_rows(ff[key]['model.scorer.1.B']['bytes'], 4, 2) for key in ff}
        base_inner = {key: exact_mm(key + '_A_K', aa_int[key], columns) for key in ('current', 'parent')}
        base_outer = {key: exact_mm(key + '_B_A_K', bb_int[key], list(zip(*base_inner[key])))
                      for key in ('current', 'parent')}
        for key in base_inner:
            exact_save(key.upper() + '_INNER_EXACT.json', base_inner[key], 298)
            exact_save(key.upper() + '_RESPONSE_EXACT.json', base_outer[key], 447)
        c = np.array([[dyadic_float(v, 298) for v in row] for row in base_inner['current']], dtype=np.float64)
        p = np.array([[dyadic_float(v, 298) for v in row] for row in base_inner['parent']], dtype=np.float64)
        target = np.zeros((4, 504), dtype=np.float64)
        target[:2, :280], target[2:, :280] = -c[:, :280], p[:, :280]
        f0 = np.concatenate((aa32['current'], np.zeros((2, 768), dtype=np.float32)), axis=0)
        bar32 = np.concatenate((bb32['current'], bb32['parent']), axis=1)
        bar = bar32.astype(np.float64)
        arr('TARGET_DELTA_F64.f64le', target)
        reserve('svd_calls', 1)
        event('SVD_BEGIN', {'shape': [768, 504], 'full_matrices': False,
                            'truncation': False, 'retry_or_alternative': False}, sync=True)
        u, s, vt = np.linalg.svd(k, full_matrices=False)
        require(u.shape == (768, 504) and s.shape == (504,) and vt.shape == (504, 504), 'svd_shapes')
        require(bool(np.isfinite(u).all() and np.isfinite(s).all() and np.isfinite(vt).all())
                and bool((s > 0).all()), 'positive_finite_numeric_singular_values')
        returns['svd_calls'] += 1
        event('SVD_RETURN', {'singular_values': 504}, sync=True)
        arr('SVD_U.f64le', u)
        arr('SVD_S.f64le', s)
        arr('SVD_VT.f64le', vt)
        reconstruction = mm('SVD_RECONSTRUCT', u * s, vt)
        orth_u = mm('SVD_U_ORTHOGONALITY', u.T, u) - np.eye(504)
        orth_v = mm('SVD_V_ORTHOGONALITY', vt, vt.T) - np.eye(504)
        delta = mm('DELTA_TO_FEATURE_SPACE', mm('TARGET_TO_RIGHT_SINGULAR', target, vt.T) / s, u.T)
        f64 = f0.astype(np.float64) + delta
        require(bool(np.isfinite(f64).all()), 'finite_candidate_F64')
        f32 = f64.astype(np.float32)
        require(bool(np.isfinite(f32).all()), 'finite_candidate_F32')
        arr('DELTA_FACTOR_F64.f64le', delta)
        arr('CANDIDATE_FACTOR_F64.f64le', f64)
        arr('CANDIDATE_FACTOR_F32.f32le', f32)
        arr('FIXED_B_JOIN_F32.f32le', bar32)
        residual = mm('F64_FACTOR_CONSTRAINT', delta, k) - target
        rowspace_residual = delta - mm('DELTA_ROWSPACE_BACK', mm('DELTA_ROWSPACE', delta, u), u.T)
        delta_effective = mm('F64_EFFECTIVE_DELTA', bar, delta)
        current_effective = mm('CURRENT_EFFECTIVE_F64', bb32['current'].astype(np.float64), aa32['current'].astype(np.float64))
        stored_effective = mm('STORED_EFFECTIVE_F64', bar, f32.astype(np.float64))
        f64_response = mm('F64_TWO_STAGE_RESPONSE', bar, mm('F64_FACTOR_RESPONSE', f64, k))
        arr('CANDIDATE_RESPONSE_F64.f64le', f64_response)
        cand_inner = exact_mm('candidate_A_K', integer_rows(f32.astype('<f4').tobytes(), 4, 768), columns)
        cand_outer = exact_mm('candidate_B_A_K', integer_rows(bar32.astype('<f4').tobytes(), 4, 4), list(zip(*cand_inner)))
        exact_save('CANDIDATE_INNER_EXACT.json', cand_inner, 298)
        exact_save('CANDIDATE_RESPONSE_EXACT.json', cand_outer, 447)
        desired = [base_outer['parent'][r][:280] + base_outer['current'][r][280:] for r in range(4)]
        errors = [[cand_outer[r][j] - desired[r][j] for j in range(504)] for r in range(4)]
        exact_save('STORED_RESPONSE_ERROR_EXACT.json', errors, 447)
        group_metrics = {}
        for name, start, end in [('ACT', 0, 280), ('PRICE', 280, 504), ('ALL', 0, 504)]:
            flat = [errors[r][j] for r in range(4) for j in range(start, end)]
            values = [desired[r][j] for r in range(4) for j in range(start, end)]
            maximum = max(abs(v) for v in flat)
            squared = sum(v * v for v in flat)
            reference_squared = sum(v * v for v in values)
            group_metrics[name] = {'entries': len(flat), 'exactly_equal_entries': sum(v == 0 for v in flat),
                'maximum_abs_error_integer': str(maximum), 'maximum_abs_error_scale': '2^-447',
                'maximum_abs_error_display': dyadic_float(maximum, 447),
                'squared_error_integer': str(squared), 'squared_error_scale': '2^-894',
                'l2_error_display': math.sqrt(dyadic_float(squared, 894)),
                'relative_l2_error_display': math.sqrt(float(Fraction(squared, reference_squared))) if reference_squared else None,
                'all_exact_constraints_satisfied': maximum == 0}
        observed = {}
        for name, a, b in [('current_rank2', aa32['current'], bb32['current']),
                           ('parent_rank2', aa32['parent'], bb32['parent']),
                           ('expanded_current_rank4', f0, bar32), ('candidate_rank4', f32, bar32)]:
            rows = []
            for i in range(72):
                inner = mm(name + '_sample_' + str(i) + '_inner', x32[i], a.T)
                rows.append(mm(name + '_sample_' + str(i) + '_outer', inner, b.T))
            value = np.stack(rows)
            arr(name.upper() + '_NUMPY_F32.f32le', value)
            observed[name] = value
        numpy_target = observed['current_rank2'].copy()
        numpy_target[32:] = observed['parent_rank2'][32:]
        numpy_error = observed['candidate_rank4'].astype(np.float64) - numpy_target.astype(np.float64)
        numpy_stats = {}
        for name, start, end in [('PRICE', 0, 32), ('ACT', 32, 72), ('ALL', 0, 72)]:
            left, right = observed['candidate_rank4'][start:end], numpy_target[start:end]
            numpy_stats[name] = {'entries': int(left.size),
                'identical_storage_words': int((left.view('<u4') == right.view('<u4')).sum()),
                'maximum_abs_error': float(np.max(np.abs(numpy_error[start:end]))),
                'l2_error': float(np.linalg.norm(numpy_error[start:end]))}
        packet_records = {}
        for name, a in [('BASELINE_RANK4.safetensors', f0), ('CANDIDATE_RANK4.safetensors', f32)]:
            packet = safetensors_packet(original['current_adapter'], a.astype('<f4').tobytes(), bar32.astype('<f4').tobytes())
            parsed = factors(packet)
            require(parsed['model.scorer.1.A']['bytes'] == a.astype('<f4').tobytes()
                    and parsed['model.scorer.1.B']['bytes'] == bar32.astype('<f4').tobytes(), 'candidate_packet_factor_roundtrip')
            others = [key for key in ff['current'] if key not in ('model.scorer.1.A', 'model.scorer.1.B')]
            require(set(parsed) == set(ff['current']) and all(parsed[key] == ff['current'][key] for key in others),
                    'all_other_adapter_words_and_shapes_unchanged')
            parameters = sum(len(v['bytes']) // 4 for v in parsed.values())
            require(parameters == 3923, 'declared_rank4_parameter_count')
            save(name, packet, {'format': 'safetensors', 'production_load_approved': False})
            packet_records[name] = {'bytes': len(packet), 'sha256': hashlib.sha256(packet).hexdigest(),
                                    'parameters': parameters, 'other_four_factor_words_unchanged': True}
        require(counts == returns == CAPS, 'all_fixed_successful_operation_counts')
        desired64 = np.array([[dyadic_float(v, 447) for v in row] for row in desired], dtype=np.float64)
        original_words = observed['current_rank2'].view('<u4')
        expanded_words = observed['expanded_current_rank4'].view('<u4')
        return {'schema': 'pocket4.fixed-rank4-candidate-diagnostic.v1',
            'status': 'COMPLETED_CANDIDATE_DIAGNOSTIC',
            'svd': {'algorithm': 'numpy.linalg.svd full_matrices=False; no truncation',
                'largest': float(s[0]), 'smallest': float(s[-1]), 'condition_estimate': float(s[0] / s[-1]),
                'standard_threshold_for_description_only': float(max(k.shape) * np.finfo(np.float64).eps * s[0]),
                'rank_above_that_threshold_for_description_only': int((s > max(k.shape) * np.finfo(np.float64).eps * s[0]).sum()),
                'reconstruction_max_abs': float(np.max(np.abs(reconstruction - k))),
                'reconstruction_relative_frobenius': float(np.linalg.norm(reconstruction - k) / np.linalg.norm(k)),
                'U_orthogonality_max_abs': float(np.max(np.abs(orth_u))),
                'V_orthogonality_max_abs': float(np.max(np.abs(orth_v))),
                'exact_real_rank_from_prior_modular_proof': 504,
                'LAPACK_internal_iteration_or_FLOP_count_claimed': False},
            'F64_construction': {'factor_constraint_max_abs': float(np.max(np.abs(residual))),
                'rowspace_projection_max_abs': float(np.max(np.abs(rowspace_residual))),
                'two_stage_response_max_abs_against_exact_target_rounded_F64': float(np.max(np.abs(f64_response - desired64))),
                'factor_max_abs': float(np.max(np.abs(f64))),
                'factor_rounding_max_abs': float(np.max(np.abs(f64 - f32.astype(np.float64)))),
                'effective_edit_frobenius_numeric': float(np.linalg.norm(delta_effective)),
                'stored_effective_change_frobenius_F64_numeric': float(np.linalg.norm(stored_effective - current_effective)),
                'production_effective_weight_norm_gate_evaluated': False,
                'exact_or_machine_optimality_claimed': False},
            'stored_factor_exact_real_response': group_metrics,
            'NumPy_CPU_F32_response': {'groups': numpy_stats,
                'expanded_current_vs_original_identical_words': int((original_words == expanded_words).sum()),
                'expanded_current_vs_original_total_words': int(original_words.size),
                'original_sample_batch_shape': [7, 768], 'original_sample_order': 'PRICE32 then ACT40',
                'base_weight_or_bias_added': False, 'Pocket4_ROCm_equivalence_claimed': False,
                'full_model_forward_claimed': False},
            'packets': packet_records,
            'new_full_model_forward': 0, 'new_training': 0, 'new_HIA': 0, 'new_data': 0,
            'production_mutation': 0, 'quality_qualified': False,
            'actual_real_contract_after_F32_storage_satisfied': group_metrics['ALL']['all_exact_constraints_satisfied'],
            'operation_attempts': counts.copy(), 'operation_returns': returns.copy(),
            'reductions_casts_hashes_and_LAPACK_work_not_in_scalar_product_counter': True}
    finally:
        save('OPERATIONS.json', {'schema': 'rank4-candidate-operation-prefix.v1',
                                'caps': CAPS, 'attempts': counts, 'returns': returns})
