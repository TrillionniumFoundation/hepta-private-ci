"""Evaluate saved SMT-LIB assertions and full native arithmetic without Z3."""

from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import re

HERE = Path(__file__).parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_sexprs(text):
    tokens = re.findall(r'\(|\)|[^\s()]+', '\n'.join(line.split(';', 1)[0] for line in text.splitlines()))
    index = 0

    def read():
        nonlocal index
        item = tokens[index]
        index += 1
        if item != '(':
            assert item != ')'
            return item
        result = []
        while tokens[index] != ')':
            result.append(read())
        index += 1
        return result

    forms = []
    while index < len(tokens):
        forms.append(read())
    return forms


def evaluate_program(text, values):
    definitions, declared, assertions = {}, [], []

    def ev(node):
        if isinstance(node, str):
            if node in values:
                assert type(values[node]) is int
                return values[node]
            if node in definitions:
                return ev(definitions[node])
            return int(node)
        op, *args = node
        vals = [ev(arg) for arg in args]
        if op == '+':
            return sum(vals)
        if op == '*':
            result = 1
            for value in vals:
                result *= value
            return result
        if op == '-':
            return -vals[0] if len(vals) == 1 else vals[0]-vals[1]
        if op == '<=':
            return all(x <= y for x, y in zip(vals, vals[1:]))
        if op == '>=':
            return all(x >= y for x, y in zip(vals, vals[1:]))
        if op == '=':
            return all(x == y for x, y in zip(vals, vals[1:]))
        if op == 'and':
            return all(vals)
        if op == 'or':
            return any(vals)
        raise ValueError('Unsupported SMT-LIB operator: '+op)

    for form in read_sexprs(text):
        if form[0] in ('set-logic', 'set-option', 'check-sat'):
            continue
        if form[0] == 'declare-const':
            assert form[2] == 'Int'
            declared.append(form[1])
        elif form[0] == 'define-fun':
            assert form[2] == [] and form[3] == 'Int'
            definitions[form[1]] = form[4]
        elif form[0] == 'assert':
            assertions.append(form[1])
        else:
            raise ValueError('Unsupported SMT-LIB command: '+form[0])
    assert set(declared) == set(values)
    failures = [i for i, assertion in enumerate(assertions) if ev(assertion) is not True]
    return {'declared_integer_variables': len(declared), 'defined_integer_accumulators': len(definitions),
            'assertions': len(assertions), 'failures': failures, 'passed': not failures}


