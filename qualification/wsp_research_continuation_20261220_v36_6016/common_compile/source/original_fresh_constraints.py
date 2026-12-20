"""A fixed-witness sufficient LP extension, never run at module import.

Saved R3 scores choose witnesses. Stored-point exact checks and actual Actor
checks remain separate. This module does not generate a model or optimize.
"""
from fractions import Fraction as F
import hashlib

Q_ACTIONS = (1, 2, 3)
MARGIN = F(1, 1 << 20)
GUARD = F(1, 1 << 36)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def choose_witness(legal, safe, scores, forced=None):
    need(legal == sorted(set(legal)) and safe == sorted(set(safe)) and safe
         and set(safe).issubset(legal), 'nonempty legal safe set')
    if forced is not None:
        need(type(forced) is int and forced in safe, 'forced action is in whole-group safe intersection')
        return forced, [a for a in legal if a != forced]
    w = max(safe, key=lambda a: (scores[a], -a))
    return w, [a for a in legal if a not in safe]


def constant_pass(witness, competitor, difference):
    need(witness != competitor, 'distinct compared actions')
    return difference > 0 if competitor < witness else difference >= 0


def variable_margin(witness, competitor):
    return MARGIN if competitor < witness else F(0)


def terminal_constant(action, scores):
    return F(0) if action in Q_ACTIONS else F(float(scores[action]))


def row_quantization_error(witness, competitor, block_errors):
    return ((block_errors[witness-1] if witness in Q_ACTIONS else F(0))
            + (block_errors[competitor-1] if competitor in Q_ACTIONS else F(0)))


def q_block_signs(witness, competitor):
    need(witness != competitor and witness in range(6) and competitor in range(6), 'distinct action indices')
    signs = {}
    if witness in Q_ACTIONS:
        signs[witness-1] = 1
    if competitor in Q_ACTIONS:
        signs[competitor-1] = -1
    return signs


