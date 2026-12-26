"""Exact norm bounds on a fixed candidate and fixed saved-SVD dual witness."""
import hashlib
import json
import math
import struct
from fractions import Fraction as F
from pathlib import Path

from candidate_worker import integer_rows, i149
from modular_cloud_binding import factors

# Counts include the listed exact integer products/squares and three NumPy products.
# Rational reductions, error-bound arithmetic, casts, roots and hashing are timed,
# but are not falsely counted as machine FLOPs.
CAPS = {'exact_integer_product_terms': 3713217, 'numpy_matmul_calls': 3,
        'numpy_matmul_scalar_product_terms': 2044416, 'svd_calls': 0}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def experiment(np, original, save, event, budget, q):
    counts, returns = {k: 0 for k in CAPS}, {k: 0 for k in CAPS}

    def begin(label, n):
        budget()
        require(counts['exact_integer_product_terms'] + n <= CAPS['exact_integer_product_terms'], 'exact_product_cap')
        counts['exact_integer_product_terms'] += n
        event('EXACT_BEGIN', {'label': label, 'terms': n}, sync=True)

    def end(label, n):
        returns['exact_integer_product_terms'] += n
        event('EXACT_RETURN', {'label': label, 'terms': n}, sync=True)

    def mm(label, a, b):
        budget()
        n = int(a.shape[0] * a.shape[1] * b.shape[1])
        require(a.ndim == b.ndim == 2 and a.shape[1] == b.shape[0], 'numpy_shape')
        require(counts['numpy_matmul_calls'] < CAPS['numpy_matmul_calls'] and
                counts['numpy_matmul_scalar_product_terms'] + n <= CAPS['numpy_matmul_scalar_product_terms'], 'numpy_cap')
        counts['numpy_matmul_calls'] += 1
        counts['numpy_matmul_scalar_product_terms'] += n
        event('MATMUL_BEGIN', {'label': label, 'a': list(a.shape), 'b': list(b.shape), 'dtype': str(a.dtype), 'terms': n}, sync=True)
        v = a @ b
        require(bool(np.isfinite(v).all()), 'finite_numpy_product')
        returns['numpy_matmul_calls'] += 1
        returns['numpy_matmul_scalar_product_terms'] += n
        event('MATMUL_RETURN', {'label': label}, sync=True)
        return v

    def exact_mm(label, rows, columns):
        width = len(rows[0])
        require(all(len(x) == width for x in rows + columns), 'exact_shape')
        n = len(rows) * len(columns) * width
        begin(label, n)
        result = []
        for row in rows:
            values = []
            for j, column in enumerate(columns):
                if j % 16 == 0:
                    budget()
                values.append(sum(a * b for a, b in zip(row, column)))
            result.append(values)
        end(label, n)
        return result

    def square_sum(label, values):
        begin(label, len(values))
        v = sum(x * x for x in values)
        end(label, len(values))
        return v

    def exact_save(name, rows, exponent):
        save(name, {'shape': [len(rows), len(rows[0])], 'scale': '2^-' + str(exponent),
                    'integer_rows': [[str(x) for x in row] for row in rows]})

    def rational(value):
        return {'numerator': str(value.numerator), 'denominator': str(value.denominator), 'display': float(value)}

    try:
        head_manifest = json.loads(original['head_manifest'])
        head, head_root = {}, Path(q['head_original_root'])
        for item in head_manifest['tensors']:
            blobs = []
            for part in item['parts']:
                raw = (head_root / part['name']).read_bytes()
                require(len(raw) == part['bytes'] and hashlib.sha256(raw).hexdigest() == part['sha256']
                        and part['offset'] == sum(map(len, blobs)), 'original_head_part')
                blobs.append(raw)
            raw = b''.join(blobs)
            require(len(raw) == item['bytes'] and hashlib.sha256(raw).hexdigest() == item['sha256'], 'original_head_tensor')
            head[item['name']] = raw
        require(sum(map(len, head.values())) == 2384908, 'complete_head_byte_extent')
        old = Path(q['candidate_actual_root'])
        old_result = json.loads((old / 'RESULT.json').read_bytes())
        require(old_result['status'] == 'COMPLETED_CANDIDATE_DIAGNOSTIC' and not old_result['quality_qualified'], 'original_candidate_status')
        saved = {}
        for name in ('CURRENT', 'PARENT'):
            value = json.loads((old / (name + '_RESPONSE_EXACT.json')).read_bytes())
            require(value['shape'] == [4, 504] and value['scale'] == '2^-447', 'response_shape_scale')
            saved[name] = [[int(x) for x in row] for row in value['integer_rows']]
        original_columns = integer_rows(original['scorer1_packed'], 504, 768)
        columns = original_columns[224:] + original_columns[:224]
        base = integer_rows(head['base_scorer_1_rows'], 4, 768)
        parent = integer_rows(head['parent_scorer_1'][:12288], 4, 768)
        offset = [[base[r][j] - parent[r][j] for j in range(768)] for r in range(4)]
        offset_response = exact_mm('BASE_MINUS_ACTUAL_PARENT_K', offset, columns)
        target = [saved['PARENT'][r][:280] + saved['CURRENT'][r][280:] for r in range(4)]
        residual = [[(offset_response[r][j] << 149) + target[r][j] for j in range(504)] for r in range(4)]
        exact_save('ANCHOR_RELATIVE_TARGET_EXACT.json', residual, 447)
        rf64 = np.array([[float(F(v, 1 << 447)) for v in row] for row in residual], dtype=np.float64)
        vt = np.frombuffer((old / 'SVD_VT.f64le').read_bytes(), dtype='<f8').reshape(504, 504)
        s = np.frombuffer((old / 'SVD_S.f64le').read_bytes(), dtype='<f8')
        require(s.shape == (504,) and bool(np.isfinite(vt).all() and np.isfinite(s).all() and (s > 0).all()), 'fixed_saved_svd')
        # Exactly one fixed witness, no alternative or witness search.
        y = mm('SAVED_SVD_DUAL_BACK', mm('SAVED_SVD_DUAL_RIGHT', rf64, vt.T) / (s * s), vt)
        save('DUAL_WITNESS_F64.f64le', np.ascontiguousarray(y, dtype='<f8').tobytes(), {'shape': [4, 504], 'dtype': '<f8'})
        ratios = [float(v).as_integer_ratio() for v in y.flat]
        exponent = max(d.bit_length() - 1 for _, d in ratios)
        yi_flat = [n << (exponent - (d.bit_length() - 1)) for n, d in ratios]
        yi = [yi_flat[r * 504:(r + 1) * 504] for r in range(4)]
        exact_save('DUAL_WITNESS_EXACT.json', yi, exponent)
        z = exact_mm('EXACT_DUAL_K_TRANSPOSE', yi, [list(v) for v in zip(*columns)])
        exact_save('DUAL_K_TRANSPOSE_EXACT.json', z, exponent + 149)
        begin('EXACT_DUAL_NUMERATOR', 2016)
        numerator = sum(yi[r][j] * residual[r][j] for r in range(4) for j in range(504))
        end('EXACT_DUAL_NUMERATOR', 2016)
        z_squared = square_sum('EXACT_DUAL_DENOMINATOR_SQUARED', [v for row in z for v in row])
        numerator_squared = square_sum('EXACT_DUAL_NUMERATOR_SQUARED', [numerator])
        require(z_squared > 0, 'nonzero_dual_denominator')
        dual_squared = F(numerator_squared, z_squared << 596)
        # Additional fixed approximate-contract lower bound, epsilon=1/1000.
        y_squared = square_sum('EXACT_DUAL_WITNESS_SQUARED', yi_flat)
        ceil_y = math.isqrt(y_squared) + (math.isqrt(y_squared) ** 2 != y_squared)
        ceil_z = math.isqrt(z_squared) + (math.isqrt(z_squared) ** 2 != z_squared)
        approximate_numerator = max(F(0), F(abs(numerator), 1 << (exponent + 447)) - F(ceil_y, 1000 * (1 << exponent)))
        approximate_lower = approximate_numerator / F(ceil_z, 1 << (exponent + 149))
        parent_norms = {}
        for name in ('parent_scorer_1', 'parent_scorer_3', 'parent_act_head_2'):
            values = [i149(w[0]) for w in struct.iter_unpack('<I', head[name])]
            for start in range(0, len(values), 8192):
                budget()
            parent_norms[name] = F(square_sum('PARENT_NORM_' + name, values), 1 << 298)
        packet = (old / 'CANDIDATE_RANK4.safetensors').read_bytes()
        ff = factors(packet)
        a = integer_rows(ff['model.scorer.1.A']['bytes'], 4, 768)
        b = integer_rows(ff['model.scorer.1.B']['bytes'], 4, 4)
        begin('EXACT_CANDIDATE_BA_AND_ABSOLUTE_SUM', 12288)
        effective, absolute_sums = [], []
        for r in range(4):
            er, sr = [], []
            for j in range(768):
                products = [b[r][i] * a[i][j] for i in range(4)]
                er.append(sum(products) + (offset[r][j] << 149))
                sr.append(sum(map(abs, products)))
            effective.append(er); absolute_sums.append(sr)
        end('EXACT_CANDIDATE_BA_AND_ABSOLUTE_SUM', 12288)
        exact_save('CANDIDATE_IDEAL_EFFECTIVE_MINUS_PARENT_EXACT.json', effective, 298)
        ideal_squared = F(square_sum('CANDIDATE_IDEAL_NORM', [v for row in effective for v in row]), 1 << 596)
        u, eta = F(1, 1 << 24), F(1, 1 << 149)
        gamma = 8 * u / (1 - 8 * u)
        max_error = F(0)
        for r in range(4):
            budget()
            for j in range(768):
                abs_sum, abs_base = F(absolute_sums[r][j], 1 << 298), F(abs(base[r][j]), 1 << 149)
                require(abs_sum < 2 ** 120 and abs_base < 2 ** 120, 'no_F32_dot_or_base_add_overflow')
                error = (1 + u) * (gamma * abs_sum + 8 * eta / (1 - 8 * u)) + u * (abs_base + abs_sum) + eta / 2
                max_error = max(max_error, error)
        error_frobenius_squared_upper = 3072 * max_error * max_error
        a32 = np.frombuffer(ff['model.scorer.1.A']['bytes'], dtype='<f4').reshape(4, 768)
        b32 = np.frombuffer(ff['model.scorer.1.B']['bytes'], dtype='<f4').reshape(4, 4)
        base32 = np.frombuffer(head['base_scorer_1_rows'], dtype='<f4').reshape(4, 768)
        cpu_weight = base32 + mm('NUMPY_F32_EFFECTIVE_WEIGHT', b32, a32)
        require(bool(np.isfinite(cpu_weight).all()), 'finite_numpy_effective')
        raw_cpu = np.ascontiguousarray(cpu_weight, dtype='<f4').tobytes()
        save('NUMPY_EFFECTIVE_SCORER1_F32.f32le', raw_cpu, {'shape': [4, 768], 'dtype': '<f4'})
        cpui = integer_rows(raw_cpu, 4, 768)
        cpu_norm_squared = F(square_sum('NUMPY_EFFECTIVE_ACTUAL_PARENT_NORM', [cpui[r][j] - parent[r][j] for r in range(4) for j in range(768)]), 1 << 298)
        layer_squared = parent_norms['parent_scorer_1'] * F(1, 200) ** 2
        global_squared = sum(parent_norms.values()) * F(1, 400) ** 2
        require(counts == returns == CAPS, 'complete_predeclared_operations')
        result = {'schema': 'hepta.rank4-fixed-dual-and-anchor-norm.v1', 'status': 'COMPLETED_NORM_DIAGNOSTIC',
            'exact_dual_lower_bound_squared': rational(dual_squared), 'exact_dual_lower_bound_display': math.sqrt(float(dual_squared)),
            'approximate_contract_epsilon': '1/1000', 'approximate_contract_lower_bound': rational(approximate_lower),
            'parent_norm_squared': {k: rational(v) for k, v in parent_norms.items()},
            'layer_budget_squared': rational(layer_squared), 'global_budget_squared': rational(global_squared),
            'exact_contract_ideal_weight_budget_infeasible': dual_squared > layer_squared,
            'approximate_contract_ideal_weight_budget_infeasible': approximate_lower ** 2 > layer_squared,
            'candidate_ideal_parent_difference_squared': rational(ideal_squared),
            'candidate_conditional_F32_rounding_max_coordinate': rational(max_error),
            'candidate_conditional_F32_rounding_frobenius_squared_upper': rational(error_frobenius_squared_upper),
            'candidate_coarse_rounding_robust_layer_rejection': ideal_squared > 1 and error_frobenius_squared_upper < F(1, 1000000) and layer_squared < F(1, 100),
            'candidate_coarse_rounding_robust_global_rejection': ideal_squared > 1 and error_frobenius_squared_upper < F(1, 1000000) and global_squared < F(1, 100),
            'numpy_CPU_effective_delta_squared': rational(cpu_norm_squared),
            'numpy_CPU_layer_relative_l2_display': math.sqrt(float(cpu_norm_squared / parent_norms['parent_scorer_1'])),
            'numpy_CPU_layer_budget_rejected': cpu_norm_squared > layer_squared,
            'numpy_CPU_global_budget_rejected_by_selected_layer_alone': cpu_norm_squared > global_squared,
            'Pocket4_ROCm_execution_equivalence_claimed': False, 'new_full_model_forward': 0, 'new_training': 0,
            'new_candidate_search': 0, 'new_svd': 0, 'new_HIA': 0, 'production_mutation': 0,
            'rounding_bound_conditions': 'ordinary IEEE F32 nearest-even products/sums with gradual underflow, at most 8 rounding operations per 4-term dot and one rounded base addition; no reduced-precision products, no overflow',
            'universal_machine_weight_infeasibility_claimed': False,
            'operation_attempts': counts, 'operation_returns': returns}
        return result
    finally:
        save('OPERATIONS.json', {'attempts': counts, 'returned': returns, 'caps': CAPS,
            'count_scope': 'listed exact products/squares and NumPy products only; not FLOPs or total arithmetic',
            'no_search_retry_or_new_svd': True})
