"""Transport the frozen jump fixtures; no producer or root builder import.

Complete canonical base traces/diagnostics are retained by the producer. Every
negative stores the full frozen request, including a full replacement record.
The request is a JSON string so intentionally invalid finite floats stay exact.
"""
from ng_io import PART, need, encode, pin, same


def qualification_negatives(qualify, cases):
    from jump_negative_fixtures import input_negatives
    result = []
    for request in input_negatives(cases):
        try:
            qualify(request['mutated_input'])
        except ValueError as exc:
            actual = str(exc)
        else:
            actual = 'ACCEPTED'
        row = {'id': request['id'], 'request_json': encode(request).decode(),
               'expected_code': request['expected_code'], 'actual_code': actual,
               'rejected_as_registered': actual == request['expected_code']}
        result.append(row)
    need(len(result) == 8, 'ALL_EIGHT_DOMAIN_NEGATIVES')
    return result


def run(independent, traces, specs, trace_descriptors, diagnostics, diagnostic_descriptor,
        expected_diagnostics, writer, deadline_ns, producer_domains):
    from jump_negative_fixtures import input_negatives, cap_zero_control, requests, materialize
    expected_domains = [{'id': request['id'], 'request_json': encode(request).decode(),
                         'expected_code': request['expected_code'],
                         'actual_code': request['expected_code'], 'rejected_as_registered': True}
                        for request in input_negatives(specs)]
    need(same(producer_domains, expected_domains), 'PRODUCER_COMPLETE_DOMAIN_CASES')
    by_id = {s['id']: s for s in specs}
    zero = 'zero_jump_parent_regression'
    control_spec, control = cap_zero_control(traces[zero], by_id[zero])
    control_check = independent.verify(control, control_spec, deadline_ns=deadline_ns)
    control_raw = encode({'spec': control_spec, 'records': control, 'verified': control_check,
                          'basis': trace_descriptors[zero],
                          'scope': 'Separate cap-zero saved control, not a fifth fixed solve.'})
    writer.put('CAP_ZERO_CONTROL.json', control_raw, cap=PART)
    bases = {name: pin(encode(rows)) for name, rows in traces.items()}
    diagnostic_before = pin(encode(diagnostics))
    control_before = pin(encode(control))
    pending = requests(specs, traces, diagnostics)
    need([r['id'] for r in pending] == ['N%02d' % i for i in range(1, 21)], 'ALL_TWENTY_NEGATIVES')
    results = []
    for request in pending:
        kind, rows, expected = materialize(request, traces, diagnostics, specs)
        if request['kind'] == 'diagnostic_record':
            base = {'kind': 'diagnostics', 'descriptor': diagnostic_descriptor}
        elif request['kind'] == 'cap_zero_record':
            base = {'kind': 'cap_zero', 'pin': pin(control_raw)}
        else:
            base = {'kind': 'case', 'id': request['base'],
                    'descriptor': trace_descriptors[request['base']]}
        try:
            if kind == 'case':
                independent.verify(rows, expected, deadline_ns=deadline_ns)
            elif kind == 'diagnostics':
                independent.verify_diagnostics(rows, expected_diagnostics, specs, deadline_ns=deadline_ns)
            else:
                raise ValueError('NEGATIVE_MATERIALIZATION_KIND')
        except ValueError as exc:
            actual = str(exc)
        else:
            actual = 'ACCEPTED'
        value = {'id': request['id'], 'request_json': encode(request).decode(),
                 'base': base, 'materialized_kind': kind,
                 'materialized_whole_records_pin': pin(encode(rows)),
                 'complete_expected_input_json': encode(expected).decode(),
                 'expected_code': request['expected_code'], 'actual_code': actual,
                 'rejected_as_registered': actual == request['expected_code'],
                 'lossless_representation': 'full retained base plus full frozen exact request'}
        writer.put('negative/' + request['id'] + '.json', encode(value), cap=PART)
        results.append({'id': request['id'], 'expected_code': request['expected_code'],
                        'actual_code': actual})
        need(actual == request['expected_code'], 'NEGATIVE_NOT_REJECTED_AS_REGISTERED')
    need(all(same(bases[name], pin(encode(rows))) for name, rows in traces.items())
         and same(diagnostic_before, pin(encode(diagnostics)))
         and same(control_before, pin(encode(control))), 'ALL_BASE_EVIDENCE_UNCHANGED')
    return {'negative_results': results, 'cap_zero_positive_control': control_check,
            'complete_negative_fixtures': 20, 'case_negative_verify_calls': 18,
            'diagnostic_negative_verify_calls': 2, 'case_positive_verify_calls': 5,
            'diagnostic_positive_verify_calls': 1, 'new_square_roots': 0,
            'producer_imports': 0}
