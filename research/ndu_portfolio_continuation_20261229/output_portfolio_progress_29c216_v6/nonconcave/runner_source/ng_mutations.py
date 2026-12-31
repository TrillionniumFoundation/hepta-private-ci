"""Registered saved mutations, stored losslessly as a complete base plus exact patch.

No optimizer/root builder is imported. The cap-zero control reuses seven saved
and verified initial records and changes only the registered split budget.
"""
from fractions import Fraction as F
from ng_io import need, encode, parse, pin, same


def clone(value):
    return parse(encode(value), finite_float=True)


def domains(spec):
    values = [('N02', 'INPUT_SEQUENCE', 'r', '0000'),
              ('N03', 'INPUT_ID', 'id', True),
              ('N04', 'INPUT_ID', 'id', 'x' * 65),
              ('N05', 'INPUT_RATIONAL', 'beta', str(1 << 64)),
              ('N06', 'SPLIT_CAP', 'max_splits', 2048.0)]
    rows = []
    for identity, code, key, value in values:
        bad = clone(spec)
        bad[key] = value
        rows.append({'id': identity, 'expected_code': code, 'input_json': encode(bad).decode()})
    return rows


def qualification_negatives(qualify, spec):
    result = []
    for row in domains(spec):
        try:
            qualify(parse(row['input_json'].encode(), finite_float=True))
        except ValueError as exc:
            actual = str(exc)
        else:
            actual = 'ACCEPTED'
        result.append(row | {'actual_code': actual, 'rejected_as_registered': actual == row['expected_code']})
        need(actual == row['expected_code'], 'PRODUCER_DOMAIN_NEGATIVE_ACCEPTED')
    return result


def cap_zero_control(records, spec):
    need([r['type'] for r in records[:7]] == ['input'] + ['point'] * 5 + ['cell'], 'CONTROL_PREFIX')
    rows = clone(records[:7])
    expected = clone(spec)
    expected['max_splits'] = 0
    rows[0]['spec'] = expected
    points = rows[1:6]
    chosen = max(range(5), key=lambda i: F(points[i]['value'][0]))
    lower = F(points[chosen]['value'][0])
    upper = F(rows[6]['upper'])
    need(lower == F(1, 2) and upper == F(7, 8) and upper - lower > F(expected['epsilon']),
         'REGISTERED_CAP_ZERO_GAP')
    final = {'type': 'final', 'id': expected['id'], 'status': 'HOLD_SPLIT_CAP',
             'selected_point': chosen, 'allocation': points[chosen]['a'], 'value': points[chosen]['value'],
             'lower': str(lower), 'upper': str(upper), 'gap': str(upper-lower),
             'epsilon': expected['epsilon'], 'active_cells': [0],
             'counts': {'points': 5, 'cells': 1, 'splits': 0, 'root_constructions': 5,
                        'records_before_final': 7},
             'scope': 'global original-objective interval over Delta4; no neural-model claim'}
    rows.append(final)
    return rows, expected


def change_record(records, index, path, value):
    changed = list(records)
    row = clone(records[index])
    node = row
    for component in path[:-1]:
        node = node[component]
    node[path[-1]] = value
    changed[index] = row
    return changed, row


