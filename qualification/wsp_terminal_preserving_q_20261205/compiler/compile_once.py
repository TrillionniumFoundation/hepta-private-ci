"""Fixed TRAIN-only terminal-preserving menu, with no new model calls."""
from array import array
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as F
import copy
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import struct
import sys
import time
import traceback

import shared_math as m

HERE = Path(__file__).resolve().parent
DELTA, EPSILON = F(1, 2**20), F(1, 2**35)
Q_ACTIONS = (1, 2, 3)
SUBMIT = (4, 5)
FIXED = (0, 4, 5)
ALLOW = set(range(4128, 4272)) | {4320, 4321, 4322}
check, read, doc, sha = m.check, m.read, m.doc, m.sha


def save(name, value, compressed=False, final=False):
    pin = m.save(name, value, compressed, final)
    if compressed:
        raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
        pin.update(uncompressed_bytes=len(raw), uncompressed_sha256=sha(raw))
    return pin


def save_npz(name, **arrays):
    import numpy as np
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    raw = buffer.getvalue()
    output = HERE / 'output'
    used = sum(p.stat().st_size for p in output.iterdir() if p.is_file())
    check(used + len(raw) <= m.CAP - m.RESERVE, 'npz_evidence_cap')
    check(shutil.disk_usage(HERE).free >= len(raw) + 64 * 1024**2, 'npz_write_headroom')
    with (output / name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': str(output / name), 'bytes': len(raw), 'sha256': sha(raw)}


def current_counts():
    return dict(sorted(m.CHECKS.items()))


def main():
    start = time.perf_counter()
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (2400, 2430))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        os.environ[key] = '1'

    def expired(signum, frame):
        raise TimeoutError('fixed terminal-preserving complete-menu budget')

    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.setitimer(signal.ITIMER_REAL, 2700)
    plan_raw = (HERE / 'PLAN.json').read_bytes()
    check(len(sys.argv) == 2 and sha(plan_raw) == sys.argv[1], 'explicit_execution_plan')
    plan = json.loads(plan_raw)
    check(plan['status'] == 'SEALED_BEFORE_TERMINAL_PRESERVING_COMPILATION', 'prospective_source_seal')
    m.PINS.update({p['path']: p for p in plan['inputs'] + plan['sources']})
    check(len(m.PINS) == len(plan['inputs']) + len(plan['sources']), 'unique_pins')
    roles = plan['roles']
    check(shutil.disk_usage(HERE).free >= 256 * 1024**2, 'initial_headroom')
    (HERE / 'output').mkdir(mode=0o700, exist_ok=False)
    save('STARTED.json', {'plan_sha256': sha(plan_raw), 'utc': datetime.now(timezone.utc).isoformat()})
    report = {'schema': 'hepta.train64.terminal-preserving-compiler.v1', 'status': 'RUNNING',
              'plan_sha256': sha(plan_raw), 'started_utc': datetime.now(timezone.utc).isoformat(),
              'candidate_optimizer_calls': 0, 'certificate_optimizer_calls': 0,
              'new_model_calls': 0, 'new_draws': 0, 'blind_results_accessed': False,
              'native_eligible': False, 'targets': [], 'worlds': []}
    try:
        for path in m.PINS:
            read(path)
        old_plan = doc(roles['prior_map_plan'])
        target_menu = doc(roles['target_menu'])
        check(target_menu['prior_plan_sha256'] == sha(read(roles['prior_map_plan']))
              and target_menu['fixed_targets'] == old_plan['fixed_targets'] == plan['fixed_targets'],
              'unmodified_25_target_order')
        targets = target_menu['fixed_targets']
        check(len(targets) == 25 and Counter(t['action'] for t in targets) == Counter({2: 6, 4: 5, 5: 14}),
              'fixed_target_action_inventory')
        primary = doc(roles['primary_result'])
        seal = doc(roles['primary_seal'])
        check(primary['inputs_unchanged'] and seal['optimizer_calls_before_seal'] == 0,
              'prior_original_policy_mask_provenance')
        check(seal['execution_plan_sha256'] == primary['plan_sha256'] == sha(read(roles['primary_plan'])),
              'original_mask_execution_plan_identity')
        original_raw = read(roles['original'])
        check(sha(original_raw) == '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937',
              'true_trained_baseline')
        original = json.loads(original_raw)
        old_words = m.network_words(original)
        theta = m.q_values(original)
        check(len(theta) == 147 and max(abs(x) for x in theta) < 1, 'original_q_parameter_word_bound')
        parameter_domain = doc(roles['parameter_domain'])
        check(parameter_domain['model_sha256'] == sha(original_raw)
              and F(parameter_domain['max_original_Q_abs_exact']) == max(abs(F.from_float(x)) for x in theta)
              and parameter_domain['displacement_linf'] == 16
              and parameter_domain['absolute_Q_parameter_integer_bound'] == 17
              and F(parameter_domain['least_power_of_two_upper_bound']) == EPSILON
              and 0 < F(parameter_domain['decoder_roundoff_exact']) < EPSILON,
              'qualified_parameter_and_affine_roundoff_domain')
        hidden_raw = read(roles['hidden'])
        hidden = array('d')
        hidden.frombytes(hidden_raw)
        if sys.byteorder != 'little':
            hidden.byteswap()
        check(len(hidden) == 29215 * 48 and all(math.isfinite(x) and abs(x) <= 1 for x in hidden),
              'actual_hidden_domain')
        hidden_int, hidden_exp = m.common_integers(hidden)
        previous_descriptions = json.loads(gzip.decompress(read(roles['prior_descriptions'])))
        locations = previous_descriptions['state_locations']
        check(len(locations) == 29215, 'full_state_locations')
        extraction = doc(roles['extraction'])
        check(extraction['rows'] == 29215 and extraction['worlds'] == 64 and len(extraction['calls']) == 32,
              'qualified_feature_scope')
        scores = [None] * 29215
        legal = [None] * 29215
        baselines = [None] * 29215
        safe_actions = [None] * 29215
        new_masks = []
        root_records = {}
        state_records = [None] * 29215
        counter = Counter()
        count = 0
        old_augmented_total = 0
        safe_digest = hashlib.sha256(b'hepta.terminal-preserving.action-mask.v1\0')
        for pair, call in enumerate(extraction['calls']):
            check(call['ordinals'] == [2 * pair, 2 * pair + 1], 'original_feature_pair_order')
            request_raw = gzip.decompress(read(call['request']['path']))
            response_raw = gzip.decompress(read(call['response']['path']))
            check(sha(request_raw) == call['request_sha256'] and sha(response_raw) == call['response_sha256'],
                  'feature_request_response_bytes')
            request, response = json.loads(request_raw), json.loads(response_raw)
            check(request['original_json'].encode() == original_raw and request['candidate_json'].encode() == original_raw
                  and response['request_sha256'] == sha(request_raw), 'no_edited_features_or_initialization')
            check(request['expected_implementation_sha256'] == response['source_identity']['implementation_sha256']
                  == '052673d78d67935a838974e5716b99763188de4f244746ad9a9d17fa4d2ebeb1', 'feature_source_identity')
            check(sha(request['environment_reference_json'].encode()) == response['environment_reference_sha256']
                  == '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7', 'fixed_reference_identity')
            check(len(response['worlds']) == 2 and response['quality']['complete_requested_cohort_evaluated'],
                  'complete_feature_pair')
            for ordinal, world in zip(call['ordinals'], response['worlds']):
                old_mask_pin = seal['safe_actions'][ordinal]
                old_mask = json.loads(gzip.decompress(read(old_mask_pin['path'])))
                check(old_mask['ordinal'] == ordinal and len(old_mask['states']) == len(world['rows'])
                      and old_mask['public_sha256'] == world['public_sha256']
                      and old_mask['environment_graph_sha256'] == world['environment_graph_sha256'],
                      'mask_world_identity')
                old_augmented_total += old_mask['ndu_coverage']['augmented_states']
                records = []
                for local_index, row in enumerate(world['rows']):
                    sid = count
                    count += 1
                    check(locations[sid] == [ordinal, local_index] and row['native_state_index'] == local_index,
                          'native_global_state_order')
                    check(bytes.fromhex(row['feature_hidden_f64_le_hex']) == hidden_raw[384 * sid:384 * (sid + 1)],
                          'actual_hidden_word_identity')
                    check(row['feature_scores_bit_identical_to_native_node']
                          and row['baseline_scores_f64_le_hex'] == row['candidate_scores_f64_le_hex'],
                          'actual_original_score_identity')
                    observed = m.finite_words(row['baseline_scores_f64_le_hex'], 6)
                    legality = row['legal']
                    check(len(legality) == 6 and all(type(x) is bool for x in legality), 'legal_mask_schema')
                    old_action = max((a for a in range(6) if legality[a]), key=lambda a: (observed[a], -a))
                    check(old_action == row['baseline_action'] == row['candidate_action'], 'actual_native_tie_order')
                    terminal = max((a for a in FIXED if legality[a]), key=lambda a: (observed[a], -a))
                    item = old_mask['states'][local_index]
                    check(item['global_state_index'] == sid and item['native_state_index'] == local_index
                          and item['baseline'] == old_action and item['legal'] == legality,
                          'original_bound_state_binding')
                    canonical = sha(json.dumps(row['state'], sort_keys=True, separators=(',', ':')).encode())
                    check(canonical == item['canonical_state_json_sha256'], 'original_bound_semantic_identity')
                    actions = {str(a) for a in range(6) if legality[a]}
                    check(set(item['advantages']) == set(item['ndu_actions']) == actions,
                          'complete_original_advantage_menu')
                    check(item['ndu_costs'] == sorted(set(item['ndu_costs'])) and item['ndu_costs'][0] == 0,
                          'original_cost_zero_present')
                    check([F(x) for x in item['advantages'][str(old_action)]] == [F(0), F(0)]
                          and [F(x) for x in item['ndu_actions'][str(old_action)]['at_zero']] == [F(0), F(0)],
                          'old_action_zero_identity')
                    endpoint = m.finite_words(row['reference_endpoint_f64_le_hex'], 2)
                    check(0 <= endpoint[0] <= endpoint[1] <= 1, 'endpoint_probability_domain')
                    for edge in row['branches']:
                        fee, = m.finite_words(edge['fee_f64_le_hex'], 1)
                        destination = edge['next_native_state_index']
                        check(edge['action'] in Q_ACTIONS and legality[edge['action']] and fee >= 0
                              and 0 <= destination < len(world['rows'])
                              and row['state']['tick'] < world['rows'][destination]['state']['tick'] <= 6,
                              'nonnegative_continuation_fee_and_strict_dag')
                    choices = {old_action}
                    action_records = {}
                    for action in range(6):
                        if not legality[action]:
                            continue
                        linear = tuple(F(x) for x in item['advantages'][str(action)])
                        ndu_zero = tuple(F(x) for x in item['ndu_actions'][str(action)]['at_zero'])
                        check(len(linear) == len(ndu_zero) == 2 and linear[0] <= linear[1]
                              and ndu_zero[0] <= ndu_zero[1], 'exact_original_advantage_bounds')
                        reasons = []
                        if action != old_action:
                            if action not in SUBMIT:
                                reasons.append('NEW_NON_SUBMIT_ACTION_EXCLUDED')
                            if linear[0] < 0:
                                reasons.append('LINEAR_LOWER_NEGATIVE')
                            if ndu_zero[0] < 0:
                                reasons.append('NDU_C0_LOWER_NEGATIVE')
                            if not reasons:
                                choices.add(action)
                        counter['legal_actions'] += 1
                        counter['admitted_actions' if action in choices else 'excluded_actions'] += 1
                        action_records[str(action)] = {'linear': list(map(str, linear)),
                                                      'ndu_c0': list(map(str, ndu_zero)),
                                                      'admitted': action in choices, 'exclusion_reasons': reasons}
                    check(old_action in choices and all(a == old_action or a in SUBMIT for a in choices),
                          'terminal_preserving_family')
                    record = {'native_state_index': local_index, 'global_state_index': sid,
                              'canonical_state_json_sha256': canonical, 'baseline': old_action,
                              'legal': legality, 'fixed_terminal_winner': terminal,
                              'safe_actions': sorted(choices), 'actions': action_records}
                    records.append(record)
                    state_records[sid] = record
                    safe_digest.update((json.dumps(record, sort_keys=True, separators=(',', ':')) + '\n').encode())
                    scores[sid], legal[sid], baselines[sid], safe_actions[sid] = observed, legality, old_action, choices
                    if local_index == 0:
                        root_records[ordinal] = record
                mask_pin = save(f'{ordinal:02d}.T_ACTIONS.json.gz',
                                {'ordinal': ordinal, 'public_sha256': world['public_sha256'],
                                 'environment_graph_sha256': world['environment_graph_sha256'],
                                 'prior_mask_source': old_mask_pin, 'states': records}, compressed=True)
                new_masks.append(mask_pin)
                report['worlds'].append({'ordinal': ordinal, 'states': len(records), 'mask': mask_pin})
        check(count == 29215 and len(root_records) == 64 and old_augmented_total == 199931, 'complete_fixed_original_domain')
        report.update(states=count, original_augmented_states=old_augmented_total, action_counts=dict(counter),
                      safe_action_digest=safe_digest.hexdigest())

        terminal_exp = max(x.as_integer_ratio()[1].bit_length() - 1 for row in scores for x in (row[0], row[4], row[5]))

        def exact_scores(head):
            ints, exponent = m.common_integers(head)
            denominator_exp = max(hidden_exp + exponent, terminal_exp, 35)
            shift = denominator_exp - hidden_exp - exponent
            result = []
            for sid, observed in enumerate(scores):
                row = []
                for action in range(6):
                    if action in Q_ACTIONS:
                        offset = 49 * (action - 1)
                        numerator = sum(hidden_int[48 * sid + j] * ints[offset + j] for j in range(48))
                        numerator += (1 << hidden_exp) * ints[offset + 48]
                        row.append(numerator << shift)
                    else:
                        numerator, denominator = observed[action].as_integer_ratio()
                        row.append(numerator << (denominator_exp - (denominator.bit_length() - 1)))
                result.append(row)
            return result, denominator_exp

        old_scores, old_exp = exact_scores(theta)

        def coefficients(description):
            sid, winner, opponent = (description[k] for k in ('state', 'winner', 'opponent'))
            output = {}
            for action, sign in ((opponent, 1), (winner, -1)):
                if action in Q_ACTIONS:
                    base = 49 * (action - 1)
                    for j in range(48):
                        value = float(hidden[48 * sid + j])
                        if value:
                            output[base + j] = sign * value
                    output[base + 48] = float(sign)
            return output

        def rhs(description, doubled):
            sid, winner, opponent = (description[k] for k in ('state', 'winner', 'opponent'))
            nq = int(winner in Q_ACTIONS) + int(opponent in Q_ACTIONS)
            value = old_scores[sid][winner] - old_scores[sid][opponent]
            return value - (1 << (old_exp - (19 if doubled else 20))) - nq * (1 << (old_exp - 35))

        preservation, constants = [], []

        def comparison(sid, winner, opponent, kind, action_list, constant_list):
            check(winner != opponent and legal[sid][winner] and legal[sid][opponent], 'comparison_legality')
            description = {'state': sid, 'winner': winner, 'opponent': opponent, 'kind': kind}
            if winner in FIXED and opponent in FIXED:
                check((scores[sid][winner], -winner) > (scores[sid][opponent], -opponent),
                      'immutable_native_comparison')
                constant_list.append(description)
            else:
                action_list.append(description)

        for sid in range(count):
            for action in range(6):
                if legal[sid][action] and action not in safe_actions[sid]:
                    comparison(sid, baselines[sid], action, 'preservation', preservation, constants)
        import numpy as np
        import scipy
        from scipy.optimize import linprog
        from scipy.sparse import coo_matrix, csr_matrix, diags, eye, hstack, vstack

        def numerical_matrix(descriptions):
            rr, cc, vv, bb = [], [], [], []
            for index, description in enumerate(descriptions):
                for column, value in sorted(coefficients(description).items()):
                    rr.append(index); cc.append(column); vv.append(value)
                bb.append(m.float_down(rhs(description, True), old_exp))
            matrix = coo_matrix((np.asarray(vv), (np.asarray(rr, dtype=np.int32), np.asarray(cc, dtype=np.int32))),
                                shape=(len(descriptions), 294)).tocsr()
            return matrix, np.asarray(bb, dtype=np.float64)

        common_a, common_b = numerical_matrix(preservation)
        aux_rows, aux_cols, aux_values = [], [], []
        for j in range(147):
            for parity, sign in enumerate((1., -1.)):
                aux_rows.extend([2 * j + parity] * 2)
                aux_cols.extend([j, 147 + j]); aux_values.extend([sign, -1.])
        aux_rows.extend([294] * 147); aux_cols.extend(range(147, 294)); aux_values.extend([1.] * 147)
        aux_a = coo_matrix((np.asarray(aux_values), (aux_rows, aux_cols)), shape=(295, 294)).tocsr()
        aux_b = np.r_[np.zeros(294), 128.]
        objective = np.r_[np.zeros(147), np.ones(147)]
        lower = np.r_[np.full(147, -16.), np.zeros(147)]
        upper = np.full(294, 16.)
        common_pin = save_npz('COMMON_LP.npz', data=common_a.data, indices=common_a.indices, indptr=common_a.indptr,
                              shape=np.asarray(common_a.shape), b=common_b, c=objective, lower=lower, upper=upper,
                              aux_data=aux_a.data, aux_indices=aux_a.indices, aux_indptr=aux_a.indptr, aux_b=aux_b)
        description_pin = save('PRESERVATION_DESCRIPTIONS.json.gz',
                               {'state_locations': locations, 'rows': preservation, 'fixed_comparisons': constants,
                                'final_delta': str(DELTA), 'internal_delta': str(2 * DELTA),
                                'per_q_roundoff': str(EPSILON)}, compressed=True)
        construction_seal = save('CONSTRUCTION_SEAL.json',
                                 {'plan_sha256': sha(plan_raw), 'utc': datetime.now(timezone.utc).isoformat(),
                                  'original_model': m.PINS[roles['original']], 'hidden': m.PINS[roles['hidden']],
                                  'fixed_targets': targets, 'safe_actions': new_masks, 'safe_action_digest': safe_digest.hexdigest(),
                                  'common_lp': common_pin, 'descriptions': description_pin,
                                  'original_score_denominator_exponent': old_exp, 'hidden_denominator_exponent': hidden_exp,
                                  'candidate_optimizer_calls_before': 0, 'certificate_optimizer_calls_before': 0})
        report.update(construction_seal=construction_seal, common_action_constraints=len(preservation),
                      constant_preservation_constraints=len(constants), construction_seconds=time.perf_counter() - start,
                      numpy_version=np.__version__, scipy_version=scipy.__version__)
        options = {'presolve': True, 'time_limit': 60., 'primal_feasibility_tolerance': 1e-9,
                   'dual_feasibility_tolerance': 1e-9, 'threads': 1, 'parallel': False}
        systems = {}
        for index, target in enumerate(targets):
            elapsed = time.perf_counter()
            sid, action = target['state'], target['action']
            record = root_records[target['ordinal']]
            check(record['global_state_index'] == sid and locations[sid] == [target['ordinal'], 0], 'fixed_target_root_identity')
            bounds = record['actions'][str(action)]
            check(bounds['linear'][0] == target['linear_lower'] and bounds['ndu_c0'][0] == target['ndu_c0_lower']
                  and min(F(bounds['linear'][0]), F(bounds['ndu_c0'][0])) == F(target['joint_lower']),
                  'unmodified_target_advantage_order')
            status = {'index': index, 'target': target, 'candidate_optimizer_calls': 0}
            if action not in SUBMIT:
                status.update(status='EXCLUDED_NON_SUBMIT_TARGET', exclusion_reasons=['NEW_NON_SUBMIT_ACTION_EXCLUDED'])
                report['targets'].append(status)
                continue
            reasons = []
            if action == baselines[sid]: reasons.append('OLD_ACTION_NO_STRICT_PROGRESS')
            if action not in safe_actions[sid]: reasons.append('TARGET_OUTSIDE_TERMINAL_SAFE_SET')
            if F(bounds['linear'][0]) <= 0: reasons.append('LINEAR_ROOT_NOT_STRICT_POSITIVE')
            if F(bounds['ndu_c0'][0]) <= 0: reasons.append('NDU_ROOT_NOT_STRICT_POSITIVE')
            if record['fixed_terminal_winner'] != action: reasons.append('IMMUTABLE_TERMINAL_NOT_NATIVE_WINNER')
            if reasons:
                status.update(status='EXCLUDED_TARGET_PRECONDITION', exclusion_reasons=reasons)
                report['targets'].append(status)
                continue
            target_descriptions, target_constants = [], []
            for opponent in range(6):
                if legal[sid][opponent] and opponent != action:
                    comparison(sid, action, opponent, 'improvement', target_descriptions, target_constants)
            target_a, target_b = numerical_matrix(target_descriptions)
            matrix = vstack((common_a, target_a, aux_a), format='csr')
            rhs_internal = np.r_[common_b, target_b, aux_b]
            descriptions = preservation + target_descriptions
            target_pin = save(f'{index:02d}.TARGET.json',
                              {'index': index, 'target': target, 'action_comparisons': target_descriptions,
                               'constant_comparisons': target_constants, 'construction_seal_sha256': construction_seal['sha256'],
                               'target_matrix': {'data': target_a.data.tolist(), 'indices': target_a.indices.tolist(),
                                                 'indptr': target_a.indptr.tolist(), 'shape': list(target_a.shape),
                                                 'b': target_b.tolist()}})
            save(f'{index:02d}.SOLVE_STARTED.json', {'target': target_pin, 'options': options,
                                                   'utc': datetime.now(timezone.utc).isoformat()})
            report['candidate_optimizer_calls'] += 1
            solve_start = time.perf_counter()
            solution = linprog(objective, A_ub=matrix, b_ub=rhs_internal,
                               bounds=list(zip(lower, upper)), method='highs-ds', options=options)
            solve_seconds = time.perf_counter() - solve_start
            solver_pin = save(f'{index:02d}.SOLVER.json.gz', m.plain(dict(solution)), compressed=True)
            status.update(candidate_optimizer_calls=1, target_constraints=target_pin, solver_output=solver_pin,
                          solver_status=int(solution.status), solver_success=bool(solution.success),
                          solver_message=str(solution.message), solve_seconds=solve_seconds)
            if not solution.success or solution.x is None or not np.isfinite(solution.x).all():
                status['status'] = 'NUMERICALLY_INFEASIBLE_NOT_PROVEN' if int(solution.status) == 2 else 'NO_NUMERICAL_PROPOSAL'
            else:
                proposed = [float(theta[j] + float(solution.x[j])) for j in range(147)]
                candidate = copy.deepcopy(original)
                for head in range(3):
                    candidate['network']['w2'][head] = proposed[49 * head:49 * head + 48]
                    candidate['network']['b2'][head] = proposed[49 * head + 48]
                candidate_pin = save(f'{index:02d}.CANDIDATE_MODEL.json', candidate)
                candidate_raw = Path(candidate_pin['path']).read_bytes()
                check(sha(candidate_raw) == candidate_pin['sha256'], 'new_candidate_file_identity')
                loaded = json.loads(candidate_raw)
                candidate_words = m.network_words(loaded)
                changed = [j for j, (a, b) in enumerate(zip(old_words, candidate_words)) if a != b]
                check(set(changed) <= ALLOW and all(old_words[j] == candidate_words[j] for j in range(4324) if j not in ALLOW),
                      'all_4177_protected_words')
                check({k: v for k, v in loaded.items() if k != 'network'}
                      == {k: v for k, v in original.items() if k != 'network'}, 'nonnetwork_fields_unchanged')
                actual = m.q_values(loaded)
                increments = [F.from_float(new) - F.from_float(old) for old, new in zip(theta, actual)]
                norm1, norminf = sum(abs(x) for x in increments), max(abs(x) for x in increments)
                domain = norm1 <= 128 and norminf <= 16
                candidate_scores, exponent = exact_scores(actual)
                slacks, violations = [], []
                for row_index, description in enumerate(descriptions):
                    s, winner, opponent = (description[k] for k in ('state', 'winner', 'opponent'))
                    nq = int(winner in Q_ACTIONS) + int(opponent in Q_ACTIONS)
                    slack = candidate_scores[s][winner] - candidate_scores[s][opponent]
                    slack -= (1 << (exponent - 20)) + nq * (1 << (exponent - 35))
                    value = F(slack, 1 << exponent)
                    slacks.append(str(value))
                    if slack < 0:
                        violations.append({'row': row_index, 'description': description, 'slack': str(value)})
                check(len(slacks) == len(descriptions), 'full_final_constraint_count')
                gate = {'pass': domain and not violations, 'budget': domain, 'L1': str(norm1), 'Linf': str(norminf),
                        'changed_words': len(changed), 'changed_indices': changed, 'constraints': len(descriptions),
                        'constant_comparisons': len(constants) + len(target_constants), 'protected_words': 4177,
                        'minimum_slack': str(min(F(x) for x in slacks)), 'violations': violations,
                        'margin': str(DELTA), 'per_q_roundoff': str(EPSILON)}
                slack_pin = save(f'{index:02d}.EXACT_SLACKS.json.gz',
                                 {'candidate_sha256': candidate_pin['sha256'], 'target_sha256': target_pin['sha256'],
                                  'slacks': slacks}, compressed=True)
                status.update(candidate=candidate_pin, exact_gate=gate, exact_slacks=slack_pin,
                              status='EXACT_PROPOSAL_REQUIRES_NATIVE' if gate['pass'] else 'SERIALIZED_PROPOSAL_FAILED_EXACT_GATE')
            status['elapsed_seconds'] = time.perf_counter() - elapsed
            status['receipt'] = save(f'{index:02d}.PRIMARY_RESULT.json', status)
            report['targets'].append(status)
            systems[index] = (target_descriptions, target_constants)
            print(json.dumps({'phase': 'primary', 'index': index, 'status': status['status'], 'solve_seconds': solve_seconds}), flush=True)
        check(len(report['targets']) == 25 and [r['index'] for r in report['targets']] == list(range(25)),
              'complete_fixed_target_menu')
        check(sum(r['status'] == 'EXCLUDED_NON_SUBMIT_TARGET' for r in report['targets']) == 6
              and report['candidate_optimizer_calls'] == 19, 'prespecified_proposal_count')
        save('PRIMARY_MENU_COMPLETE.json', {'targets': report['targets'], 'candidate_optimizer_calls': report['candidate_optimizer_calls'],
                                            'new_model_calls': 0, 'utc': datetime.now(timezone.utc).isoformat()})

        for status in report['targets']:
            if status['status'] != 'NUMERICALLY_INFEASIBLE_NOT_PROVEN':
                continue
            index = status['index']
            target_descriptions, target_constants = systems[index]
            descriptions = preservation + target_descriptions
            target_a, target_b = numerical_matrix(target_descriptions)
            matrix = vstack((common_a, target_a, aux_a), format='csr')
            internal_b = np.r_[common_b, target_b, aux_b]
            action_count = len(descriptions)
            b_relaxed = internal_b.copy()
            b_relaxed[:action_count] = np.nextafter(np.nextafter(internal_b[:action_count], np.inf) + float(DELTA), np.inf)
            shifted = b_relaxed - matrix @ lower
            wide = matrix @ diags(upper - lower)
            rows_count, columns_count = matrix.shape
            dual_a = hstack((-wide.T, -eye(columns_count)), format='csr')
            dual_c = np.r_[shifted, np.ones(columns_count)]
            dual_eq = csr_matrix((np.ones(rows_count), (np.zeros(rows_count, dtype=np.int32), np.arange(rows_count))),
                                 shape=(1, rows_count + columns_count))
            save(f'{index:02d}.CERTIFICATE_STARTED.json',
                 {'utc': datetime.now(timezone.utc).isoformat(), 'options': options,
                  'primary_receipt': status['receipt'], 'original_margin': str(DELTA)})
            report['certificate_optimizer_calls'] += 1
            clock = time.perf_counter()
            certificate_solution = linprog(dual_c, A_ub=dual_a, b_ub=np.zeros(columns_count),
                                           A_eq=dual_eq, b_eq=[1.], bounds=(0, None), method='highs-ds', options=options)
            elapsed = time.perf_counter() - clock
            certificate_record = {'new_optimizer_calls': 1, 'elapsed_seconds': elapsed,
                                  'solver_status': int(certificate_solution.status), 'solver_success': bool(certificate_solution.success),
                                  'solver_output': save(f'{index:02d}.CERTIFICATE_SOLVER.json.gz',
                                                        m.plain(dict(certificate_solution)), compressed=True),
                                  'exact_infeasible': False, 'status': 'NO_VALID_DUAL_PROPOSAL'}
            if certificate_solution.success and certificate_solution.x is not None and np.isfinite(certificate_solution.x).all():
                weights = [F.from_float(max(0., float(x))) for x in certificate_solution.x[:rows_count]]
                check(len(weights) == rows_count, 'complete_certificate_dual')
                support = [i for i, value in enumerate(weights) if value]
                transposed = [F(0)] * 294
                weighted_rhs = F(0)
                witness_rows, contexts = [], {}
                for row_index in support:
                    if row_index < action_count:
                        description = descriptions[row_index]
                        coef = {j: F.from_float(v) for j, v in coefficients(description).items()}
                        exact_rhs = F(rhs(description, False), 1 << old_exp)
                        sid = description['state']
                        if str(sid) not in contexts:
                            contexts[str(sid)] = {'location': locations[sid], 'hidden_f64le': hidden_raw[384 * sid:384 * (sid + 1)].hex(),
                                                  'scores_f64le': b''.join(struct.pack('<d', x) for x in scores[sid]).hex(),
                                                  'state_record': state_records[sid]}
                    else:
                        auxiliary = row_index - action_count
                        description = {'kind': 'auxiliary', 'auxiliary_index': auxiliary}
                        coef = ({auxiliary // 2: F(1 if auxiliary % 2 == 0 else -1), 147 + auxiliary // 2: F(-1)}
                                if auxiliary < 294 else {j: F(1) for j in range(147, 294)})
                        exact_rhs = F(0 if auxiliary < 294 else 128)
                    stored_row = matrix.getrow(row_index)
                    check({int(j): F.from_float(float(v)) for j, v in zip(stored_row.indices, stored_row.data)} == coef,
                          'certificate_actual_coefficient_binding')
                    internal_exact = exact_rhs - DELTA if row_index < action_count else exact_rhs
                    stored_rhs = float(internal_b[row_index])
                    expected_rhs = float(internal_exact)
                    if F.from_float(expected_rhs) > internal_exact:
                        expected_rhs = math.nextafter(expected_rhs, -math.inf)
                    check(struct.pack('<d', stored_rhs) == struct.pack('<d', expected_rhs),
                          'certificate_actual_internal_rhs_binding')
                    weight = weights[row_index]
                    for j, value in coef.items(): transposed[j] += weight * value
                    weighted_rhs += weight * exact_rhs
                    witness_rows.append({'index': row_index, 'description': description, 'weight': str(weight),
                                         'coefficients': {str(j): str(v) for j, v in coef.items()}, 'original_rhs': str(exact_rhs)})
                lower_exact, upper_exact = [F(-16)] * 147 + [F(0)] * 147, [F(16)] * 294
                minimum = sum(v * (lower_exact[j] if v >= 0 else upper_exact[j]) for j, v in enumerate(transposed))
                contradiction = minimum - weighted_rhs
                witness = {'schema': 'hepta.terminal-preserving.fixed-target-box-contradiction.v1',
                           'plan_sha256': sha(plan_raw), 'construction_seal': construction_seal, 'target': status['target'],
                           'target_index': index, 'original_delta': str(DELTA), 'epsilon': str(EPSILON),
                           'old_q_f64le': b''.join(struct.pack('<d', x) for x in theta).hex(),
                           'action_count': action_count, 'inequality_count': rows_count,
                           'contexts': contexts, 'rows': witness_rows, 'lower': list(map(str, lower_exact)),
                           'upper': list(map(str, upper_exact)), 'transpose_times_dual': list(map(str, transposed)),
                           'weighted_rhs': str(weighted_rhs), 'minimum_on_box': str(minimum),
                           'contradiction': str(contradiction), 'sum_weights': str(sum(weights))}
                certificate_record.update(exact_infeasible=contradiction > 0,
                                          status='EXACT_FIXED_TARGET_INFEASIBLE' if contradiction > 0 else 'INCONCLUSIVE_EXACT_BOUND',
                                          contradiction=str(contradiction), contradiction_display=float(contradiction),
                                          support_rows=len(support), support_states=len(contexts),
                                          witness=save(f'{index:02d}.EXACT_WITNESS.json.gz', witness, compressed=True))
            status['negative_certificate'] = certificate_record
            save(f'{index:02d}.CERTIFICATE_RESULT.json', certificate_record)
            if certificate_record['exact_infeasible']:
                status['status'] = 'EXACT_FIXED_TARGET_INFEASIBLE'
            print(json.dumps({'phase': 'certificate', 'index': index, 'status': certificate_record['status'],
                              'elapsed_seconds': elapsed}), flush=True)
        check(report['certificate_optimizer_calls'] <= 19, 'prespecified_certificate_count')
        accepted = [entry for entry in report['targets'] if entry['status'] == 'EXACT_PROPOSAL_REQUIRES_NATIVE']
        selection = {'complete_target_count': 25, 'exact_candidates': len(accepted),
                     'rule': 'first original target index after every fixed primary and certificate result is retained',
                     'candidate_selected_from_native_feedback': False, 'selected': accepted[0] if accepted else None}
        selection_pin = save('SELECTION.json', selection)
        report.update(selection=selection_pin, exact_candidates=len(accepted),
                      target_status_counts=dict(Counter(entry['status'] for entry in report['targets'])))
        if accepted:
            report.update(status='COMPLETE_EXACT_PROPOSAL_REQUIRES_NATIVE', native_eligible=True,
                          selected_target_index=accepted[0]['index'], selected_candidate=accepted[0]['candidate'])
        else:
            eligible = [entry for entry in report['targets'] if entry['status'] != 'EXCLUDED_NON_SUBMIT_TARGET']
            all_certified = all(entry['status'] == 'EXACT_FIXED_TARGET_INFEASIBLE' for entry in eligible)
            report.update(status='COMPLETE_FIXED_MENU_CERTIFIED_INFEASIBLE' if all_certified else 'COMPLETE_NO_EXACT_CANDIDATE',
                          all_eligible_targets_certified_infeasible=all_certified)
    except BaseException as exc:
        report.update(status='FAILED', native_eligible=False,
                      failure={'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()})
    finally:
        try:
            for path in m.PINS:
                read(path)
            check((HERE / 'PLAN.json').read_bytes() == plan_raw, 'plan_unchanged')
            report['inputs_unchanged'] = True
        except BaseException as exc:
            report.update(status='FAILED_INPUT_RECHECK', native_eligible=False, inputs_unchanged=False,
                          input_recheck_error=repr(exc))
        signal.setitimer(signal.ITIMER_REAL, 0)
        report.update(finished_utc=datetime.now(timezone.utc).isoformat(), wall_seconds=time.perf_counter() - start,
                      cpu_seconds=time.process_time(), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      checks=current_counts(), check_count=sum(m.CHECKS.values()))
        result_pin = save('RESULT.json', report, final=True)
        print(json.dumps({'status': report['status'], 'result': result_pin,
                          'candidate_optimizer_calls': report['candidate_optimizer_calls'],
                          'certificate_optimizer_calls': report['certificate_optimizer_calls'],
                          'native_eligible': report['native_eligible'],
                          'selected_target_index': report.get('selected_target_index'),
                          'target_status_counts': report.get('target_status_counts'),
                          'wall_seconds': report['wall_seconds']}), flush=True)
    return 1 if report['status'].startswith('FAILED') else 0


if __name__ == '__main__':
    raise SystemExit(main())
