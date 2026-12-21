"""One exact-coefficient, outward-rounded necessary SOCP; no optimization call."""
import hashlib
from fractions import Fraction as F
import numpy as np
import scipy.sparse as sp
import outer_domain


def row_vector(item):
    out = np.zeros(147, dtype='<f8')
    h = np.asarray([float(x) for x in item['h']], dtype='<f8')
    for action, sign in ((item['target'], 1), (item['competitor'], -1)):
        if action in (1, 2, 3):
            out[49*(action-1):49*action] = sign*h
    return out


def compile_problem(compiled, selected, count, write, save, event, budget):
    count['conic_compile_started'] = 1
    event('CONIC_COMPILE_INTENT', old_rows=13165, new_rows=377)
    domain = outer_domain.make(compiled, count)
    old_rhs = []
    rhs_hash = hashlib.sha256()
    for i, rhs in enumerate(compiled['original_active_rhs']):
        if i % 512 == 0:
            budget('original_outward_rhs', i)
        old_rhs.append(outer_domain.directed(rhs, False, count))
        rhs_hash.update(('old|' + str(i) + '|' + str(rhs) + '\n').encode())
    new_dense, new_rhs, mapping = [], [], []
    for i, item in enumerate(selected['active']):
        budget('selected_outward_rhs', i)
        new_dense.append(row_vector(item))
        new_rhs.append(outer_domain.directed(item['rhs'], False, count))
        mapping.append({k: item[k] for k in
                        ('group', 'target', 'competitor', 'strict', 'original_active_index', 'active_index')})
        mapping[-1]['original_rhs_exact'] = str(item['rhs'])
        rhs_hash.update(('new|' + str(i) + '|' + str(item['rhs']) + '\n').encode())
    new_dense = np.asarray(new_dense, dtype='<f8').reshape(377, 147)
    linear_a = sp.vstack([-sp.csc_matrix(compiled['A']), -sp.csc_matrix(new_dense),
                          -sp.eye(147, format='csc'), sp.eye(147, format='csc')], format='csc')
    linear_b = np.concatenate([-np.asarray(old_rhs, dtype='<f8'), -np.asarray(new_rhs, dtype='<f8'),
                                -np.asarray(domain['lower'], dtype='<f8'),
                                np.asarray(domain['upper'], dtype='<f8')])
    soc_a = sp.vstack([sp.csc_matrix((1, 147)), -sp.eye(147, format='csc')], format='csc')
    soc_b = np.concatenate([[domain['radius']], -compiled['parent_words'][:147]])
    a = sp.vstack([linear_a, soc_a], format='csc')
    a.sort_indices()
    b = np.concatenate([linear_b, soc_b]).astype('<f8')
    if a.shape != (13984, 147) or len(linear_b) != 13836 or not np.isfinite(a.data).all() or not np.isfinite(b).all():
        raise ValueError('complete finite outward necessary system required')
    matrix = {}
    for name, raw in [('A.data.f64le', a.data.astype('<f8').tobytes()),
                      ('A.indices.i32le', a.indices.astype('<i4').tobytes()),
                      ('A.indptr.i32le', a.indptr.astype('<i4').tobytes()), ('b.f64le', b.tobytes())]:
        matrix[name] = write(name, raw)
    write('SELECTED_ACTIVE_A.f64le', new_dense.tobytes())
    save('SELECTED_ACTIVE_ROWS.private.json', mapping)
    save('EXACT_ORIGINAL_DOMAIN_AND_OUTER_IMAGE.json', dict(
        center='original_parent196_Q147_F64_exact_words', parent=[str(x) for x in domain['parent']],
        eta_exact=str(domain['eta']), original_full196_radius_squared='16',
        fixed_B_parent_distance_squared=str(domain['fixed_B_distance_squared']),
        original_available_Q_radius_squared=str(domain['radius2']),
        outward_lower_f64_exact=[str(F.from_float(x)) for x in domain['lower']],
        outward_upper_f64_exact=[str(F.from_float(x)) for x in domain['upper']],
        outward_SOC_radius_f64_exact=str(F.from_float(domain['radius'])),
        original_weak_real_domain_contained_in_exact_outer_SOCP=True,
        numerical_solver_status_is_exact_proof=False, rho_tau_added=False))
    count.update(conic_compile_completed=1, original_outward_rhs=13165, selected_outward_rhs=377,
                 original_outer_box_endpoint_count=294, numerical_constraint_rows=13984,
                 selected_A_coefficient_words=377*147)
    if count['directed_F64_endpoints'] != 13836:
        raise ValueError('complete directed endpoint count')
    report = dict(original_active_rows=13165, selected_active_rows=377, selected_constant_rows=102,
                  original_total_numeric_gates=46686, original_outer_box_coordinates=147,
                  solver_A_shape=[13984, 147], solver_A_nnz=int(a.nnz), linear_cone_dimension=13836,
                  second_order_cone_dimension=148, variable_dimension=147,
                  exact_original_RHS_stream_sha256=rhs_hash.hexdigest(), matrix=matrix,
                  selected_active_A_sha256=hashlib.sha256(new_dense.tobytes()).hexdigest(),
                  old_A_source_sha256=compiled['report']['A']['sha256'],
                  constant_and_trust=compiled['fixed_gate_report'],
                  strict_active_relaxed_only_for_necessary_system=True,
                  all_other_new_action_targets_unconstrained=True,
                  required_allowed_filter_inherited=True, no_rho_tau_or_new_margin=True)
    save('CONSTRAINT_COMPILE_RESULT.json', report)
    event('CONIC_COMPILE_COMPLETED', rows=13984)
    return a, b, domain, report