def compile_extension(np, inherited_problem, fresh, groups, selected, private, cost):
    from scipy.sparse import csr_matrix, hstack, vstack, eye
    from fixed_belief_linf_lp import upward
    from event_io import write_json
    need(cost['new_comparison_compilations'] == 0, 'one new comparison compilation')
    cost['new_comparison_compilations'] += 1
    target = selected['selected']
    need((target['rank'], target['world'], target['state'], target['target_action']) == (2, 1, 86, 2),
         'fixed selected target, not a target search')
    forced = {}
    for row in target['required_groups']:
        need(len(row['required_actions']) == 1, 'alias requirements are consistent')
        gid, action = row['group_index'], row['required_actions'][0]
        need(gid not in forced or forced[gid] == action, 'one forced action per key')
        forced[gid] = action
    need(len(forced) == 5, 'five predeclared forced keys')
    delta = inherited_problem['delta_exact']
    need(len(delta) == 147, 'unchanged inherited RN domain bounds')
    witnesses, rows, variable_A, variable_rhs = [], [], [], []
    constant_failures = []
    group_data = {}
    membership = {}
    for g in groups:
        gid = g['group_index']
        members = sorted((int(m['world']), int(m['state'])) for m in g['members'] if m['domain'] == 'fresh5')
        if not members:
            continue
        need(gid not in group_data and len(members) == len(set(members)), 'unique fresh group identity')
        hidden = bytes.fromhex(g['hidden_f64le_hex'])
        masks = bytes(int(v) for v in g['legal_mask'])
        need(len(hidden) == 392 and hashlib.sha256(hidden+masks).hexdigest() == g['key_sha256'], 'raw alias key identity')
        h = np.frombuffer(hidden, dtype='<f8').copy()
        need(h.shape == (49,) and np.isfinite(h).all() and h[-1] == 1, 'finite H49 with bias')
        wi0, i0 = members[0]
        scores = fresh[wi0]['baseline']['q'][i0].copy()
        for wi, i in members:
            need(0 <= wi < 16 and 0 <= i < fresh[wi]['n'], 'fresh member domain')
            need((wi, i) not in membership, 'fresh states partition keys')
            membership[(wi, i)] = gid
            need(fresh[wi]['H'][i].tobytes() == hidden, 'same original H words')
            need(bytes(int(v) for v in fresh[wi]['masks'][i]) == masks, 'same legal mask words')
            need(fresh[wi]['baseline']['q'][i].tobytes() == scores.tobytes(),
                 'same-key saved original score words; no score reconstruction fallback')
            cost['same_key_saved_score_word_checks'] += 6
        legal = [a for a, v in enumerate(g['legal_mask']) if v]
        safe = list(g['safe_intersection'])
        w, competitors = choose_witness(legal, safe, list(map(float, scores)), forced.get(gid))
        hf = list(map(lambda v: F(float(v)), h))
        block_errors = None
        group_data[gid] = {'H': h, 'H_exact': hf, 'saved_scores': scores, 'safe': safe,
                           'legal': legal, 'members': members, 'forced': forced.get(gid)}
        witnesses.append({'group_index': gid, 'key_sha256': g['key_sha256'],
            'canonical_member': [wi0, i0], 'members': [list(x) for x in members],
            'legal': legal, 'safe_intersection': safe, 'witness': w,
            'forced_target_or_path': gid in forced, 'competitors': competitors,
            'saved_R3_scores_F64_hex': scores.tobytes().hex(),
            'ordinary_rule': 'max saved R3 score within common-safe set; first index on tie',
            'stronger_forced_rule': gid in forced})
        for u in competitors:
            c = terminal_constant(w, scores)-terminal_constant(u, scores)
            has_q = w in Q_ACTIONS or u in Q_ACTIONS
            row = {'row_index': len(rows), 'group_index': gid, 'witness': w, 'competitor': u,
                   'constant_difference_exact': str(c), 'has_Q': has_q,
                   'forced_target_or_path': gid in forced}
            if not has_q:
                passed = constant_pass(w, u, c)
                row.update(constant_pass=passed, exact_rule='strict_positive' if u < w else 'nonnegative',
                           construction_guard_exact='0', quantization_error_bound_exact='0',
                           added_to_numeric_LP=False)
                cost['new_exact_constant_comparisons'] += 1
                if not passed:
                    constant_failures.append(row['row_index'])
            else:
                a = np.zeros(147, dtype=np.float64)
                for block, sign in q_block_signs(w, u).items():
                    a[49*block:49*(block+1)] = sign*h
                need(np.any(a), 'nonzero variable comparison')
                margin = variable_margin(w, u)
                if block_errors is None:
                    block_errors = [sum((abs(v)*e for v, e in zip(hf, delta[j*49:(j+1)*49])), F(0))
                                    for j in range(3)]
                    cost['new_group_quantization_bound_block_sums'] += 3
                E = row_quantization_error(w, u, block_errors)
                rhs_exact = margin-c+E+GUARD
                rhs = upward(rhs_exact)
                row.update(variable_row_index=len(variable_A), original_margin_exact=str(margin),
                    quantization_error_bound_exact=str(E), construction_guard_exact=str(GUARD),
                    tightened_RHS_exact=str(rhs_exact), upward_F64_RHS_exact=str(F(rhs)),
                    added_to_numeric_LP=True)
                variable_A.append(a); variable_rhs.append(rhs)
                cost['new_variable_comparisons'] += 1
            rows.append(row); cost['new_comparison_rows'] += 1
        cost['new_witness_groups'] += 1
    need(set(membership) == {(wi, i) for wi in range(16) for i in range(fresh[wi]['n'])}, 'all 7140 fresh states covered')
    need(set(forced).issubset(group_data) and len(rows) <= 35700, 'fixed extent and forced keys')
    wp = write_json(private/'NEW_WITNESSES_BEFORE_LP.private.json.gz', witnesses, True)
    rp = write_json(private/'NEW_COMPARISONS_BEFORE_LP.private.json.gz', rows, True)
    summary = {'all_fresh_states': len(membership), 'fresh_keys': len(group_data),
        'forced_keys': len(forced), 'new_comparisons': len(rows),
        'new_variable_comparisons': len(variable_A), 'new_constant_comparisons': len(rows)-len(variable_A),
        'new_constant_failed_indices': constant_failures, 'witnesses': wp, 'comparisons': rp,
        'fixed_witness_system_is_only_sufficient_inner_approximation': True,
        'new_constant_zero_ties_not_rejected_by_numeric_guard': True,
        'old19959_comparisons_and_inner_box_unchanged': True}
    if constant_failures:
        return None, {'groups': group_data, 'rows': rows, 'membership': membership,
                      'witnesses': witnesses}, summary
    old = inherited_problem
    need(old['A'].shape == (19959, 147) and len(old['rhs']) == 19959, 'original old comparison matrix extent')
    added = np.asarray(variable_A, dtype=np.float64).reshape((-1, 147))
    A = np.vstack([old['A'], added]); rhs = np.r_[old['rhs'], np.asarray(variable_rhs, dtype=np.float64)]
    need(np.array_equal(A[:19959].view(np.uint64), old['A'].view(np.uint64))
         and np.array_equal(rhs[:19959].view(np.uint64), old['rhs'].view(np.uint64)),
         'old variable and constant numerical rows preserved word for word')
    active = np.flatnonzero(np.any(A != 0, axis=1))
    qrows = csr_matrix(A[active]); zero = csr_matrix((len(active), 1))
    ident = eye(147, format='csr'); minus_one = csr_matrix(-np.ones((147, 1)))
    aub = vstack([hstack([-qrows, zero], format='csr'),
                  hstack([ident, minus_one], format='csr'),
                  hstack([-ident, minus_one], format='csr')], format='csr')
    combined = dict(old, A=A, rhs=rhs, active=active, A_ub=aub,
                    b_ub=np.r_[-rhs[active], old['q0'], -old['q0']])
    need(combined['augmented'] is old['augmented'], 'old exact checker keeps its original19959 rows only')
    summary.update(numeric_LP_comparison_rows=len(A), numeric_LP_active_rows=len(active),
                   numeric_LP_total_rows=aub.shape[0], columns=148,
                   unchanged_old_exact_comparisons=19959,
                   all_old_plus_new_comparisons_including_new_constants=19959+len(rows))
    cost['total_compiled_comparison_rows_including_new_constants'] = 19959+len(rows)
    cost['combined_numeric_LP_matrix_rows'] = len(A)
    cost['numeric_LP_matrix_rebuilds'] += 1
    return combined, {'groups': group_data, 'rows': rows, 'membership': membership,
                      'witnesses': witnesses}, summary