def run(verify, all_records, specs, trace_descriptors, writer, deadline_ns, producer_domains):
    control, control_spec = cap_zero_control(all_records[1], specs[1])
    control_check = verify(control, control_spec, deadline_ns=deadline_ns)
    control_raw = encode({'spec': control_spec, 'records': control, 'verified': control_check,
                          'basis': trace_descriptors[1]['logical'],
                          'scope': 'Separate cap-zero metadata control, not a fifth fixed solve.'})
    writer.put('CAP_ZERO_CONTROL.json', control_raw)
    bases = {'case0': (all_records[0], specs[0], trace_descriptors[0]['logical']),
             'case1': (all_records[1], specs[1], trace_descriptors[1]['logical']),
             'cap0': (control, control_spec, pin(control_raw))}
    before = {k: pin(encode(v[0])) for k, v in bases.items()}
    first_child = next(i for i, r in enumerate(all_records[1]) if r.get('type') == 'cell' and r['id'] == 1)
    first_finish = next(i for i, r in enumerate(all_records[1]) if r.get('type') == 'split_finish')
    child = all_records[1][first_child]
    replacement_vertex = ([str(int(i == 0)) for i in range(4)]
                          if child['vertices'][0] != ['1', '0', '0', '0']
                          else ['0', '1', '0', '0'])
    jobs = [('N01', 'case0', 0, ['spec', 'max_splits'], 2048.0, 'ORIGINAL_INPUT'),
            ('N07', 'cap0', 1, ['root', 'upper'], '2', 'CANONICAL_ROOT'),
            ('N08', 'cap0', 1, ['root', 'bits'], True, 'ROOT_INPUT'),
            ('N09', 'cap0', 6, ['vertices', 0], ['0', '1', '0', '0'], 'ROOT_CELL'),
            ('N10', 'case1', first_child, ['vertices', 0], replacement_vertex, 'CHILD_GEOMETRY'),
            ('N11', 'case1', first_finish, ['children'], [2, 1], 'SPLIT_COMPLETION'),
            ('N12', 'cap0', 7, ['gap'], '11/8', 'FINAL_GAP'),
            ('N13', 'cap0', 7, ['counts', 'points'], True, 'FINAL_COUNTS'),
            ('N14', 'cap0', 7, ['active_cells'], [], 'FINAL_COVERAGE'),
            ('N15', 'cap0', 7, ['status'], 'HOLD_DEADLINE', 'STOP_PRIORITY'),
            ('N16', 'cap0', 6, ['upper'], '15/8', 'CELL_UPPER')]
    pending = {}
    for identity, base, index, path, value, code in jobs:
        rows, expected, base_pin = bases[base]
        changed, full_record = change_record(rows, index, path, value)
        pending[identity] = (changed, expected, code, {
            'base': base, 'base_pin': base_pin, 'record_index': index, 'path': path,
            'replacement_json': encode(value).decode(), 'full_changed_record_json': encode(full_record).decode(),
            'expected_input_json': encode(expected).decode(), 'mutated_whole_trace_pin': pin(encode(changed)),
            'lossless_representation': 'complete retained base plus exactly one typed replacement'})
    registered_domains = domains(specs[1])
    need(same(producer_domains, [d | {'actual_code': d['expected_code'], 'rejected_as_registered': True}
                                for d in registered_domains]), 'PRODUCER_COMPLETE_DOMAIN_CASES')
    for d in registered_domains:
        bad = parse(d['input_json'].encode(), finite_float=True)
        pending[d['id']] = (all_records[1], bad, d['expected_code'], {
            'base': 'case1', 'base_pin': trace_descriptors[1]['logical'], 'record_index': None, 'path': None,
            'replacement_json': None, 'full_changed_record_json': None,
            'expected_input_json': d['input_json'], 'mutated_whole_trace_pin': before['case1'],
            'lossless_representation': 'complete retained base unchanged, complete invalid expected input'})
    results = []
    need(set(pending) == {'N%02d' % i for i in range(1, 17)}, 'ALL_SIXTEEN_NEGATIVES')
    for identity in sorted(pending):
        rows, expected, code, fixture = pending[identity]
        try:
            verify(rows, expected, deadline_ns=deadline_ns)
        except ValueError as exc:
            actual = str(exc)
        else:
            actual = 'ACCEPTED'
        value = {'id': identity, 'fixture': fixture, 'expected_code': code, 'actual_code': actual,
                 'rejected_as_registered': actual == code}
        writer.json('negative/' + identity + '.json', value)
        results.append({'id': identity, 'expected_code': code, 'actual_code': actual})
        need(actual == code, 'NEGATIVE_NOT_REJECTED_AS_REGISTERED')
    need(all(before[k] == pin(encode(v[0])) for k, v in bases.items()), 'BASE_TRACES_UNCHANGED')
    return {'negative_results': results, 'cap_zero_positive_control': control_check,
            'complete_negative_fixtures': 16, 'reader_verify_calls': 21,
            'new_square_roots': 0, 'producer_imports': 0}
