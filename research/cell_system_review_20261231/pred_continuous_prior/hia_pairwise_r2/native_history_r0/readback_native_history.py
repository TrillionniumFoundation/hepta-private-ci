"""Read original saved custody only; imports no candidate, VM or native runner."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile

CORE = 'd71b8c398542838e644249282be1e51c214ea1b2d39def5912d8b59351458e44'
ELF = 'ae8bb3b9e9fb3597aeb64a5063799e50e4d8ca1f030a19a0b942422d9d81d7c1'
PREPARED = 'f9fa1753c780d00ef255e568fafbfb18ed624640afeb0121d9638b2c7ac80c89'
CLOSED = 'fe0cbc4740b070664d25ca3900e476ea9a2fc8185b2447329cc8474489c6aa0c'
INPUTS = '500b987b688efd8a3fbbd2e35d74b82a193176a308574ca96de89138645d0294'
MANIFEST = 'f1f4433407b9e4d46a890bc2c558067ed334b0ed59cd84e0344d1b3322542b9e'
checks = []


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    checks.append(name)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def doc(archive, name):
    return json.loads(archive.read(name))


def word(data, offset):
    return int.from_bytes(data[offset:offset + 8], 'little')


def inspect(prepared_path, closed_path, result_path, outer_path, outer_read_path, closed_marker_path, failure_absence_path):
    check('original preparation complete bytes', sha(prepared_path.read_bytes()) == PREPARED)
    check('original history complete bytes', sha(closed_path.read_bytes()) == CLOSED
          and closed_path.stat().st_size == 5135474)
    result = json.loads(result_path.read_bytes())
    outer = json.loads(outer_path.read_bytes())
    outer_read = json.loads(outer_read_path.read_bytes())
    absence = json.loads(failure_absence_path.read_bytes())
    absence_text = '\n'.join(row.get('text', '') for row in absence['content'])
    check('explicit original failure-file absence', absence['isError'] is True
          and 'FileNotFoundError' in absence_text and "'FAILURE.json'" in absence_text)
    check('authoritative outer terminal', outer['state'] == 'succeeded' and outer['exit_code'] == 0
          and outer['output_complete'] and outer['output_durable'] and outer['terminal_publication_confirmed']
          and outer['timed_out'] is False and outer['automatic_retry'] is False
          and outer['log_bytes']['stdout']['stored'] == 374 and outer['log_bytes']['stderr']['stored'] == 0)
    outer_stdout = bytes.fromhex(outer_read['stdout']['bytes_hex'])
    outer_stderr = bytes.fromhex(outer_read['stderr']['bytes_hex'])
    outer_summary = json.loads(outer_stdout)
    check('complete authoritative outer streams', len(outer_stdout) == 374 and outer_stderr == b''
          and outer_read['stdout']['eof'] and outer_read['stderr']['eof']
          and outer_summary['status'] == 'passed' and outer_summary['native_calls'] == 66
          and outer_summary['archive'] == result['archive'])
    check('original result identity and counts', result['status'] == 'passed'
          and result['manifest_sha256'] == MANIFEST and result['canonical_core_sha256'] == CORE
          and result['compiled_elf_sha256'] == ELF and result['history_inputs_sha256'] == INPUTS
          and result['native_calls'] == 66 and result['native_seed_calls'] == 1
          and result['native_successful_steps'] == 64 and result['actual_successful_native_frames'] == 65
          and result['native_full_captured_buffers'] == 263 and result['post_T64_return'] == 10
          and result['post_T64_native_rejections'] == 1 and result['state_oracle_injection'] is False)
    check('execution scope remains separated', all(result[k] == 0 for k in
          ('new_oracle_generation', 'new_verify_program_calls', 'Core_VM', 'new_compiler_emissions', 'service_instances', 'adopt'))
          and result['post_T64_next_forecast_qualified'] is False
          and result['business_owner_or_observation_authority'] is False
          and result['arbitrary_history_or_model_qualified'] is False)
    with zipfile.ZipFile(prepared_path) as prepared, zipfile.ZipFile(closed_path) as closed:
        check('both original archives CRC', prepared.testzip() is None and closed.testzip() is None)
        rows = doc(closed, 'CLOSED_MEMBER_INDEX.json')['files']
        names = closed.namelist()
        check('complete original archive namespace', len(rows) == 737 and len(names) == 738
              and len(names) == len(set(names)) and set(names) == {r['path'] for r in rows} | {'CLOSED_MEMBER_INDEX.json'}
              and sum(r['bytes'] for r in rows) == 9620603)
        for row in rows:
            data = closed.read(row['path'])
            check('original payload ' + row['path'], len(data) == row['bytes'] and sha(data) == row['sha256'])
        check('original unmodified Core and image', sha(closed.read('FROZEN_CORE.json')) == CORE
              and sha(closed.read('FROZEN_ELF.so')) == ELF)
        frozen_inputs = closed.read('FROZEN_HISTORY_INPUTS.json')
        check('frozen history input identity', sha(frozen_inputs) == INPUTS)
        spec = json.loads(frozen_inputs)
        check('one original fixed trajectory', spec['trajectory']['observations'] == [0] * 64
              and spec['trajectory']['prior'] == 'uniform' and spec['trajectory']['synthetic_generation'] == 7
              and spec['trajectory']['new_random_samples'] == 0 and spec['trajectory']['business_observation_authority'] is False)

        def original(row):
            data = prepared.read('panel/' + row['path'])
            check('old prepared input ' + row['path'], len(data) == row['bytes'] and sha(data) == row['sha256'])
            return data

        model, initial_output = original(spec['model']), original(spec['initial_output'])
        seed_control, last_control = original(spec['seed_control']), original(spec['post_limit_control'])
        expected = [original(row) for row in spec['expected_frames']]
        controls = [bytes.fromhex(row['bytes_hex']) for row in spec['step_controls']]
        check('complete existing independent prefixes', len(expected) == 65 and len(controls) == 64
              and len(model) == 1712 and len(initial_output) == 17584 and word(initial_output, 120) == 1)
        for i, frame in enumerate(expected):
            check('old oracle copy ' + str(i), closed.read(f'expected_prefix/frame_{i:02d}.bin') == frame)
        for i, (ctl, row) in enumerate(zip(controls, spec['step_controls'])):
            check('original frozen control ' + str(i), len(ctl) == 128 and sha(ctl) == row['sha256']
                  and ctl[:8] == b'GPOBSR00'
                  and [word(ctl, j) for j in (8, 16, 24, 32, 40)] == [1, i, 0, 7, i]
                  and ctl[48:80] == model[32:64] and ctl[80:112] == expected[i + 1][88:120]
                  and ctl[112:] == bytes(16))
        history = doc(closed, 'ACTUAL_NATIVE_HISTORY.private.json')
        check('full actual history index', len(history['edges']) == 66 and len(history['frames']) == 65
              and history['successful_steps'] == 64 and history['seed_calls'] == 1
              and history['observations'] == [0] * 64 and history['state_input_oracle_injection'] is False)
        previous_output = None
        previous_capture = None
        previous_edge_sha = None
        previous_persisted = None
        audit_chain = bytes(32)
        captures = capture_bytes = total_native = total_wall = 0
        actual_frames, native_rows = [], []
        for i in range(66):
            function, code = ('gp_seed', 0) if i == 0 else ('gp_step', 10 if i == 65 else 0)
            ctl = seed_control if i == 0 else (last_control if i == 65 else controls[i - 1])
            expected_output = initial_output if i == 65 else expected[i]
            # Read the original previous capture, never an oracle prefix, into the next expected request.
            args = [model, ctl, initial_output] if i == 0 else [model, previous_output, ctl, initial_output]
            kinds = ['readbuf'] * (len(args) - 1) + ['mutbuf']
            wanted_buffers = [{'argument': j, 'kind': kind, 'byte_length': len(raw), 'sha256': sha(raw)}
                              for j, (kind, raw) in enumerate(zip(kinds, args[:-1] + [expected_output]))]
            request_raw = closed.read(f'processes/{i:02d}.request.json')
            request = json.loads(request_raw)
            check('single original request ' + str(i), request['artifact_sha256'] == ELF
                  and request['warmup'] == 0 and request['repetitions'] == 1 and len(request['cases']) == 1)
            case = request['cases'][0]
            check('actual causal input request ' + str(i), case == {
                'function': function, 'arguments': [{'bytes_hex': data.hex()} for data in args],
                'expected': {'status': 'returned', 'values': [code], 'buffers': wanted_buffers}})
            native = doc(closed, f'NATIVE_RESULT_{i:02d}.json')
            report = native['report']
            observed = report['observations'][0]
            check('native terminal and exact code ' + str(i), native['status'] == 'returned'
                  and native['returncode'] == 0 and native['termination_confirmed']
                  and report['complete'] and report['artifact_sha256'] == ELF
                  and report['completed_cases'] == report['planned_cases'] == report['measured_calls'] == 1
                  and len(report['observations']) == 1 and observed['status'] == 'returned'
                  and observed['mismatch'] is False and observed['values'] == [code]
                  and observed['buffers'] == wanted_buffers)
            check('original post-exit capture index ' + str(i),
                  native['buffer_snapshots'] == [{'case': 0, 'buffers': wanted_buffers}]
                  and len(native['captured_buffers']) == len(args))
            captured = []
            for j, (row, wanted, kind) in enumerate(zip(native['captured_buffers'], args[:-1] + [expected_output], kinds)):
                data = closed.read(row['actual_bytes_file'])
                check('actual whole buffer ' + str(i) + '/' + str(j), data == wanted
                      and len(data) == row['byte_length'] == row['actual_file']['bytes']
                      and sha(data) == row['sha256'] == row['actual_file']['sha256']
                      and row['argument'] == j and row['kind'] == kind)
                captured.append(data)
                captures += 1
                capture_bytes += len(data)
            if i > 0:
                check('next wire state equals prior original capture ' + str(i), captured[1] == previous_output
                      and bytes.fromhex(case['arguments'][1]['bytes_hex']) == closed.read(previous_capture))
            actual_output = captured[-1]
            if code == 0:
                check('actual frame header ' + str(i), actual_output[:8] == b'GPSTATR0'
                      and [word(actual_output, j) for j in (8, 16, 24, 64, 72, 80, 120, 152)]
                          == [1, i, 64, 0, 7, i, 1, 0]
                      and actual_output[32:64] == model[32:64] and actual_output[88:120] == ctl[80:112])
            else:
                check('T64 refuses and keeps all previous bytes', actual_output == initial_output
                      and word(actual_output, 120) == 1 and captured[1] == previous_output == expected[64])
            stdout = closed.read(f'processes/{i:02d}.stdout')
            stderr = closed.read(f'processes/{i:02d}.stderr')
            check('complete original child streams ' + str(i), sha(stdout) == native['stdout_sha256']
                  and sha(stderr) == native['stderr_sha256'] and stderr == b'' and json.loads(stdout) == report)
            edge_index = history['edges'][i]
            edge_raw = closed.read(edge_index['edge_file'])
            edge = json.loads(edge_raw)
            check('fsynced original edge identity ' + str(i), edge_index['index'] == edge['index'] == i
                  and len(edge_raw) == edge_index['bytes'] and sha(edge_raw) == edge_index['sha256']
                  and edge['previous_edge_sha256'] == previous_edge_sha
                  and edge['previous_capture_file'] == previous_capture
                  and edge['state_input_sha256'] == (None if previous_output is None else sha(previous_output))
                  and edge['original_request_sha256'] == sha(request_raw)
                  and edge['original_request_file'] == f'processes/{i:02d}.request.json'
                  and edge['original_process_index'] == i)
            check('edge binds full result and original identity ' + str(i), edge['return'] == code
                  and edge['function'] == function and edge['control_sha256'] == sha(ctl)
                  and edge['model_sha256'] == sha(model) and edge['model_id_hex'] == model[32:64].hex()
                  and edge['synthetic_generation'] == 7
                  and edge['all_captured_buffers'] == native['captured_buffers']
                  and edge['actual_captured_output'] == native['captured_buffers'][-1]
                  and edge['independent_expected_output_sha256'] == sha(expected_output)
                  and edge['business_observation_authority'] is False
                  and edge['audit_hash_IS_signature_or_permission'] is False)
            times = edge['monotonic_ns']
            ordered = [int(times[k]) for k in ('intent_persisted', 'helper_enter', 'request_observed',
                       'request_persisted', 'helper_returned', 'capture_files_persisted', 'accepted')]
            persisted = int(edge_index['edge_persisted_monotonic_ns'])
            check('original measured causal time order ' + str(i), ordered == sorted(ordered)
                  and ordered[-1] <= persisted
                  and (times['previous_edge_persisted'] is None if i == 0 else
                       int(times['previous_edge_persisted']) == previous_persisted <= ordered[0]))
            audit_chain = hashlib.sha256(b'hepta.gaussian.native-history.audit.v1\0'
                                          + audit_chain + bytes.fromhex(sha(edge_raw))).digest()
            check('audit chain recurrence ' + str(i), audit_chain.hex() == edge_index['audit_chain_sha256'])
            ns, wall = int(report['total_native_ns']), int(native['wall_ns'])
            check('original child cost ' + str(i), ns == int(observed['elapsed_ns']) == int(edge['measured_native_ns'])
                  and 0 <= ns and 0 < wall == int(edge['original_child_wall_ns']) <= 5000000000)
            total_native += ns
            total_wall += wall
            previous_edge_sha, previous_persisted = sha(edge_raw), persisted
            if code == 0:
                previous_output = actual_output
                previous_capture = native['captured_buffers'][-1]['actual_bytes_file']
                frame = history['frames'][i]
                check('native accepted-frame index ' + str(i), frame['cursor'] == frame['sequence'] == i
                      and frame['captured_output_file'] == previous_capture and frame['sha256'] == sha(previous_output)
                      and frame['original_process_index'] == i and frame['edge_sha256'] == previous_edge_sha)
                actual_frames.append({'cursor': i, 'sha256': sha(previous_output)})
            check('post-call accepted state not replaced by reject ' + str(i), edge['post_call_current_frame_sha256'] == sha(previous_output))
            native_rows.append({'call_index': i, 'function': function, 'return': code,
                                'measured_native_ns': str(ns), 'whole_child_wall_ns': str(wall)})
        check('complete actual causal chain and aggregate', captures == 263 and capture_bytes == 2424944
              and len(actual_frames) == 65 and total_native <= 5000000000 and total_wall <= 330000000000
              and history['final_actual_capture_file'] == previous_capture
              and history['final_actual_frame_sha256'] == sha(previous_output) == result['final_actual_frame_sha256']
              and history['audit_chain_sha256'] == audit_chain.hex() == result['audit_chain_sha256']
              and int(result['measured_native_call_ns']) == total_native
              and int(result['original_native_child_wall_ns']) == total_wall)
        closure = doc(closed, 'CLOSED.json')
        check('external original closure exact bytes', closed_marker_path.read_bytes() == closed.read('CLOSED.json'))
        check('all original children closed', closure['all_66_original_children_reaped']
              and closure['all_original_groups_absent'] and closure['original_scratch_released']
              and len(closure['cleanup']) == 66
              and all(row['returncode'] == 0 and row['group_absent'] for row in closure['cleanup']))
        events = doc(closed, 'ORIGINAL_METHOD_EVENTS.json')
        check('132 original call events', len(events) == 132
              and Counter((row['method'], row['event']) for row in events)
                  == Counter({('run_native_batch', 'call'): 66, ('run_native_batch', 'return'): 66}))
        guards = doc(closed, 'SOURCE_GUARDS.json')
        check('unchanged original source and input identities',
              guards['source_before'] == guards['source_after'] == {'files': 6343, 'bytes': 213870433}
              and guards['dependencies_before'] == guards['dependencies_after']
              and guards['all_prepared_inputs_unchanged'] and guards['all_history_inputs_unchanged']
              and guards['original_numeric_prerequisite_unchanged'] and guards['original_compiled_bytes_unchanged'])
        return {'schema': 'hepta.gaussian-pairwise.native-history.saved-readback.r0', 'status': 'passed',
                'checks': len(checks), 'check_names': checks, 'native_calls': 66, 'actual_native_steps': 64,
                'actual_frames': actual_frames, 'full_captured_buffers': captures, 'full_capture_bytes': capture_bytes,
                'native_rows': native_rows, 'native_measured_call_ns': str(total_native),
                'native_child_wall_ns': str(total_wall), 'final_actual_frame_sha256': sha(previous_output),
                'final_audit_chain_sha256': audit_chain.hex(), 'prepared_archive_sha256': PREPARED,
                'closed_archive_sha256': CLOSED, 'state_oracle_injection': False,
                'post_T64_return': 10, 'post_T64_forecast_supported': False,
                'new_candidate_oracle_VM_native_execution_by_this_checker': 0,
                'business_owner_or_observation_authority': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('prepared', 'closed', 'result', 'outer', 'outer-read', 'closed-marker', 'failure-absence', 'out'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    value = inspect(args.prepared, args.closed, args.result, args.outer, args.outer_read,
                    args.closed_marker, args.failure_absence)
    raw = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with args.out.open('xb') as f:
        f.write(raw)
    print(json.dumps({key: value[key] for key in ('status', 'checks', 'native_calls', 'actual_native_steps',
                     'full_captured_buffers', 'full_capture_bytes', 'post_T64_return',
                     'new_candidate_oracle_VM_native_execution_by_this_checker')}))
