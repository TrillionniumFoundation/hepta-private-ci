"""One authenticated old-system anchored projection; original execution gated."""
import time
START_CPU, START_WALL = time.process_time(), time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import traceback
import types
from fractions import Fraction

MIB = 1 << 20
DATA_CAP, FINAL_RESERVE = 23 * MIB, MIB


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read_bytes(path, cap, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if before.st_size > cap:
            raise ValueError('bounded whole file')
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if identity(before) != identity(after) or len(raw) != before.st_size or len(raw) > cap:
        raise ValueError('whole file changed')
    if expected is not None and pin(raw) != expected:
        raise ValueError('whole file identity')
    return raw


def exact_json(value):
    if type(value) is Fraction:
        # Decimal conversion has an unrelated default digit cap in CPython.
        # Hex is exact, bounded by the frozen rational bit cap, and not a float.
        return {'numerator_hex': hex(value.numerator), 'denominator_hex': hex(value.denominator)}
    raise TypeError('unexpected result type: ' + type(value).__name__)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       allow_nan=False, default=exact_json) + '\n').encode()


def main():
    protocol_path, protocol_sha, inputs_path, output_path = sys.argv[1:]
    out = Path(output_path)
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    result = {'schema': 'hepta-fixed48-anchored-projection-actual-v1',
              'status': 'FAILED', 'stage': 'SOURCE_ADMISSION', 'error': None,
              'projection_returned': False, 'component': None,
              'input_files': {}, 'artifacts': {}, 'actual_model_or_DP_calls': 0}
    audit, source = {}, {}
    prefix_number = 0
    last_progress = None

    def write(name, data, *, final=False, replace=False):
        nonlocal prefix_number
        if Path(name).name != name or type(data) is not bytes:
            raise ValueError('flat owned output required')
        current = list(out.iterdir())
        if any(not p.is_file() or p.is_symlink() for p in current):
            raise ValueError('unexpected owned writer/type')
        used = sum(p.stat().st_size for p in current)
        if used + len(data) > (DATA_CAP + FINAL_RESERVE if final else DATA_CAP):
            raise ValueError('bounded output including temporary copy')
        path = out / name
        if replace:
            prefix_number += 1
            target = out / ('PREFIX_TEMP_%04d.json' % prefix_number)
        else:
            target = path
        with target.open('xb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        if replace:
            os.replace(target, path)
        fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return pin(data)

    def prefix():
        record = {'schema': 'hepta-fixed48-anchored-projection-prefix-v1',
                  'stage': result['stage'], 'input_files': result['input_files'],
                  'projection_returned': result['projection_returned'],
                  'exact_audit': audit, 'self_cpu_seconds': time.process_time() - START_CPU,
                  'wall_seconds': time.monotonic() - START_WALL}
        write('PREFIX.json', canonical(record), replace=True)

    def budget():
        nonlocal last_progress
        if time.process_time() - START_CPU > 110 or time.monotonic() - START_WALL > 135:
            raise TimeoutError('fixed whole-child body budget')
        eq = audit.get('equalities', {})
        key = (audit.get('phase'), len(eq.get('gram_upper', ())) // 256,
               eq.get('reduction', {}).get('completed_pivot_columns', 0) // 4,
               audit.get('representation', {}).get('completed', 0) // 32,
               audit.get('rows_completed', 0) // 64)
        if key != last_progress:
            prefix()
            last_progress = key
        if time.process_time() - START_CPU > 110 or time.monotonic() - START_WALL > 135:
            raise TimeoutError('fixed body budget including prefix persistence')

    try:
        pr = read_bytes(protocol_path, MIB)
        if hashlib.sha256(pr).hexdigest() != protocol_sha:
            raise ValueError('actual protocol SHA')
        p = json.loads(pr)
        if p['schema'] != 'hepta-fixed48-anchored-projection-actual-protocol-v1' or p['status'] != 'FROZEN_FOR_ONE_LOCAL_STUDY':
            raise ValueError('unfrozen original entry')
        if (p['body_budget'] != {'cpu_seconds': 110, 'wall_seconds': 135}
                or p['entry_cpu_rlimit'] != [120, 125]
                or p['entry_address_space_bytes'] != 512 * MIB
                or p['minimum_free_bytes'] != 64 * MIB
                or p['maximum_scientific_output_bytes'] != DATA_CAP + FINAL_RESERVE):
            raise ValueError('frozen resource limits')
        if platform.python_implementation() != 'CPython' or tuple(sys.version_info[:3]) != (3, 12, 14):
            raise ValueError('reviewed original Python version')
        if not sys.dont_write_bytecode or any(k == 'numpy' or k.startswith('numpy.') for k in sys.modules):
            raise ValueError('fresh -B stdlib entry required')
        if set(os.sched_getaffinity(0)) != {p['affinity_cpu']}:
            raise ValueError('frozen single CPU affinity')
        free = os.statvfs(out)
        if free.f_bavail * free.f_frsize < p['minimum_free_bytes']:
            raise ValueError('fixed disk reserve')
        resource.setrlimit(resource.RLIMIT_CPU, tuple(p['entry_cpu_rlimit']))
        resource.setrlimit(resource.RLIMIT_AS, (512 * MIB, 512 * MIB))
        root = Path(protocol_path).parent
        for name, expected in p['source_files'].items():
            if Path(name).name != name:
                raise ValueError('flat immutable source closure')
            source[name] = read_bytes(root / name, MIB, expected)
        cp = source['CORE_PROTOCOL.json']
        if pin(cp) != p['core_protocol']:
            raise ValueError('qualified core protocol binding')
        core_protocol = json.loads(cp)
        if core_protocol['status'] != 'QUALIFIED_CORE_ORIGINAL_ENTRY_REQUIRED':
            raise ValueError('unqualified core metadata')
        for name, expected in core_protocol['source_files'].items():
            if name not in source or pin(source[name]) != expected:
                raise ValueError('complete core source closure')
        if pin(source['CHECKER_PROTOCOL.json']) != p['original_input_contract']:
            raise ValueError('unchanged five-file authentication contract')
        checker = json.loads(source['CHECKER_PROTOCOL.json'])
        for name in ('input_binding.py', 'inner_primal.py'):
            if pin(source[name]) != checker['source_files'][name]:
                raise ValueError('unchanged original decoder and RN64 source')
        method = json.loads(source['METHOD_FREEZE.json'])
        if method['input_files'] != checker['input_files'] or method['row_identity_sha256'] != checker['binding']['row_identity_sha256']:
            raise ValueError('fixed original inputs and row identity')
        modules = {}
        for name in ('input_binding', 'inner_primal', 'anchored_projection'):
            if name in sys.modules:
                raise ValueError('foreign preloaded module')
            mod = types.ModuleType(name)
            mod.__file__ = str(root / (name + '.py'))
            sys.modules[name] = mod
            exec(compile(source[name + '.py'], mod.__file__, 'exec'), mod.__dict__)
            modules[name] = mod
        core, binder, rn = (modules[n] for n in ('anchored_projection', 'input_binding', 'inner_primal'))
        if (core.RN is not rn or tuple(method['support_rows']) != core.SUPPORT
                or core.TAU != Fraction(method['one_proposal']['tau'])
                or core.MAX_BITS != 16384 or core.MAX_PRIMITIVES != 2000000
                or rn.MAX_BITS != 8192):
            raise ValueError('fixed method and RN module identity')
        config_raw = read_bytes(inputs_path, 65536, p['input_manifest'])
        config = json.loads(config_raw)
        if set(config) != set(checker['input_files']) or any(type(x) is not str for x in config.values()):
            raise ValueError('five exact input locators')
        result['artifacts']['INPUTS.original.json'] = write('INPUTS.original.json', config_raw)
        result['stage'] = 'ORIGINAL_BYTE_ADMISSION'
        blobs = {}
        prefix()
        for name, expected in checker['input_files'].items():
            blobs[name] = read_bytes(config[name], 2 * MIB, expected)
            result['input_files'][name] = pin(blobs[name])
            prefix()
        admitted = binder.authenticate(blobs, checker)
        # These repeat two bounded, already authenticated NPZ decodes to expose
        # extra payloads; they do not rebuild A or re-run any numerical study.
        vectors = binder.arrays(blobs['vectors'], checker['vector_arrays'])
        rhs = binder.arrays(blobs['rhs'], checker['rhs_arrays'])
        result['original_inputs_authenticated'] = True
        result['repeated_authenticated_npz_decodes'] = 2
        result['source_closure_authenticated'] = True
        result['stage'] = 'EXACT_INPUT_DECODE'
        budget()
        def decode(raw, n):
            values = []
            for word in rn.words(raw, n):
                values.append(rn.rational_word(word))
                if len(values) % 128 == 0:
                    budget()
            return tuple(values)
        matrix = tuple(decode(admitted['matrix'][i * 1176:(i + 1) * 1176], 147)
                       for i in range(657))
        inner, outer = decode(admitted['inner'], 657), decode(rhs['outer'], 657)
        q0, point = decode(admitted['parent_q'], 147), decode(admitted['point'], 147)
        multipliers = decode(vectors['multipliers'], 657)
        result['stage'] = 'ONE_EXACT_ANCHORED_PROJECTION'
        prefix()
        component = core.original_project(matrix, inner, outer, q0, point,
                                          multipliers, budget=budget, audit=audit)
        result['projection_returned'] = True
        represented = component.pop('represented_Q', None)
        if represented is not None:
            if len(represented) != 1176:
                raise ValueError('complete 147 final words')
            result['artifacts']['REPRESENTED_Q.f64'] = write('REPRESENTED_Q.f64', represented)
        result['component'] = component
        result['stage'] = 'PERSISTING_COMPLETE_PROJECTION'
        result['artifacts']['WITNESS.json'] = write('WITNESS.json', canonical(audit))
        prefix()
        budget()
        result.update(status='COMPLETE', stage='COMPLETE')
    except BaseException as exc:
        result['status'] = 'FAILED'
        result['error'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
        try:
            prefix()
        except BaseException:
            result['failure_prefix_write_error'] = traceback.format_exc()
    result['work_prefix'] = {k: audit.get(k, 0) for k in ('equality_projection_attempts', 'proposed_vectors_completed', 'rows_completed')}
    result['work_prefix']['arithmetic'] = audit.get('arithmetic', {})
    result['work_prefix']['final_word_attempts'] = audit.get('representation', {}).get('attempts', 0)
    result['work_prefix']['final_words_completed'] = audit.get('representation', {}).get('completed', 0)
    result['body_cost_before_final_write'] = {'self_cpu_seconds': time.process_time() - START_CPU,
                                            'wall_seconds': time.monotonic() - START_WALL,
                                            'initial_time_import_and_final_persistence_excluded': True}
    result['scope'] = {'new_exact_optimization_arithmetic': True, 'numerical_QP_LP_calls': 0,
                       'new_gradient_or_head_calls': 0, 'new_model_or_DP_calls': 0,
                       'full_checkpoint_builds': 0, 'weights_applied': 0,
                       'actual_source_numeric_profile_requalified': False,
                       'new_candidate_quality_evaluation': False,
                       'parameters_changed_from_pre_readout_freeze': False,
                       'original_R0_gate_unchanged': True, 'production_adoption': False}
    write('RESULT.json', canonical(result), final=True)
    print(json.dumps({'status': result['status'], 'stage': result['stage'],
                      'projection_returned': result['projection_returned'],
                      'component_status': result['component'].get('status') if result['component'] else None}, sort_keys=True))
    return 0 if result['status'] == 'COMPLETE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
