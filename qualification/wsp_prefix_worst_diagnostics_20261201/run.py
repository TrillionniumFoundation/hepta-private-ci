"""One post-outcome saved-word attribution on two fixed original cases."""
import time
START_CPU, START_WALL = time.process_time(), time.monotonic()
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import struct
import sys
import traceback
import zipfile
from fractions import Fraction as F


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def read(path, expected, cap=4 << 20):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as f:
        before = os.fstat(f.fileno())
        if before.st_size > cap:
            raise ValueError('bounded complete input')
        raw = f.read(cap + 1)
        after = os.fstat(f.fileno())
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if key(before) != key(after) or len(raw) != before.st_size or pin(raw) != expected:
        raise ValueError('whole immutable input identity')
    return raw


def encode(value):
    if type(value) is F:
        return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}
    if type(value) is dict:
        return {k: encode(v) for k, v in value.items()}
    if type(value) in (tuple, list):
        return [encode(v) for v in value]
    return value


def main():
    protocol_path, protocol_sha, input_path, output_path = sys.argv[1:]
    output = Path(output_path)
    output.mkdir(mode=0o700, exist_ok=False)
    work = {'whole_input_files': 0, 'new_recursive_policy_or_occupancy_DPs': 0,
            'new_full_head_forwards': 0, 'new_hidden_forwards': 0,
            'new_model_forwards': 0, 'new_graphs': 0,
            'new_candidates': 0, 'new_gradients_or_solvers': 0,
            'parameter_applications': 0, 'new_significance_tests': 0}
    result = {'schema': 'hepta-two-worst-saved-word-localization-v1',
              'status': 'FAILED', 'stage': 'AUTHENTICATION', 'error': None,
              'post_outcome_diagnostic': True, 'quality_claim': False}
    completed = {}
    active_case = None

    def budget():
        if time.process_time() - START_CPU > 15 or time.monotonic() - START_WALL > 20:
            raise TimeoutError('fixed attribution body budget')

    def put(name, raw):
        if len(raw) > 8 << 20:
            raise ValueError('bounded output member')
        with (output / name).open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        return pin(raw)

    def record(name, value):
        return put(name, canonical(encode(value)) + b'\n')

    try:
        raw_protocol = Path(protocol_path).read_bytes()
        if hashlib.sha256(raw_protocol).hexdigest() != protocol_sha:
            raise ValueError('frozen protocol')
        protocol = json.loads(raw_protocol)
        if protocol['status'] != 'FROZEN_FOR_ONE_LOCAL_STUDY':
            raise ValueError('unfrozen attribution')
        if not sys.dont_write_bytecode or tuple(sys.version_info[:3]) != (3, 12, 14):
            raise ValueError('fixed stdlib interpreter')
        if set(os.sched_getaffinity(0)) != {3}:
            raise ValueError('fixed one-core attribution')
        resource.setrlimit(resource.RLIMIT_CPU, (18, 20))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        source = Path(protocol_path).parent
        for name, expected in protocol['source_files'].items():
            if Path(name).name != name:
                raise ValueError('flat source closure')
            read(source / name, expected)
        input_raw = read(input_path, protocol['input_manifest'])
        config = json.loads(input_raw)
        if set(config) != set(protocol['input_files']):
            raise ValueError('complete input catalog')
        put('INPUTS.original.json', input_raw)
        blobs = {}
        for key, expected in protocol['input_files'].items():
            blobs[key] = read(config[key], expected)
            put('INPUT_' + key + '.original', blobs[key])
            work['whole_input_files'] += 1
            budget()
        selection = json.loads(blobs['selection'])
        if (selection['status'] != 'COMPLETE' or not selection['post_outcome_diagnostic']
                or selection['new_inference_or_quality_gate']
                or selection['observations_inspected'] != 6592):
            raise ValueError('fixed outcome-dependent case selection')
        for domain, binding in protocol['cases'].items():
            case = selection['cases'][domain]
            for field in ('batch', 'within_batch_index', 'global_original_index'):
                if case[field] != binding[field]:
                    raise ValueError('same two cases')
        # Original cohort membership is checked before consuming any head word.
        heads_raw = {}
        with zipfile.ZipFile(io.BytesIO(blobs['cohort_archive'])) as z:
            names = z.namelist()
            manifest = json.loads(z.read('COMPLETE_MEMBERS.json'))
            if (len(names) != len(set(names)) or set(names) != set(manifest) | {'COMPLETE_MEMBERS.json'}
                    or len(names) > 64 or sum(x.file_size for x in z.infolist()) > 16 << 20):
                raise ValueError('complete bounded cohort archive')
            for name, expected in manifest.items():
                raw = z.read(name)
                if pin(raw) != expected:
                    raise ValueError('original cohort member CRC/SHA')
                if name.endswith('.HEAD.f64'):
                    heads_raw[Path(name).name[:-9]] = raw
        if set(heads_raw) != set(selection['heads']):
            raise ValueError('all four original heads')
        for arm, expected_sha in selection['heads'].items():
            if len(heads_raw[arm]) != 4 * 49 * 8 or pin(heads_raw[arm])['sha256'] != expected_sha:
                raise ValueError('complete original head words')
            if heads_raw[arm][3 * 49 * 8:] != heads_raw['KEEP'][3 * 49 * 8:]:
                raise ValueError('protected B49 bytes')

        import numpy as np
        import frame_groups as G
        import world_journal as J
        from saved_attribution import decompose, margin_contributions, ACTION_NAMES
        if np.__version__ != '2.3.5':
            raise ValueError('original byte-decoder array version')
        heads = {a: np.frombuffer(b, dtype='<f8').reshape(4, 49).tolist() for a, b in heads_raw.items()}
        record('INPUT_AUTHENTICATION.json', {'complete': True,
            'head_sha256': selection['heads'], 'protected_B49_bytes': True,
            'case_selection_sha256': pin(blobs['selection'])['sha256'],
            'original_full_archive_readbacks_inherited': True,
            'new_decode_and_saved_word_hash_checks': True})
        for domain in ('IID', 'OOD'):
            result['stage'] = 'CASE_' + domain
            active_case = {'domain': domain, 'stage': 'CASE_AUTHENTICATION',
                           'accounting_progress': {}, 'completed_flips': []}
            case = selection['cases'][domain]
            expected = protocol['cases'][domain]
            auth = json.loads(blobs['auth_' + domain])
            frame = blobs['frame_' + domain]
            if (auth['batch'] != case['batch'] or auth['within_batch_index'] != case['within_batch_index']
                    or auth['outer'] != case['original_archive']
                    or pin(frame) != auth['selected_compressed_frame']):
                raise ValueError('original full-container admission and selected frame')
            index, raw_world = G.decode(frame, work, budget)
            if (index != case['within_batch_index'] or len(raw_world) != auth['selected_frame']['bytes']
                    or hashlib.sha256(raw_world).hexdigest() != auth['selected_frame']['sha256']):
                raise ValueError('complete original raw world frame')
            decoded = J.recover(raw_world, work, budget)
            cp = decoded['checkpoint']
            if (decoded['tail'] != 'COMPLETE' or decoded['verified_bytes'] != len(raw_world)
                    or cp['stage'] != 'WORLD_COMPLETED' or cp['index'] != index):
                raise ValueError('complete original world checkpoint')
            prefix = cp['prefix']; graph = prefix['graph']; hidden = prefix['hidden']
            original = prefix['result']; observation = case['observation']
            if (len(graph['states']) != expected['states'] or hidden.shape != (expected['states'], 49)
                    or hidden.dtype != np.dtype('<f8') or prefix['head_sha256'] != selection['heads']
                    or original['head_sha256'] != selection['heads']
                    or hashlib.sha256(canonical(graph)).hexdigest() != observation['graph_sha256']
                    or hashlib.sha256(hidden.tobytes()).hexdigest() != observation['hidden_sha256']
                    or hashlib.sha256(canonical(original['exact_certificates'])).hexdigest() != observation['exact_certificates_sha256']):
                raise ValueError('same original graph/hidden/head/exact-certificate identity')
            arrays = prefix['raw']
            for arm, raw_arrays in arrays.items():
                for key, arr in raw_arrays.items():
                    if hashlib.sha256(arr.tobytes()).hexdigest() != original['raw_array_pins'][arm][key]:
                        raise ValueError('complete original raw array words')
                if struct.pack('<d', float(raw_arrays['values'][graph['initial']])).hex() != observation['utility_f64_le_hex'][arm]:
                    raise ValueError('same original utility word')
            for arm in ('EDIT', 'GD128_EIGHTH', 'GD128_FULL'):
                if arrays[arm]['scores'][:, [0, 4, 5]].tobytes() != arrays['KEEP']['scores'][:, [0, 4, 5]].tobytes():
                    raise ValueError('all original terminal score words protected')
            word = observation['differences_f64_le_hex']['EDIT']
            if original['differences']['EDIT']['f64_le_hex'] != word:
                raise ValueError('same retained paired observation, no subtraction rerun')
            observed = struct.unpack('<d', bytes.fromhex(word))[0]
            old, new = arrays['KEEP'], arrays['EDIT']
            active_case['stage'] = 'SAVED_VALUE_ACCOUNTING'
            accounting = decompose(graph, old['actions'].tolist(), new['actions'].tolist(),
                old['values'].tolist(), new['values'].tolist(), new['occupancy'].tolist(), observed, work, budget,
                progress=active_case['accounting_progress'])
            active_case['accounting_returned'] = accounting
            active_case['accounting_file'] = record('ACCOUNTING_' + domain + '.private.json', accounting)
            active_case['stage'] = 'REACHED_FLIP_MARGIN_CONTRIBUTIONS'
            flips = active_case['completed_flips']
            for row in accounting['rows']:
                if row['old_action'] == row['new_action'] or row['occupancy'] <= 0:
                    continue
                i = row['node']
                attribution = margin_contributions(heads['KEEP'], heads['EDIT'], hidden[i].tolist(),
                    old['scores'][i].tolist(), new['scores'][i].tolist(), row['old_action'], row['new_action'], work)
                flips.append({'node': i, 'tick': graph['states'][i]['tick'],
                    'old_action': ACTION_NAMES[row['old_action']], 'new_action': ACTION_NAMES[row['new_action']],
                    'occupancy': row['occupancy'], 'action_contribution': row['action_contribution'],
                    'margin': attribution})
                budget()
            certificate = original['exact_certificates']['EDIT']
            active_case['stage'] = 'OLD_CERTIFICATE_BRIDGE'
            old_exact_delta = F(int(certificate['initial_delta']['numerator']), int(certificate['initial_delta']['denominator']))
            old_rounding = original['differences']['EDIT']['f64_minus_exact_delta']
            if F(observed) - old_exact_delta != F(int(old_rounding['numerator']), int(old_rounding['denominator'])):
                raise ValueError('inherited exact policy certificate observation bridge')
            safe = {'domain': domain, 'batch': case['batch'], 'within_batch_index': index,
                'global_original_index': case['global_original_index'], 'states': expected['states'],
                'selection': 'already revealed per-domain worst EDIT-KEEP',
                'observed_difference': F(observed), 'observed_difference_display': observed,
                'action_sum': accounting['action_sum'], 'negative_action_sum': accounting['negative_action_sum'],
                'positive_action_sum': accounting['positive_action_sum'],
                'bellman_correction': accounting['bellman_correction'], 'flow_correction': accounting['flow_correction'],
                'subtraction_correction': accounting['subtraction_correction'],
                'exact_identity_residual': accounting['exact_identity_residual'],
                'reached_flips': len(flips),
                'harmful_reached_flips': sum(row['action_contribution'] < 0 for row in flips),
                'beneficial_reached_flips': sum(row['action_contribution'] > 0 for row in flips),
                'unchanged_at_reached_nodes': sum(row['occupancy'] > 0 and row['old_action'] == row['new_action'] for row in accounting['rows']),
                'old_exact_initial_delta_inherited': old_exact_delta,
                'old_exact_reached_negative_nodes_inherited': certificate['reached_negative_advantage_nodes'],
                'old_exact_reached_positive_nodes_inherited': certificate['positive_advantage_reached_nodes'],
                'new_recursive_policy_or_occupancy_passes': 0}
            detailed = {'summary': safe, 'all_node_accounting': accounting,
                'all_reached_flip_margin_contributions': flips,
                'original_exact_certificate_inherited_not_recomputed': certificate,
                'original_reports': original['reports'],
                'input_word_hashes': original['raw_array_pins'], 'work_prefix': dict(work)}
            detailed_pin = record('CASE_' + domain + '.private.json', detailed)
            active_case['detailed_file'] = detailed_pin
            completed[domain] = dict(safe, detail=detailed_pin)
            record('PROGRESS_' + domain + '.json', {'completed_domains': list(completed), 'work': dict(work)})
        budget()
        result.update(status='COMPLETE', stage='COMPLETE', cases=completed,
            new_candidate_or_parameter_adoption=False,
            full_head_forward_definition='Original strict_scores not called; new exact 49-coordinate delta-margin products are separately counted.')
    except BaseException:
        result.update(status='FAILED', error=traceback.format_exc(), cases=completed)
        if active_case is not None:
            active_case['work_prefix'] = dict(work)
            try:
                result['current_case_prefix'] = record('FAILED_CASE_PREFIX.private.json', active_case)
            except BaseException:
                result['current_case_prefix'] = {'status': 'UNAVAILABLE', 'error': traceback.format_exc(),
                    'original_failure_preserved': True, 'in_memory_prefix_is_not_durable_evidence': True}
    result['work'] = work
    result['cost_before_final_write'] = {'self_cpu_seconds': time.process_time() - START_CPU,
        'wall_seconds': time.monotonic() - START_WALL, 'external_full_wait_required': True}
    record('RESULT.json', result)
    print(json.dumps({'status': result['status'], 'stage': result['stage'], 'completed_cases': list(completed)}, sort_keys=True))
    return 0 if result['status'] == 'COMPLETE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