def exact_new_point(theta, compiled, cost):
    need(cost['new_exact_calls'] == 0, 'one stored-point new exact check')
    cost['new_exact_calls'] += 1
    q = list(map(lambda v: F(float(v)), theta[:147]))
    cache, negative, details = {}, [], []
    minimum = None
    for row in compiled['rows']:
        gid, w, u = row['group_index'], row['witness'], row['competitor']
        if row['has_Q'] and gid not in cache:
            h = compiled['groups'][gid]['H_exact']
            cache[gid] = [sum((a*b for a, b in zip(h, q[j*49:(j+1)*49])), F(0)) for j in range(3)]
            cost['new_exact_group_linear_forms'] += 3
        c = F(row['constant_difference_exact'])
        difference = c+(cache[gid][w-1] if w in Q_ACTIONS else F(0))-(cache[gid][u-1] if u in Q_ACTIONS else F(0))
        if row['has_Q']:
            slack = difference-F(row['original_margin_exact']); passed = slack >= 0
        else:
            slack = difference; passed = constant_pass(w, u, difference)
        if not passed:
            negative.append(row['row_index'])
        minimum = slack if minimum is None else min(minimum, slack)
        details.append({'row_index': row['row_index'], 'slack_exact': str(slack),
                        'pass': passed, 'strict_constant_test': not row['has_Q'] and u < w})
        cost['new_exact_comparisons_checked'] += 1
    need(cost['new_exact_comparisons_checked'] == len(compiled['rows']), 'every new original-margin row checked')
    return {'passed': not negative, 'comparisons': len(compiled['rows']),
        'failed_row_indices': negative, 'minimum_slack_exact': None if minimum is None else str(minimum),
        'details': details, 'no_tolerance_for_negative_slack': True,
        'not_an_actual_F64_matmul_or_Actor_certificate': True}