def main():
    folder = HERE / 'integer_smt_verify_v3'
    protocol = json.loads((folder / 'PROTOCOL.json').read_text())
    result = json.loads((folder / 'REMOTE_RESULT.json').read_text())
    assert result['completed'] and result['solver_status'] == 'sat'
    assert result['protocol_sha256'] == sha(folder / 'PROTOCOL.json')
    assert result['sat_model_sha256'] == sha(folder / 'REMOTE_SAT_MODEL.json')
    assert result['query_smt2_sha256'] == sha(folder / 'QUERY.smt2')
    model = json.loads((folder / 'REMOTE_SAT_MODEL.json').read_text())['values']
    audit_spec = importlib.util.spec_from_file_location('audit', HERE / 'independent_exact_review.py')
    audit = importlib.util.module_from_spec(audit_spec)
    audit_spec.loader.exec_module(audit)
    review = json.loads((HERE / 'INDEPENDENT_EXACT_REVIEW.json').read_text())
    request_path = HERE / 'integer_constructive_v2/SELECTED_REQUEST.json'
    assert sha(request_path) == protocol['fixed_request_sha256']
    request = json.loads(request_path.read_text())
    original = json.loads(Path(review['source_manifest'][0]['snapshot_path']).read_text())
    unchanged = deepcopy(request)
    unchanged['plan']['action_updates'] = original['plan']['action_updates']
    assert unchanged == original
    updates = [[int(v['numerator']) for v in row] for row in request['plan']['action_updates']]
    assert all(v['denominator'] == str(audit.Q) for row in request['plan']['action_updates'] for v in row)
    flattened = [v for row in updates for v in row]
    assert [model['d_%02d' % i] for i in range(64)] == flattened
    assert max(map(abs, flattened)) == model['t'] == 11442199
    candidate = deepcopy(request['parent'])
    width = candidate['input_width']
    indices = [width if v['kind'] == 'bias' else v['index'] for v in request['plan']['mask']]
    for action in range(2):
        for k, index in enumerate(indices):
            if index == width:
                candidate['bias_q24'][action] += updates[action][k]
            else:
                candidate['weights_q24'][action*width+index] += updates[action][k]
    observations = []
    rows = [('guard', v) for v in request['guards']] + [('target', v) for v in request['targets']]
    for i, (role, row) in enumerate(rows):
        before = audit.forward(request['parent'], row['features_q24'])
        after = audit.forward(candidate, row['features_q24'])
        assert [model['s_%02d_%d' % (i, action)] for action in range(2)] == after['action_logits_q24']
        assert all(before[k] == after[k] for k in ('value_q24','uncertainty_q24','abstain'))
        target = before['unique_action'] if role == 'guard' else row['action_index']
        gap = after['action_logits_q24'][target] - after['action_logits_q24'][1-target]
        drift = max(abs(x-y) for x,y in zip(after['action_logits_q24'], before['action_logits_q24']))
        assert after['unique_action'] == target and not after['abstain']
        assert gap >= (1 if role == 'guard' else row['minimum_margin_q24'])
        if role == 'guard':
            assert drift <= row['maximum_logit_change_q24']
        observations.append({'request_id':row['request_id'],'role':role,'gap_q24':gap,'drift_q24':drift,
                             'scores':after['action_logits_q24'],'auxiliary_numerics_unchanged':True})
    current = evaluate_program((folder / 'QUERY.smt2').read_text(), model)
    assert current['passed'] and current['assertions'] == 495
    # Positive encoding control: the original feasible HiGHS integer point satisfies
    # all 430 original full-contract assertions, using the independent earlier readout.
    old_trial = json.loads(Path(review['source_manifest'][7]['snapshot_path']).read_text())
    control = {'d_%02d'%i:v for i,v in enumerate([v for row in old_trial['updates_q24'] for v in row])}
    control['t'] = 11442277
    for i, row in enumerate(review['trial_recomputations'][0]['readouts']):
        for action in range(2):
            control['s_%02d_%d'%(i,action)] = row['action_logits_q24'][action]
    old = evaluate_program((HERE / 'integer_smt_v1/BASE.smt2').read_text(), control)
    assert old['passed'] and old['assertions'] == 430
    report = {'schema':'hepta-q24-smt-model-independent-integer-review-v3','status':'PASS',
              'source_sha256':sha(__file__),'request_sha256':sha(request_path),
              'z3_result_sha256':sha(folder/'REMOTE_RESULT.json'),'z3_model_sha256':sha(folder/'REMOTE_SAT_MODEL.json'),
              'query_sha256':sha(folder/'QUERY.smt2'),'new_query_assertions':current,
              'original_feasible_point_encoding_control':old,'observations':observations,
              'all_64_deltas_and_all_32_scores_match_full_integer_head':True,
              'native_integer_contract_optimum_q24':11442199,
              'optimality_reason':'This feasible witness meets the previously proved global integer lower bound. Fixed-model SAT is only validation, not the source of the lower bound.',
              'new_solver_calls':0,'new_model_calls':0,'new_backward_calls':0,'native_runtime_calls':0,
              'independent_full_head_reference_evaluations':32}
    out=folder/'INDEPENDENT_MODEL_REVIEW.json'
    with out.open('x') as stream:
        json.dump(report,stream,ensure_ascii=False,indent=2);stream.write('\n')
    print(json.dumps({'status':'PASS','report_sha256':sha(out),'assertions':495,
                      'original_positive_control_assertions':430,'minimum_guard_gap':min(r['gap_q24'] for r in observations if r['role']=='guard'),
                      'target_gap':[r['gap_q24'] for r in observations if r['role']=='target'],
                      'maximum_guard_drift':max(r['drift_q24'] for r in observations if r['role']=='guard')}))


if __name__ == '__main__':
    main()
