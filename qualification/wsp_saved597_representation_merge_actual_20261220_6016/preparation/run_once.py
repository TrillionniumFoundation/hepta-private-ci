"""One bounded saved-state study with a frozen protocol and create-only output."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import zlib
from fractions import Fraction

KEY = 'wsp601614-saved597-representation-merge-geometry-20261220-v2'
COUNTERS = ('original_joint_public_calls', 'original_legacy_public_calls',
            'independent_public_calls', 'public_word_comparisons',
            'saved_mass_bank_finite_checks', 'alias_numeric_word_decodes',
            'hidden_dyadic_decodes', 'readout_dyadic_decodes',
            'exact_pair_differences', 'exact_maximum_comparisons',
            'outgoing_square_products', 'selected_merge_bound_products',
            'delta_sign_comparisons')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError('duplicate JSON key')
        out[key] = value
    return out


def reject_constant(value):
    raise ValueError('nonfinite JSON constant: ' + value)


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode()


def read_pin(pin):
    p = Path(pin['path'])
    if not p.is_absolute() or str(p.resolve(strict=True)) != str(p):
        raise ValueError('noncanonical input path')
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_size != pin['bytes'] or a.st_size > 32*1024*1024:
            raise ValueError('input file bounds')
        chunks, remaining = [], a.st_size
        while remaining:
            chunk = os.read(fd, min(1024*1024, remaining))
            if not chunk:
                raise ValueError('short input read')
            chunks.append(chunk)
            remaining -= len(chunk)
        if os.read(fd, 1):
            raise ValueError('input grew')
        b = os.fstat(fd)
        if (a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns, a.st_ctime_ns) != (
                b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns, b.st_ctime_ns):
            raise ValueError('input changed during read')
        raw = b''.join(chunks)
        if digest(raw) != pin['sha256']:
            raise ValueError('input SHA256 mismatch: ' + str(p))
        return raw
    finally:
        os.close(fd)


def gz_json(raw):
    dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
    out = dec.decompress(raw, 4*1024*1024+1)
    if len(out) > 4*1024*1024 or not dec.eof or dec.unconsumed_tail or dec.unused_data:
        raise ValueError('gzip bound, frame, or trailing data')
    return parse(out)


class Sink:
    def __init__(self, path):
        self.path, self.total, self.records = path, 0, []

    def write(self, name, raw):
        if '/' in name or name.startswith('.') or len(raw) > 2*1024*1024:
            raise ValueError('output name or per-file bound')
        if self.total + len(raw) > 6*1024*1024:
            raise ValueError('total output bound')
        p = self.path / name
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view)
                if n <= 0:
                    raise OSError('nonpositive output write')
                view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        if p.read_bytes() != raw:
            raise ValueError('saved output readback mismatch')
        rec = {'name': name, 'bytes': len(raw), 'sha256': digest(raw)}
        self.records.append(rec)
        self.total += len(raw)
        return rec

    def object(self, name, value):
        return self.write(name, json_bytes(value))


def main():
    if len(sys.argv) != 3:
        raise ValueError('protocol and digest required')
    protocol_path = Path(sys.argv[1])
    protocol_raw = protocol_path.read_bytes()
    if len(protocol_raw) > 256*1024 or digest(protocol_raw) != sys.argv[2]:
        raise ValueError('protocol identity')
    protocol = parse(protocol_raw)
    if protocol['key'] != KEY or protocol['schema'] != 'wsp-saved597-geometry-v2':
        raise ValueError('protocol key or schema')
    out = Path(protocol['execution_root'])
    if not out.is_absolute() or out.parent.resolve(strict=True) != out.parent:
        raise ValueError('output parent')
    out.mkdir(mode=0o700, exist_ok=False)
    sink = Sink(out)
    counts = dict.fromkeys(COUNTERS, 0)
    stage, success = 'claim', False
    wall0, cpu0 = time.monotonic_ns(), time.process_time_ns()
    sink.object('CLAIM.json', {'key': KEY, 'protocol_sha256': sys.argv[2],
                             'new_scientific_body_started': False,
                             'pid': os.getpid(), 'single_dispatch': True})

    def budget_signal(signum, frame):
        raise TimeoutError('normal resource deadline: ' + str(signum))

    def checkpoint():
        if time.monotonic_ns() - wall0 > 40_000_000_000:
            raise TimeoutError('cooperative wall budget')

    result = {}
    try:
        stage = 'resource_controls'
        resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
        resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024, 512*1024*1024))
        resource.setrlimit(resource.RLIMIT_FSIZE, (2*1024*1024, 2*1024*1024))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        signal.signal(signal.SIGALRM, budget_signal)
        signal.signal(signal.SIGXCPU, budget_signal)
        signal.alarm(45)
        if protocol['cpu'] not in os.sched_getaffinity(0):
            raise ValueError('frozen CPU unavailable')
        os.sched_setaffinity(0, {protocol['cpu']})
        os.nice(15)
        for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
                     'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
            os.environ[name] = '1'
        if sys.version != protocol['python_version']:
            raise ValueError('Python version changed')
        stage = 'input_pin_preflight'
        data = {}
        for name, pin in protocol['inputs'].items():
            raw = read_pin(pin)
            if pin['kind'] != 'runtime':
                data[name] = raw
        import numpy as np
        if np.__version__ != protocol['numpy_version'] or np.dtype('float64').str != '<f8':
            raise ValueError('NumPy profile changed')
        sink.object('PREFLIGHT.json', {'key': KEY, 'all_input_pins': protocol['inputs'],
                    'python_version': sys.version, 'numpy_version': np.__version__,
                    'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.getpriority(os.PRIO_PROCESS, 0),
                    'runtime_scope': 'selected file identities; not a complete OS/stdlib or floating-point environment proof',
                    'no_network_or_subprocess_calls_in_body': True})
        checkpoint()
        stage = 'bind_saved_states'
        geometry = {'__name__': 'saved_geometry', '__file__': protocol['inputs']['geometry']['path']}
        exec(compile(data['geometry'], geometry['__file__'], 'exec'), geometry)
        legacy = geometry['public_function'](data['legacy_source'].decode(), {'np': np}, 'frozen_legacy_task.py')
        joint = geometry['public_function'](data['joint_source'].decode(),
                    {'np': np, 'legacy_public_features': legacy}, 'frozen_joint_task.py')
        model = gz_json(data['checkpoint'])
        if (model['schema'] != 'joint-policy-v1' or model['public_dimensions'] != 43
                or model['head_dimensions'] != [85, 48, 4] or model['family'] != 'renewal'):
            raise ValueError('checkpoint architecture')
        all_rows, all_hidden, target, row_map, labels = [], [], set(), [], []
        for case in protocol['cases']:
            prefix = case['prefix']
            world = gz_json(data[prefix+'_world'])
            identity = parse(data[prefix+'_identity'])
            summary = parse(data[prefix+'_summary'])
            n, start = case['states'], len(all_rows)
            if (len(world['states']) != n or len(world['masks']) != n or world['root'] != 0
                    or identity['case_id'] != case['case_id'] or identity['ordinal'] != case['ordinal']
                    or identity['shape'] != [n, 48] or identity['dtype'] != 'little-endian binary64'
                    or identity['state_order'] != 'original raw states list index'
                    or identity['same_tanh_return_object'] is not True
                    or summary['detail']['case_id'] != case['case_id']):
                raise ValueError('case binding')
            for field, key in [('world_input', prefix+'_world'), ('H48', prefix+'_hidden'),
                               ('forward50', prefix+'_forward'), ('candidate', 'checkpoint')]:
                pin = protocol['inputs'][key]
                if any(identity[field][q] != pin[q] for q in ('bytes', 'sha256')):
                    raise ValueError('saved identity input mismatch')
            neg = {}
            for law in ('independent', 'learned'):
                delta = gz_json(data[prefix+'_delta_'+law])
                if (delta['case_id'] != case['case_id'] or delta['law'] != law or delta['root'] != 0
                        or delta['delta_order'] != 'original state list'):
                    raise ValueError('delta identity')
                values = delta['deltas']['reference_r3']
                if len(values) != n:
                    raise ValueError('delta state count')
                ids = []
                for i, value in enumerate(values):
                    if not isinstance(value, (str, int)) or len(str(value)) > 5000:
                        raise ValueError('delta representation')
                    q = Fraction(value)
                    if max(q.numerator.bit_length(), q.denominator.bit_length()) > 8192:
                        raise ValueError('delta rational bound')
                    counts['delta_sign_comparisons'] += 1
                    if q < 0:
                        ids.append(i)
                        target.add(start+i)
                saved = summary['paired']['paired'][law]['reference_r3']
                if ids != saved['negative_state_indices'] or len(ids) != saved['negative']:
                    raise ValueError('saved negative index consistency')
                neg[law] = ids
            stage = 'public_reconstruction_'+prefix
            rows = geometry['reconstruct'](np, world, data[prefix+'_forward'], joint, counts)
            all_rows.extend(rows)
            all_hidden.append(data[prefix+'_hidden'])
            row_map.extend({'global_row': start+i, 'case_id': case['case_id'], 'state_index': i} for i in range(n))
            labels.append({'case_id': case['case_id'], 'ordinal': case['ordinal'], 'global_start': start,
                           'states': n, 'negative_by_law': neg})
        if len(all_rows) != 597 or len(row_map) != 597:
            raise ValueError('fixed combined row count')
        sink.object('FIXED_GATE_LABELS.json', {'definition': 'target if e6-R3 negative in either original saved law; all other rows protected',
                    'cases': labels, 'target_global_rows': sorted(target),
                    'protected_global_rows': [i for i in range(597) if i not in target], 'row_map': row_map,
                    'Fresh6_read': False, 'new_values_or_DP': 0})
        sink.write('X85.f64le', b''.join(all_rows))
        sink.write('XBAR86.f64le', b''.join(x+struct.pack('<d', 1.) for x in all_rows))
        stage = 'numeric_input_aliases'
        aliases = geometry['aliases'](all_rows, target, counts)
        sink.object('NUMERIC_INPUT_ALIAS_GROUPS.json', aliases)
        stage = 'all_saved_hidden_pair_geometry'
        pairs, units = geometry['pair_geometry'](b''.join(all_hidden), model['network'], target, counts, checkpoint)
        sink.object('ALL_HIDDEN_PAIR_GEOMETRY.json', {'case_order': labels, 'pairs': pairs,
                    'scope': 'exact arithmetic on stored rounded H; not a real-tanh or new-machine-output error bound'})
        sink.object('ALL_SOURCE_UNIT_MERGE_DIAGNOSTICS.json', {'source_units': units,
                    'scope': 'all 48 source units; nearest receiver diagnostic only; no u/v, candidate, or quality claim'})
        expected = {'original_joint_public_calls': 597, 'original_legacy_public_calls': 597,
                    'independent_public_calls': 597, 'public_word_comparisons': 25671,
                    'saved_mass_bank_finite_checks': 25074, 'alias_numeric_word_decodes': 50745,
                    'hidden_dyadic_decodes': 28656, 'readout_dyadic_decodes': 192,
                    'exact_pair_differences': 673416, 'exact_maximum_comparisons': 1346832,
                    'outgoing_square_products': 192, 'selected_merge_bound_products': 192,
                    'delta_sign_comparisons': 1194}
        if counts != expected or len(pairs) != 1128 or len(units) != 48:
            raise ValueError('work ledger mismatch')
        stage = 'input_pin_closeout'
        for pin in protocol['inputs'].values():
            read_pin(pin)
        if protocol_path.read_bytes() != protocol_raw:
            raise ValueError('protocol changed')
        checkpoint()
        lowest_bound = min(units, key=lambda u: (max(Fraction(v) for v in u['saved_hidden_algebra_merge_bounds']), u['source_unit']))
        lowest_floor = min(units, key=lambda u: (Fraction(u['parameterization_floor_squared']), u['source_unit']))
        result.update({'target_rows': len(target), 'protected_rows': 597-len(target),
                       'distinct_numeric_inputs': aliases['distinct_numeric_inputs'],
                       'opposed_gate_groups': aliases['opposed_gate_group_count'],
                       'lowest_max_saved_merge_bound_diagnostic': lowest_bound,
                       'lowest_distance_floor_diagnostic': lowest_floor,
                       'all_input_pins_unchanged': True})
        success, stage = True, 'scientific_body_completed'
    except BaseException as error:
        result['failure'] = {'stage': stage, 'type': type(error).__name__, 'message': str(error),
                             'traceback': traceback.format_exc(limit=12)}
    finally:
        signal.alarm(0)
    result.update({'key': KEY, 'passed': success, 'stage': stage, 'counts': counts,
                   'cpu_ns_through_body': time.process_time_ns()-cpu0,
                   'wall_ns_through_body': time.monotonic_ns()-wall0,
                   'maxrss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   'zero_counts': {'Actor_forward': 0, 'tanh': 0, 'analytic_dynamics': 0,
                                   'Belief_update': 0, 'DP': 0, 'backprop': 0, 'candidate': 0,
                                   'gate_solver': 0, 'target_RNG': 0, 'native_call': 0},
                   'output_records_before_result': list(sink.records),
                   'ledger_scope': 'named scientific operations, not all interpreter, hashing, parsing, or integer bit operations'})
    rec = sink.object('RESULT.json', result)
    sink.object('OUTPUT_MANIFEST.json', {'key': KEY, 'passed': success,
                    'files': list(sink.records), 'manifest_excludes_itself': True})
    print(json.dumps({'key': KEY, 'passed': success, 'result': rec}, sort_keys=True))
    return 0 if success else 2


if __name__ == '__main__':
    raise SystemExit(main())
