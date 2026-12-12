"""Bounded constructive integer witness search under a prewritten protocol."""

from copy import deepcopy
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import time

HERE = Path(__file__).parent
OUT = HERE / 'integer_constructive_v2'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, obj):
    with Path(path).open('x') as stream:
        json.dump(obj, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def ceildiv(a, b):
    assert b > 0
    return -((-a) // b)


def main():
    protocol = json.loads((OUT / 'PROTOCOL.json').read_text())
    assert protocol['source_sha256'] == sha(__file__)
    assert protocol['exact_review_sha256'] == sha(HERE / 'INDEPENDENT_EXACT_REVIEW.json')
    assert protocol['face_reference_sha256'] == sha(HERE / 'integer_smt_v1/LOWER_FACE_REFERENCE.json')
    assert protocol['necessary_cut_sha256'] == sha(HERE / 'integer_smt_v1/NECESSARY_DEFICIT_CUT.json')
    audit_spec = importlib.util.spec_from_file_location('independent', HERE / 'independent_exact_review.py')
    audit = importlib.util.module_from_spec(audit_spec)
    audit_spec.loader.exec_module(audit)
    review = json.loads((HERE / 'INDEPENDENT_EXACT_REVIEW.json').read_text())
    face = json.loads((HERE / 'integer_smt_v1/LOWER_FACE_REFERENCE.json').read_text())
    cut = json.loads((HERE / 'integer_smt_v1/NECESSARY_DEFICIT_CUT.json').read_text())
    request_path = Path(review['source_manifest'][0]['snapshot_path'])
    assert sha(request_path) == protocol['request_sha256']
    request = json.loads(request_path.read_text())
    head, Q, BOUND = request['parent'], audit.Q, audit.BOUND
    rows = [('guard', r) for r in request['guards']] + [('target', r) for r in request['targets']]
    parent = [audit.forward(head, r['features_q24']) for _, r in rows]
    width, count = head['input_width'], 32
    indices = [width if v['kind'] == 'bias' else v['index'] for v in request['plan']['mask']]
    assert width == 3072 and head['action_width'] == 2 and len(indices) == count
    features = [[Q if j == width else r['features_q24'][j] for j in indices] for _, r in rows]
    deltas = list(face['updates_q24'])
    K = protocol['K_q24']
    assert K == face['K'] == cut['K']
    assert ceildiv(cut['necessary_combined_accumulator'] - cut['parent_combined_accumulator'],
                   2 * cut['sum_abs_contrast']) == K
    parent_params = [[head['bias_q24'][a] if j == width else head['weights_q24'][a * width + j]
                      for j in indices] for a in range(2)]
    base_acc = [[parent[r]['accumulators'][a] + sum(deltas[a*count+k] * features[r][k] for k in range(count))
                 for a in range(2)] for r in range(len(rows))]
    fix_row = next(i for i, (_, r) in enumerate(rows) if r['request_id'] == protocol['drift_repair_request_id'])
    hard_guard = next(i for i, (_, r) in enumerate(rows) if r['request_id'] == cut['guard_request_id'])
    hard_target = next(i for i, (_, r) in enumerate(rows) if r['request_id'] == cut['target_request_id'])
    assert rows[hard_guard][0] == 'guard' and rows[hard_target][0] == 'target'
    repair_parameter = protocol['drift_repair_parameter_index']
    repair_action, repair_k = divmod(repair_parameter, count)
    assert repair_action == 1 and repair_k == 10
    low_score = parent[fix_row]['action_logits_q24'][1] - rows[fix_row][1]['maximum_logit_change_q24']
    assert low_score > 0 and features[fix_row][repair_k] > 0
    repair = max(0, ceildiv(low_score * Q - base_acc[fix_row][1], features[fix_row][repair_k]))
    deltas[repair_parameter] += repair
    acc_with_repair = [[v[0], v[1] + repair * f[repair_k]] for v, f in zip(base_acc, features)]
    moving = protocol['moving_parameter_index']
    assert moving == 19 and cut['feature_contrasts_q24'][moving] == -5
    assert deltas[moving] == K
    assert indices[31] == width
    assert features[hard_guard][10] == features[hard_target][10] == Q
    max_u = min(protocol['maximum_u'], cut['integer_deficit_budget'] // 5)
    assert max_u == protocol['maximum_u']
    attempts, chosen = [], None
    begin = time.perf_counter()
    for u in range(max_u + 1):
        base_scores = [[audit.trunc0(acc[0] - u * f[moving], Q), audit.trunc0(acc[1], Q)]
                       for acc, f in zip(acc_with_repair, features)]
        guard_gap = base_scores[hard_guard][0] - base_scores[hard_guard][1]
        target_gap = base_scores[hard_target][1] - base_scores[hard_target][0]
        lower_bias = 1 - guard_gap
        upper_bias = rows[hard_target][1]['minimum_margin_q24'] - target_gap
        upper_bias = -upper_bias
        item = {'u': u, 'hard_gap_sum_q24': guard_gap + target_gap}
        if lower_bias > upper_bias:
            item['outcome'] = 'no_common_integer_bias_for_hard_pair'
            attempts.append(item)
            continue
        bias = min(max(0, lower_bias), upper_bias)
        trial = deltas.copy()
        trial[moving] -= u
        trial[31] += bias
        failures = []
        if max(abs(v) for v in trial) > K:
            failures.append('linf_bound')
        if any(not -BOUND <= parent_params[a][k] + trial[a*count+k] <= BOUND
               for a in range(2) for k in range(count)):
            failures.append('parameter_box')
        for row_index, ((role, row), acc, f) in enumerate(zip(rows, acc_with_repair, features)):
            new_acc = [acc[0] - u * f[moving] + bias * Q, acc[1]]
            if row_index in (hard_guard, hard_target):
                assert acc[0] - u * f[moving] >= 0 and new_acc[0] >= 0
            scores = [audit.trunc0(v, Q) for v in new_acc]
            if any(not -BOUND <= v <= BOUND for v in scores):
                failures.append(row['request_id']+':score_range')
                continue
            target = parent[row_index]['unique_action'] if role == 'guard' else row['action_index']
            margin = 1 if role == 'guard' else row['minimum_margin_q24']
            if scores[target] - scores[1-target] < margin:
                failures.append(row['request_id']+':winner_margin')
            if role == 'guard' and max(abs(v-old) for v, old in zip(scores, parent[row_index]['action_logits_q24'])) > row['maximum_logit_change_q24']:
                failures.append(row['request_id']+':logit_drift')
        item.update(bias_shift_q24=bias, failures=failures, outcome='pass' if not failures else 'integer_rejected')
        attempts.append(item)
        if not failures:
            chosen = trial
            break
    elapsed = time.perf_counter()-begin
    result = {'schema': 'hepta-q24-constructive-integer-lower-witness-v2',
              'protocol_sha256': sha(OUT / 'PROTOCOL.json'), 'source_sha256': sha(__file__),
              'complete': True, 'K_q24': K, 'drift_repair_increment_q24': repair,
              'attempts': attempts, 'candidate_count': len(attempts),
              'search_wall_seconds': elapsed, 'new_optimizer_calls': 0,
              'new_native_runtime_calls': 0, 'new_model_calls': 0, 'new_backward_calls': 0,
              'passed': chosen is not None, 'exact_integer_contract_optimum_proved': False}
    if chosen is not None:
        candidate = deepcopy(head)
        for a in range(2):
            for k, index in enumerate(indices):
                if index == width:
                    candidate['bias_q24'][a] += chosen[a*count+k]
                else:
                    candidate['weights_q24'][a*width+index] += chosen[a*count+k]
        observations = []
        for i, (role, row) in enumerate(rows):
            actual = audit.forward(candidate, row['features_q24'])
            before = parent[i]
            target = before['unique_action'] if role == 'guard' else row['action_index']
            gap = actual['action_logits_q24'][target] - actual['action_logits_q24'][1-target]
            drift = max(abs(v-old) for v, old in zip(actual['action_logits_q24'], before['action_logits_q24']))
            assert all(actual[k] == before[k] for k in ('value_q24', 'uncertainty_q24', 'abstain'))
            assert not actual['abstain'] and actual['unique_action'] == target
            assert gap >= (1 if role == 'guard' else row['minimum_margin_q24'])
            if role == 'guard':
                assert drift <= row['maximum_logit_change_q24']
            observations.append({'role': role, 'request_id': row['request_id'], 'action_logits_q24': actual['action_logits_q24'],
                                 'unique_action': actual['unique_action'], 'gap_q24': gap,
                                 'maximum_logit_change_q24': drift,
                                 'value_q24': actual['value_q24'], 'uncertainty_q24': actual['uncertainty_q24'],
                                 'abstain': actual['abstain'], 'passed': True})
        actual_K = max(abs(v) for v in chosen)
        assert actual_K == K
        selected = deepcopy(request)
        selected['plan']['action_updates'] = [[{'numerator': str(chosen[a*count+k]), 'denominator': str(Q)}
                                               for k in range(count)] for a in range(2)]
        with (OUT / 'SELECTED_REQUEST.json').open('x') as stream:
            json.dump(selected, stream, sort_keys=True, separators=(',', ':'), allow_nan=False)
            stream.write('\n')
        result.update(updates_q24=[chosen[:count],chosen[count:]], integer_reference_checks=observations,
                      selected_request_sha256=sha(OUT/'SELECTED_REQUEST.json'),
                      proven_integer_lower_bound_q24=K, feasible_integer_upper_bound_q24=actual_K,
                      exact_integer_contract_optimum_proved=True,
                      native_materialization_and_identity_pending=True,
                      independent_full_head_reference_evaluations=32)
    save(OUT / 'RESULT.json', result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('updates_q24','integer_reference_checks','attempts')},sort_keys=True))


if __name__ == '__main__':
    main()
