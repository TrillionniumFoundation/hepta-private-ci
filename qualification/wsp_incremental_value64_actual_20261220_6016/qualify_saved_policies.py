"""One bounded incremental-value qualification using original saved policies."""
import ast
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile
from fractions import Fraction as F

sys.dont_write_bytecode = True
KEY = 'wsp601614-incremental-fixed-value-64-20261220-v1'
ROOT = Path(__file__).resolve().parent
CPU0, WALL0 = time.process_time(), time.monotonic()
COUNTS = {'candidate_policy_edges_scanned': 0, 'reverse_indices_built': 0,
          'incremental_passes': 0, 'incremental_rows': 0,
          'full_candidate_value_comparisons': 0, 'saved_action_vectors_read': 0,
          'new_model_Actor_argmax_RNG_law_training_fullDP_calls': 0}
OUTPUT_BYTES = 0


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def write_new(path, raw):
    global OUTPUT_BYTES
    terminal = path.name in ('RESULT.json', 'TERMINAL_RESULT.json')
    maximum = 8 * 1024**2 if terminal else 8 * 1024**2 - 262144
    per_file = 131072 if terminal else 4 * 1024**2
    need(len(raw) <= per_file and OUTPUT_BYTES + len(raw) <= maximum,
         'fixed output budget with two terminal receipts reserved')
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    OUTPUT_BYTES += len(raw)
    return {'path': path.name, 'bytes': len(raw), 'sha256': sha(raw)}


def packed(values):
    return [[hex(v.numerator), hex(v.denominator)] for v in values]


def original_values(values, n):
    need(type(values) is list and len(values) == n, 'complete original exact vector')
    result = []
    for pair in values:
        need(type(pair) is list and len(pair) == 2 and all(type(x) is str and len(x) <= 8192 for x in pair),
             'bounded original rational encoding')
        a, b = (int(x, 16) for x in pair)
        need(b > 0, 'positive original denominator')
        value = F(a, b)
        need([hex(value.numerator), hex(value.denominator)] == pair, 'canonical original fraction')
        result.append(value)
    return result


def npy(raw, descriptor, shape):
    need(raw[:6] == b'\x93NUMPY' and raw[6:8] == b'\x01\x00', 'fixed original NPY v1')
    length = int.from_bytes(raw[8:10], 'little')
    need(0 < length <= 4096 and 10 + length <= len(raw), 'bounded NPY header')
    header = ast.literal_eval(raw[10:10 + length].decode('ascii'))
    need(header == {'descr': descriptor, 'fortran_order': False, 'shape': shape}, 'exact original NPY axes')
    body = raw[10 + length:]
    size = 1
    for v in shape:
        size *= v
    need(len(body) == size * (8 if descriptor == '<i8' else 1), 'complete original array bytes')
    return body


def saved_actions(raw, n, masks):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(len(z.namelist()) == len(set(z.namelist())) and 'actions.npy' in z.namelist()
             and 'legal_masks.npy' in z.namelist(), 'original saved arrays present')
        need(z.getinfo('actions.npy').file_size <= 8 * n + 4096
             and z.getinfo('legal_masks.npy').file_size <= 6 * n + 4096, 'bounded action/mask arrays')
        actions = list(struct.unpack('<' + 'q' * n, npy(z.read('actions.npy'), '<i8', (n,))))
        mask = npy(z.read('legal_masks.npy'), '|b1', (n, 6))
    need(mask == bytes(int(x) for row in masks for x in row), 'full original mask identity')
    need(all(0 <= a < 6 and masks[i][a] for i, a in enumerate(actions)), 'complete legal saved policy')
    COUNTS['saved_action_vectors_read'] += 1
    return actions


