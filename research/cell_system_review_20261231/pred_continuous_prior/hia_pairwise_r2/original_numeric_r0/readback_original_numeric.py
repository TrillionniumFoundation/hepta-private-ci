"""Read preserved ZIPs only; no candidate, compiler, VM or native imports."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile

CORE = 'd71b8c398542838e644249282be1e51c214ea1b2d39def5912d8b59351458e44'
ELF = 'ae8bb3b9e9fb3597aeb64a5063799e50e4d8ca1f030a19a0b942422d9d81d7c1'
PREPARED = 'f9fa1753c780d00ef255e568fafbfb18ed624640afeb0121d9638b2c7ac80c89'
CLOSED = '285df4138712d553bcf422052672864116f8efacac6aa2b53236133f8652fab6'
checks = []


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    checks.append(name)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def document(archive, name):
    return json.loads(archive.read(name))


def inspect(prepared_path, closed_path):
    check('prepared archive exact bytes', sha(prepared_path.read_bytes()) == PREPARED)
    check('closed archive exact bytes', sha(closed_path.read_bytes()) == CLOSED)
    with zipfile.ZipFile(prepared_path) as prepared, zipfile.ZipFile(closed_path) as closed:
        check('both archives CRC', prepared.testzip() is None and closed.testzip() is None)
        index = document(closed, 'CLOSED_MEMBER_INDEX.json')['files']
        check('closed namespace exact', len(index) == 196 and len(closed.namelist()) == 197
              and set(closed.namelist()) == {row['path'] for row in index} | {'CLOSED_MEMBER_INDEX.json'})
        for row in index:
            raw = closed.read(row['path'])
            check('payload ' + row['path'], len(raw) == row['bytes'] and sha(raw) == row['sha256'])
        panel = document(prepared, 'panel/PANEL.json')
        check('original panel source and image', panel['original_canonical_core_sha256'] == CORE
              and panel['original_compiled_elf_sha256'] == ELF)
        check('retained Core and ELF', sha(closed.read('FROZEN_CORE.json')) == CORE
              and sha(closed.read('FROZEN_ELF.so')) == ELF)
        scalar, borrowed = [], []
        for case in panel['scalar_cases']:
            scalar.append({'function': case['function'],
                           'arguments': [int(v) for v in case['arguments_decimal']],
                           'expected': {'status': 'returned', 'values': [int(v) for v in case['expected_values_decimal']]}})
        for case in panel['buffer_cases']:
            arguments = [{'bytes_hex': prepared.read('panel/' + row['file']['path']).hex()} for row in case['arguments']]
            buffers = []
            for row in case['expected_buffers']:
                raw = prepared.read('panel/' + row['file']['path'])
                buffers.append({'argument': row['argument'], 'kind': row['kind'], 'byte_length': len(raw), 'sha256': sha(raw)})
            borrowed.append({'function': case['function'], 'arguments': arguments,
                             'expected': {'status': 'returned', 'values': [case['expected_return']], 'buffers': buffers}})
        check('frozen cases from prior oracle', document(closed, 'FROZEN_REFERENCE_CASES.json') == scalar + borrowed
              and document(closed, 'FROZEN_NATIVE_CASES.json') == borrowed and len(scalar) == 16 and len(borrowed) == 20)
        reference = document(closed, 'REFERENCE_RESULT.json')
        report = reference['report']
        check('reference terminal report', reference['returncode'] == 0 and reference['termination_confirmed']
              and reference['status'] == 'returned' and report['complete'] and report['native_code_executed'] is False
              and report['completed_cases'] == report['planned_cases'] == len(report['observations']) == 36)
        vm_steps, vm_rows = [], []
        for i, (observation, case) in enumerate(zip(report['observations'], scalar + borrowed)):
            ledger = observation['ledger']
            resources = ledger['resources']
            check('VM scalar and source ' + str(i), observation['status'] == 'returned'
                  and observation['values'] == case['expected']['values'] == ledger['values']
                  and ledger['program_sha256'] == ledger['input_sha256'] == CORE
                  and ledger['function'] == case['function'] and ledger['source_used'] is False)
            check('VM finite resources ' + str(i), 0 < ledger['steps'] <= (1000000 if i < 16 else 10000000)
                  and resources['allocations'] == resources['frees']
                  and resources['owners_created'] == resources['owners_dropped']
                  and resources['loans_started'] == resources['loans_ended']
                  and all(resources.get(key, 0) == 0 for key in ('live_owners', 'live_bytes', 'live_local_loans', 'live_chains', 'live_chain_nodes')))
            if i >= 16:
                check('VM complete buffer digests ' + str(i), observation['buffers'] == case['expected']['buffers'])
            vm_steps.append(ledger['steps'])
            case_id = panel['scalar_cases'][i]['id'] if i < 16 else panel['buffer_cases'][i - 16]['id']
            vm_rows.append({'case': case_id, 'function': case['function'], 'steps': ledger['steps'],
                            'values_decimal': [str(v) for v in observation['values']], 'resources': resources})
        native_rows, total_native_ns, total_wall_ns, captures = [], 0, 0, 0
        results = [reference]
        for i, (case, expected_case) in enumerate(zip(panel['buffer_cases'], borrowed)):
            result = document(closed, f'NATIVE_RESULT_{i:02d}.json')
            results.append(result)
            report = result['report']
            observation = report['observations'][0]
            check('native terminal and exact return ' + str(i), result['returncode'] == 0 and result['termination_confirmed']
                  and result['status'] == 'returned' and report['complete']
                  and report['completed_cases'] == report['planned_cases'] == report['measured_calls'] == 1
                  and observation['status'] == 'returned' and observation['mismatch'] is False
                  and observation['values'] == expected_case['expected']['values']
                  and observation['buffers'] == expected_case['expected']['buffers'])
            check('native post-exit snapshots ' + str(i), result['buffer_snapshots'] == [{'case': 0, 'buffers': expected_case['expected']['buffers']}]
                  and len(result['captured_buffers']) == len(case['expected_buffers']))
            for j, (actual, expected) in enumerate(zip(result['captured_buffers'], case['expected_buffers'])):
                raw = closed.read(actual['actual_bytes_file'])
                original = prepared.read('panel/' + case['arguments'][j]['file']['path'])
                expected_bytes = prepared.read('panel/' + expected['file']['path'])
                check('complete original native buffer ' + str(i) + '/' + str(j), raw == expected_bytes
                      and len(raw) == actual['byte_length'] == actual['actual_file']['bytes']
                      and sha(raw) == actual['sha256'] == actual['actual_file']['sha256']
                      and actual['argument'] == j and actual['kind'] == expected['kind'])
                if actual['kind'] == 'readbuf' or case['expected_return'] != 0:
                    check('read-only or rejected bytes unchanged ' + str(i) + '/' + str(j), raw == original)
                if actual['kind'] == 'mutbuf' and case['expected_return'] != 0:
                    check('prior marker1 preserved ' + str(i), int.from_bytes(original[120:128], 'little') == 1 and raw == original)
                captures += 1
            ns, wall = int(report['total_native_ns']), int(result['wall_ns'])
            check('native costs ' + str(i), ns == int(observation['elapsed_ns']) and 0 <= ns and 0 < wall <= 5000000000)
            total_native_ns += ns
            total_wall_ns += wall
            native_rows.append({'case': case['id'], 'return': case['expected_return'], 'captured_buffers': len(case['expected_buffers']),
                                'measured_native_ns': str(ns), 'whole_child_wall_ns': str(wall)})
        for i, result in enumerate(results):
            stdout, stderr = closed.read(f'processes/{i:02d}.stdout'), closed.read(f'processes/{i:02d}.stderr')
            request = document(closed, f'processes/{i:02d}.request.json')
            check('original process output ' + str(i), sha(stdout) == result['stdout_sha256'] and sha(stderr) == result['stderr_sha256']
                  and stderr == b'' and json.loads(stdout) == result['report'])
            check('original dispatch input ' + str(i), request['cases'] == (scalar + borrowed if i == 0 else [borrowed[i - 1]])
                  and request['artifact_sha256'] == (CORE if i == 0 else ELF) and request['warmup'] == 0 and request['repetitions'] == 1)
        closure = document(closed, 'CLOSED.json')
        check('all original children closed', closure['all_21_original_children_reaped'] and closure['all_original_groups_absent']
              and closure['original_scratch_released'] and len(closure['cleanup']) == 21
              and all(row['returncode'] == 0 and row['group_absent'] for row in closure['cleanup']))
        events = document(closed, 'ORIGINAL_METHOD_EVENTS.json')
        check('44 original method events', len(events) == 44 and Counter((row['method'], row['event']) for row in events)
              == Counter({('run_reference_batch', 'call'): 1, ('run_reference_batch', 'return'): 1,
                          ('run_native_batch', 'call'): 21, ('run_native_batch', 'return'): 21}))
        guards = document(closed, 'SOURCE_GUARDS.json')
        check('source guards', guards['source_before'] == guards['source_after'] == {'files': 6343, 'bytes': 213870433}
              and guards['dependencies_before'] == guards['dependencies_after'] and guards['all_prepared_input_output_files_unchanged']
              and guards['original_compiled_bytes_unchanged'])
        check('native aggregate count and budget', captures == 75 and total_native_ns <= 5000000000 and total_wall_ns <= 100000000000)
        return {'schema': 'hepta.gaussian-pairwise.original-numeric.saved-readback.r0', 'status': 'passed',
                'checks': len(checks), 'check_names': checks, 'VM_cases': 36, 'native_calls': 20, 'native_full_buffers': captures,
                'VM_rows': vm_rows, 'native_rows': native_rows, 'max_VM_steps': max(vm_steps), 'sum_VM_steps': sum(vm_steps),
                'native_measured_call_ns': str(total_native_ns), 'native_child_wall_ns': str(total_wall_ns),
                'prepared_archive_sha256': PREPARED, 'closed_archive_sha256': CLOSED,
                'new_oracle_candidate_VM_native_calls': 0, 'operational_owner_authority': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--prepared', required=True, type=Path)
    parser.add_argument('--closed', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    value = inspect(args.prepared, args.closed)
    data = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with args.out.open('xb') as output:
        output.write(data)
    print(json.dumps({key: value[key] for key in ('status', 'checks', 'VM_cases', 'native_calls', 'native_full_buffers', 'max_VM_steps', 'sum_VM_steps', 'new_oracle_candidate_VM_native_calls')}))
