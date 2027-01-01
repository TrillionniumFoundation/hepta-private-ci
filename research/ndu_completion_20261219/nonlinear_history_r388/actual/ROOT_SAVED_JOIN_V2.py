"""Join complete saved actual bytes and exact witnesses without rerunning a solver."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

WORK = Path('/workspace/scratch/282018167c22')
SOURCE = WORK / 'r388_nonlinear_source_v2'
RUN = WORK / 'r388_nonlinear_history_execution_v2'
EXT = WORK / 'r388_nonlinear_history_execution_v2_external'
pins = {}


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path):
    raw = path.read_bytes()
    pins[str(path.relative_to(WORK))] = pin(raw)
    return raw


def doc(path):
    return json.loads(read(path))


def exact(value):
    if type(value) is dict and set(value) == {'numerator_hex', 'denominator_hex'}:
        n, d = int(value['numerator_hex'], 16), int(value['denominator_hex'], 16)
        assert d > 0
        result = F(n, d)
        assert (result.numerator, result.denominator) == (n, d)
        return result
    if type(value) is dict:
        return {k: exact(v) for k, v in value.items()}
    if type(value) is list:
        return [exact(v) for v in value]
    return value


def wire(value):
    assert type(value) is list and len(value) == 2 and all(type(x) is str for x in value)
    return F(int(value[0]), int(value[1]))


def main():
    terminal = doc(SOURCE / 'TERMINAL_TOOL.json')
    assert terminal['exit_code'] == 0 and terminal['output'] == ''
    freeze_raw = read(RUN / 'RUN_FREEZE.json')
    freeze = json.loads(freeze_raw)
    request = doc(SOURCE / 'LOCAL_REQUEST.json')
    assert freeze_raw == read(SOURCE / 'RUN_FREEZE.json')
    assert pin(freeze_raw) == request['freeze']
    assert str(RUN) == freeze['execution_root'] == request['cwd']
    assert read(EXT / 'REQUEST.original.json') == read(SOURCE / 'LOCAL_REQUEST.json')
    transport = doc(RUN / 'transport_v1/RESULT.json')
    assert transport == doc(EXT / 'LAUNCHER.stdout.original')
    assert read(EXT / 'LAUNCHER.stderr.original') == b''
    assert transport['launch_attempted'] and transport['launch_returned'] and transport['terminal_known']
    assert transport['exit_code'] == 0 and not transport['timed_out'] and not transport['termination_requested']
    assert transport['first_error'] is None and not transport['secondary_errors'] and not transport['io_errors']
    for name, filename in [('stdout', 'STDOUT.original'), ('stderr', 'STDERR.original')]:
        assert transport[name] == dict(**pin(read(RUN / 'transport_v1' / filename)), complete_after_terminal=True)
    owner_summary = doc(RUN / 'transport_v1/STDOUT.original')
    actual_raw = read(RUN / 'actual_v1/RESULT.json')
    assert owner_summary['result'] == pin(actual_raw) == {
        'bytes': 1621089, 'sha256': 'b50aa6efc1f0414f56e39394ee74c761aa1b10d1c0f1337d96fb2dc7a3cbdbd2'}
    assert owner_summary['status'] == owner_summary['scientific_status'] == 'PASS'
    assert owner_summary['complete_result_retained'] and owner_summary['first_error'] is None
    assert owner_summary['retention_error'] is None and not owner_summary['secondary_errors']
    actual = exact(json.loads(actual_raw))
    start = doc(RUN / 'actual_v1/START.json')
    assert actual['status'] == 'PASS' and actual['first_error'] is None and not actual['secondary_errors']
    assert start['operation_key'] == actual['operation_key'] == freeze['operation_key']
    assert start['freeze'] == pin(freeze_raw)
    assert start['sources_before'] == actual['sources_before'] == actual['sources_after'] == freeze['files']
    for name, expected in freeze['files'].items():
        assert pin(read(RUN / name)) == expected and read(RUN / name) == read(SOURCE / name)
    executable = Path(freeze['interpreter']['path'])
    assert pin(executable.read_bytes()) == freeze['interpreter']['pin']
    assert actual['interpreter_before'] == actual['interpreter_after'] == start['interpreter_before'] == freeze['interpreter']['pin']
    environment = actual['environment']
    assert environment == start['environment'] and len(environment['affinity']) == 1 and environment['nice'] >= 15
    assert environment['limits'] == dict(RLIMIT_AS=[536870912]*2, RLIMIT_CORE=[0, 0],
        RLIMIT_CPU=[120, 150], RLIMIT_FSIZE=[67108864]*2, RLIMIT_NOFILE=[64]*2)
    q = actual['qualification']
    assert q['status'] == 'PASS' and q['first_error'] is None and q['final_retention_error'] is None
    assert q['current_case_index'] is None and q['inconclusive_cases'] == 0
    cases = q['cases']
    assert [r['id'] for r in cases] == [f'N{i:02}' for i in range(1, 9)] + [f'X{i:02}' for i in range(1, 9)]
    assert [r['status'] for r in cases] == ['CERTIFIED']*8 + ['EXPECTED_REFUSAL']*8
    checks = q['preflight_checks'] + [c for row in cases for c in row['checks']] + q['final_checks']
    assert [c['index'] for c in checks] == list(range(1, 4217)) and all(c['passed'] is True for c in checks)
    assert q['predicates_entered'] == q['predicates_passed'] == owner_summary['checks_passed'] == 4216
    hcalls = [call for row in cases for call in row['candidate_journal']['h_calls']]
    assert len(hcalls) == 44 and all(c['entered'] and c['returned'] and c['first_error'] is None for c in hcalls)
    assert sum(c['mode'] == 'POINT' for c in hcalls) == 24
    assert sum(c['mode'] == 'INVERSE' for c in hcalls) == 20
    assert sum(c['h_journal']['h_calls_entered'] for c in hcalls) == 133
    assert sum(len(c['h_journal']['steps']) for c in hcalls) == 83
    assert sum((c['h_journal']['work'].get('grid') or {}).get('operations', 0) for c in hcalls) == 346714
    reference = q['independent']
    assert reference['status'] == 'PASS' and reference['h']['first_error'] is None
    points = reference['h']['points']
    assert len(points) == 26 and all(p['status'] == 'ENCLOSED' and p['first_error'] is None for p in points)
    used, inverse_count = [], 0
    for row in cases[:8]:
        by_label = {row['id'] + '.' + c['label']: c for c in row['candidate_journal']['h_calls']}
        for check in row['independent_inverse_checks']:
            inverse_count += 1
            result = by_label[check['label']]['h_journal']['result']
            assert check['status'] == 'CERTIFIED' and check['returned_bracket'] == result['bracket'] and check['rhs'] == result['rhs']
            if check['method'] == 'INDEPENDENT_H_ENDPOINT_INEQUALITIES':
                i, j = check['point_indices']
                assert [points[i]['x'], points[j]['x']] == check['returned_bracket']
                assert [points[i]['interval'], points[j]['interval']] == check['point_bands']
                assert points[i]['coefficients'] == points[j]['coefficients'] == result['coefficients']
                assert check['point_bands'][0][1] <= check['rhs'][0] <= check['rhs'][1] <= check['point_bands'][1][0]
                used.extend([i, j])
            else:
                assert check['method'] == 'EXACT_ZERO_OR_AFFINE' and check['point_indices'] == []
                a, b = result['coefficients']
                if b == 0:
                    assert [a*x for x in result['bracket']] == result['rhs']
                else:
                    assert result['rhs'] == result['bracket'] == [F(0), F(0)]
    assert inverse_count == 20 and used == list(range(26))
    root_intervals = {}
    for root in reference['root_bisections']:
        value, prior = root['radicand'], [F(1), F(2)]
        assert root['status'] == 'COMPLETE' and len(root['steps']) == 192
        for i, step in enumerate(root['steps']):
            assert step['index'] == i and step['status'] == 'COMPLETE' and step['before'] == prior
            middle = sum(prior)/2
            assert step['middle'] == middle and step['square'] == middle*middle
            branch = 'LOW' if middle*middle < value else 'HIGH'
            assert step['branch'] == branch and middle*middle != value
            prior = [middle, prior[1]] if branch == 'LOW' else [prior[0], middle]
            assert step['after'] == prior and prior[0]**2 <= value <= prior[1]**2
        assert root['result'] == prior
        root_intervals[value] = prior
    assert set(root_intervals) == {F(65, 64), F(67, 64), F(17, 16)}
    for row in reference['scenario_rows']:
        p, y = row['probabilities'], row['payoffs']
        assert len(p) == len(y) and sum(p) == 1 and all(x >= 0 for x in p)
        mean = sum(a*b for a, b in zip(p, y))
        second = sum(a*b*b for a, b in zip(p, y))
        variance = sum(a*(b-mean)**2 for a, b in zip(p, y))
        assert row['status'] == 'COMPLETE' and row['mean'] == mean and row['second'] == second
        assert row['variance'] == variance == second-mean*mean
        beta, delta = row['beta'], row['delta']
        radicand = 1+variance/delta
        sqrt_band = [F(1), F(1)] if variance == 0 else root_intervals.get(radicand)
        expected = [mean, mean] if beta == 0 else [mean-beta*delta*(sqrt_band[1]-1), mean-beta*delta*(sqrt_band[0]-1)]
        assert row['F'] == expected
    roots = [r for row in cases for r in row['candidate_journal']['roots']]
    assert len(roots) == 4
    for root in roots:
        rad, k, n = wire(root['radicand']), root['bits'], int(root['integer_root'])
        numerator = rad.numerator << (2*k)
        assert root['status'] == 'COMPLETE' and int(root['integer_quotient']) == numerator//rad.denominator
        assert int(root['scaled_numerator']) == numerator
        assert int(root['scaled_lower_square']) == n*n*rad.denominator <= numerator
        assert int(root['scaled_next_square']) == (n+1)**2*rad.denominator > numerator
        assert wire(root['result']['lo']) <= wire(root['result']['hi'])
        assert wire(root['result']['lo'])**2 <= rad <= wire(root['result']['hi'])**2
    summary = q['summary']
    assert summary['candidate_LP_rows'] == sum(len(r['independent_lps']) for r in cases) == 59
    assert summary['RHS_compressions'] == sum(len(r['candidate_journal']['rhs_compressions']) for r in cases) == 32
    assert summary['backups'] == sum(len(r['candidate_journal']['backups']) for r in cases) == 30
    assert actual['actual_generator_admitted'] is False and actual['HIA_execution'] is False
    assert not actual['new_model_calls'] and not actual['provider_calls']
    assert summary['machine_FP_bridge_established'] is False and summary['actual_R381_operator_admitted'] is False
    result = dict(schema='hepta.nonlinear-history.root-saved-join.v1', status='PASS',
                  operation_key=freeze['operation_key'], actual=pin(actual_raw),
                  frozen_members=22, source_and_interpreter_before_after_equal=True,
                  outer_and_child_exit=0, complete_dual_streams=True, exact_predicates=4216,
                  strict_reference_endpoint_checks=13, exact_inverse_checks=7,
                  independent_saved_root_steps_rechecked=576, independent_moment_rows_rechecked=21,
                  candidate_integer_square_witnesses_rechecked=4, summary=summary,
                  saved_output_shape=q['output_shape'], full_input_pins=pins,
                  scientific_entry_calls_by_this_verifier=0, HIA_execution=False,
                  actual_generator_or_machine_FP_admission=False,
                  scope='Completed declared finite-history problem; witness rechecks reuse saved inputs, never rerun either solver.')
    with (SOURCE / 'ROOT_SAVED_JOIN.json').open('x') as output:
        json.dump(result, output, indent=2)
        output.write('\n')
    print(json.dumps(dict(status='PASS', root_join=pin((SOURCE/'ROOT_SAVED_JOIN.json').read_bytes()),
                         result=pin(actual_raw), scientific_entry_calls=0)))


if __name__ == '__main__':
    main()