def main():
    need(len(sys.argv) == 3, 'protocol path and SHA')
    protocol_path = Path(sys.argv[1]).resolve()
    raw = protocol_path.read_bytes()
    need(len(raw) <= 65536 and sha(raw) == sys.argv[2], 'frozen protocol SHA')
    p = json.loads(raw)
    need(p['scientific_key'] == KEY and p['pairs'] == [['parent', 'f32_q147'], ['r3', 'f32_q147']],
         'fixed two comparisons')
    for pin in p['sources']:
        b = (ROOT / pin['name']).read_bytes()
        need(len(b) == pin['bytes'] and sha(b) == pin['sha256'], 'frozen source ' + pin['name'])
    need(Path(sys.executable).resolve().as_posix() == p['python']['path'], 'frozen interpreter path')
    py = Path(p['python']['path']).read_bytes()
    need(len(py) == p['python']['bytes'] and sha(py) == p['python']['sha256'], 'frozen interpreter bytes')
    archive_path = Path(p['archive']['path'])
    archive = archive_path.read_bytes()
    need(len(archive) == p['archive']['bytes'] <= 16 * 1024**2
         and sha(archive) == p['archive']['sha256'], 'complete original archive')
    out = Path(p['output_root'])
    claim = Path(p['durable_claim_path'])
    need(not claim.exists() and not out.exists(), 'unique execution already claimed')
    need(os.statvfs('/tmp').f_bavail * os.statvfs('/tmp').f_frsize >= 32 * 1024**2, 'output capacity')
    write_new(claim, canonical({'key': KEY, 'protocol_sha256': sha(raw), 'automatic_retry': False,
                               'output_root': str(out), 'maximum_incremental_passes': 64}))
    out.mkdir(mode=0o700)
    for kind, value in ((resource.RLIMIT_CPU, (20, 21)), (resource.RLIMIT_AS, (512 << 20, 512 << 20)),
                        (resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)), (resource.RLIMIT_CORE, (0, 0)),
                        (resource.RLIMIT_NOFILE, (64, 64))):
        resource.setrlimit(kind, value)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS, 0, 15)

    def expired(signum, frame):
        raise TimeoutError('fixed wall/CPU bound reached')

    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.alarm(30)
    records, output_pins, error = [], [], None
    rows_total = 0
    denied = []

    def guard(event, args):
        if event.startswith('socket.') or event in ('subprocess.Popen', 'os.system', 'os.exec', 'os.fork', 'os.posix_spawn'):
            denied.append(event)
            raise PermissionError('no additional process or network')
        if event == 'import' and args and str(args[0]).split('.')[0] in ('numpy', 'scipy', 'torch', 'jax', 'tensorflow'):
            denied.append('import:' + str(args[0]))
            raise PermissionError('no model or numerical framework')

    sys.addaudithook(guard)
    try:
        namespace = {'__name__': '_reviewed_incremental_value'}
        exec(compile((ROOT / 'incremental_value.py').read_bytes(), str(ROOT / 'incremental_value.py'), 'exec'), namespace)
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            def member(name):
                pin = p['members'][name]
                info = z.getinfo(name)
                need(info.file_size == pin['bytes'] <= 4 << 20, 'bounded original member')
                value = z.read(name)
                need(sha(value) == pin['sha256'], 'original member identity')
                return value

            core = {'__name__': '_original_fixed_value_core'}
            name = 'event/inputs/vendor/fixed_value_core.py'
            exec(compile(member(name), name, 'exec'), core)
            for wi in range(16):
                prefix = 'event/run/private/world_%02d/' % wi
                input_raw = gzip.decompress(member(prefix + 'INPUTS.json.gz'))
                value_raw = gzip.decompress(member(prefix + 'ALL_EXACT_VALUES.json.gz'))
                need(len(input_raw) <= 8 << 20 and len(value_raw) <= 8 << 20, 'bounded decoded originals')
                inputs, saved = json.loads(input_raw), json.loads(value_raw)
                complete = json.loads(member(prefix + 'WORLD_COMPLETE.json'))
                n = len(inputs['states'])
                need(0 < n <= 25000 and complete['global_index'] == wi and complete['states'] == n
                     and complete['root'] == inputs['root'], 'complete original world identity')
                need(saved['encoding'] == 'signed numerator hex, positive denominator hex'
                     and set(inputs['raw_laws']) == set(saved['values']) == {'learned', 'independent'}, 'fixed two laws')
                actions = {arm: saved_actions(member(prefix + arm + '_ORIGINAL_FORWARD.npz'), n, inputs['masks'])
                           for arm in ('parent', 'r3', 'f32_q147')}
                rows_total += n
                for law_name in ('learned', 'independent'):
                    law = core['prepare_law'](inputs['raw_laws'][law_name], inputs['states'], inputs['masks'], COUNTS)
                    need(COUNTS['law_graphs_validated'] <= 32 and COUNTS['all_action_edges_validated'] <= 699008,
                         'frozen all-law validation budget')
                    index = namespace['build_reverse_index'](law, actions['f32_q147'], COUNTS)
                    expected = original_values(saved['values'][law_name]['f32_q147'], n)
                    for before_arm, after_arm in p['pairs']:
                        before = original_values(saved['values'][law_name][before_arm], n)
                        cost_cpu, cost_wall = time.process_time(), time.monotonic()
                        actual, changed, updated, value_changed = namespace['incremental_with_index'](
                            law, actions[before_arm], actions[after_arm], before, core['_row'], index, COUNTS)
                        cost = {'CPU_seconds': time.process_time() - cost_cpu, 'wall_seconds': time.monotonic() - cost_wall}
                        mismatches = [i for i, (a, b) in enumerate(zip(actual, expected)) if a != b]
                        COUNTS['full_candidate_value_comparisons'] += n
                        need(COUNTS['full_candidate_value_comparisons'] <= 28560, 'full comparison budget')
                        changes = [a - b for a, b in zip(actual, before)]
                        roots = inputs['root']
                        output = {'world': wi, 'law': law_name, 'before_arm': before_arm, 'after_arm': after_arm,
                                  'action_change_positions': changed, 'recurrence_update_order': updated,
                                  'value_change_positions': value_changed,
                                  'updated_exact_values': [[i, *packed([actual[i]])[0]] for i in updated],
                                  'full_actual_exact_vector_sha256': sha(canonical(packed(actual))),
                                  'full_original_target_vector_sha256': sha(canonical(packed(expected))),
                                  'mismatch_positions': mismatches,
                                  'root_delta': packed([changes[roots]])[0],
                                  'positive_states': sum(x > 0 for x in changes),
                                  'negative_states': sum(x < 0 for x in changes),
                                  'equal_states': sum(x == 0 for x in changes), 'cost': cost}
                        filename = '%02d_%s_%s_to_%s.json.gz' % (wi, law_name, before_arm, after_arm)
                        pin = write_new(out / filename, gzip.compress(canonical(output), mtime=0))
                        output_pins.append(pin)
                        records.append({'world': wi, 'law': law_name, 'before_arm': before_arm, 'states': n,
                                        'changed_actions': len(changed), 'updated_rows': len(updated),
                                        'changed_values': len(value_changed), 'matched': not mismatches,
                                        'root_delta': output['root_delta'], 'positive_states': output['positive_states'],
                                        'negative_states': output['negative_states'], 'equal_states': output['equal_states'],
                                        'cost': cost, 'output': pin})
                        need(not mismatches, 'incremental value differs from original complete recurrence')
        need(rows_total == 7140 and COUNTS['law_graphs_validated'] == 32
             and COUNTS['reverse_indices_built'] == 32 and COUNTS['incremental_passes'] == 64
             and COUNTS['full_candidate_value_comparisons'] == 28560
             and COUNTS['saved_action_vectors_read'] == 48, 'all fixed cases completed')
        need(archive_path.read_bytes() == archive and protocol_path.read_bytes() == raw, 'original inputs unchanged')
        for pin in p['sources']:
            b = (ROOT / pin['name']).read_bytes()
            need(len(b) == pin['bytes'] and sha(b) == pin['sha256'], 'sources unchanged after terminal')
    except BaseException as ex:
        error = {'type': type(ex).__name__, 'message': str(ex), 'traceback': traceback.format_exc()}
    finally:
        signal.alarm(0)
    result = {'schema': 'hepta.incremental-fixed-value.saved-policy-result.v1', 'scientific_key': KEY,
              'passed': error is None, 'error': error, 'counts': COUNTS, 'world_states': rows_total,
              'cases': records, 'outputs': output_pins,
              'worker_CPU_seconds': time.process_time() - CPU0, 'worker_wall_seconds': time.monotonic() - WALL0,
              'maxrss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.getpriority(os.PRIO_PROCESS, 0),
              'denied_operations': denied, 'automatic_retry': False, 'new_quality_trial': False,
              'old_model_quality_rejections_preserved': True, 'production_admission': False,
              'claim_scope': 'fixed linear DAG functional equivalence to saved original complete values; cache provenance required'}
    encoded = canonical(result)
    need(len(encoded) <= 131072, 'bounded terminal receipt')
    write_new(out / 'RESULT.json', encoded)
    write_new(ROOT / 'TERMINAL_RESULT.json', encoded)
    print(json.dumps({'passed': result['passed'], 'counts': COUNTS, 'error': error,
                      'result_bytes': len(encoded), 'result_sha256': sha(encoded)}, sort_keys=True), flush=True)
    return 0 if error is None else 2


if __name__ == '__main__':
    raise SystemExit(main())
