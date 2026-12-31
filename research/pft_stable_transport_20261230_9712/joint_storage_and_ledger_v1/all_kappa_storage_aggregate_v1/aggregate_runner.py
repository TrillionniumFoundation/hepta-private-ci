"""Public-aggregate-only runner: exactly one conditional core call after binding."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import types
from fractions import Fraction as F

SOURCE_ROSTER = {'binding', 'runner', 'operator', 'core', 'storage_theory', 'gain_source', 'gain_theory', 'gain_review'}
INPUT_ROSTER = {'uniform', 'kappa', 'gain'}


def strict_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    def constant(_):
        raise ValueError('nonfinite JSON constant')
    result = json.loads(data, object_pairs_hook=pairs, parse_constant=constant)
    def finite(value):
        if type(value) is float and not math.isfinite(value):
            raise ValueError('nonfinite JSON number')
        if isinstance(value, dict):
            for v in value.values(): finite(v)
        elif isinstance(value, list):
            for v in value: finite(v)
    finite(result)
    return result


def read_frozen(alias, specification, state, limit):
    work = state['work']
    entry = {'alias': alias, 'attempted': True, 'completed': False, 'identity_qualified': False,
             'python_read_bytes': 0}
    state['file_read_ledger'].append(entry)
    work['file_reads_attempted'] += 1
    size = specification['bytes']
    if type(size) is not int or not 0 <= size <= limit or not Path(specification['path']).is_absolute():
        raise ValueError('invalid bounded absolute file specification')
    with Path(specification['path']).open('rb') as handle:
        raw = handle.read(size + 1)
    entry['python_read_bytes'] = len(raw)
    work['python_file_bytes_read'] += len(raw)
    entry['sha256'] = hashlib.sha256(raw).hexdigest()
    if len(raw) != size or entry['sha256'] != specification['sha256']:
        raise ValueError('frozen file identity mismatch: ' + alias)
    entry.update(completed=True, identity_qualified=True)
    work['file_reads_completed'] += 1
    return raw


def module_snapshot(name, source, path):
    module = types.ModuleType(name)
    module.__file__ = path
    exec(compile(source, path, 'exec'), module.__dict__)
    return module


def record(q):
    out = {'numerator_hex': hex(q.numerator), 'denominator_hex': hex(q.denominator)}
    scale = 10 ** 24
    low, high = q.numerator * scale // q.denominator, -((-q.numerator * scale) // q.denominator)
    if max(abs(low).bit_length(), abs(high).bit_length()) <= 4096:
        def dec(n):
            sign = '-' if n < 0 else ''; n = abs(n)
            return sign + str(n // scale) + '.' + str(n % scale).zfill(24)
        out.update(decimal_lower=dec(low), decimal_upper=dec(high))
    else:
        out.update(decimal_lower=None, decimal_upper=None, decimal_display_omitted_due_to_size=True)
    return out


def serializable(value):
    if type(value) is F:
        return record(value)
    if isinstance(value, dict):
        return {k: serializable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(v) for v in value]
    return value


def main():
    started, usage0 = time.monotonic(), resource.getrusage(resource.RUSAGE_SELF)
    state = {'schema': 'hepta.all-kappa-storage.aggregate-public-result.v1', 'status': 'starting',
             'phase': 'request', 'file_read_ledger': [], 'core_trace': {},
             'work': dict.fromkeys(['file_reads_attempted', 'file_reads_completed', 'python_file_bytes_read',
                 'semantic_checks_attempted', 'semantic_checks_completed', 'exact_records_attempted',
                 'exact_records_completed', 'gain_arithmetic_attempted', 'gain_arithmetic_completed',
                 'core_calls_attempted', 'core_calls_completed', 'source_post_checks_attempted',
                 'source_post_checks_completed', 'input_post_checks_attempted', 'input_post_checks_completed'], 0),
             'real_NPZ_reads': 0, 'array_deserializations': 0, 'model_forwards': 0,
             'candidate_constructions': 0, 'optimizer_calls': 0, 'automatic_science_retry': False,
             'physical_io_bytes': None, 'all_F32_parameter_optimality_claimed': False,
             'whole_model_optimality_claimed': False, 'source_request_bindings_unchanged': False}
    output, request, private_error = None, None, None
    try:
        request_raw = sys.stdin.buffer.read(65537)
        if len(request_raw) > 65536:
            raise ValueError('request byte cap exceeded')
        request = strict_json(request_raw)
        if type(request) is not dict or set(request) != {'request_id', 'protocol_path', 'protocol_bytes', 'protocol_sha256', 'output_directory'}:
            raise ValueError('request roster mismatch')
        output = Path(request['output_directory'])
        if not output.is_absolute() or not output.is_dir():
            raise ValueError('operator-created output directory required')
        specification = {'path': request['protocol_path'], 'bytes': request['protocol_bytes'], 'sha256': request['protocol_sha256']}
        protocol_raw = read_frozen('protocol', specification, state, 1048576)
        protocol = strict_json(protocol_raw)
        if protocol['schema'] != 'hepta.all-kappa-storage.aggregate-protocol.v1' or protocol['request_id'] != request['request_id']:
            raise ValueError('protocol schema/request identity mismatch')
        if protocol['mode'] not in ['actual_aggregate_only', 'synthetic_qualification']:
            raise ValueError('unsupported execution mode')
        expected_profile = {'cpus': 1, 'threads': 1, 'address_space_bytes': 536870912,
                            'file_bytes': 67108864, 'cpu_seconds': 30, 'wall_seconds': 40}
        if protocol['profile'] != expected_profile:
            raise ValueError('fixed runtime profile mismatch')
        observed = {'affinity_cpu_count': len(os.sched_getaffinity(0)),
                    'address_space_limit': list(resource.getrlimit(resource.RLIMIT_AS)),
                    'cpu_limit': list(resource.getrlimit(resource.RLIMIT_CPU)),
                    'file_limit': list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                    'thread_environment': {k: os.environ.get(k) for k in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS']},
                    'python_version': sys.version.split()[0]}
        if observed['affinity_cpu_count'] != 1 or observed['address_space_limit'] != [536870912, 536870912] or observed['cpu_limit'] != [30, 30] or observed['file_limit'] != [67108864, 67108864] or set(observed['thread_environment'].values()) != {'1'}:
            raise ValueError('required runtime limits not observed')
        state['observed_runtime'] = observed
        if set(protocol['sources']) != SOURCE_ROSTER or set(protocol['inputs']) != INPUT_ROSTER:
            raise ValueError('source/input roster mismatch')
        state.update(protocol_sha256=hashlib.sha256(protocol_raw).hexdigest(), mode=protocol['mode'], phase='source_snapshot')
        sources = {role: read_frozen('source:' + role, protocol['sources'][role], state, 262144) for role in sorted(SOURCE_ROSTER)}
        binding = module_snapshot('frozen_aggregate_binding', sources['binding'], protocol['sources']['binding']['path'])
        binding.need(protocol['sources']['core']['sha256'] == binding.CORE_SHA and
                     protocol['sources']['storage_theory']['sha256'] == binding.STORAGE_THEORY_SHA,
                     'reviewed storage core/theory identity mismatch', state['work'])
        if protocol['mode'] == 'actual_aggregate_only':
            binding.need(protocol['inputs']['uniform']['sha256'] == binding.ACTUAL_UNIFORM_SHA and
                         protocol['inputs']['kappa']['sha256'] == binding.ACTUAL_KAPPA_SHA and
                         protocol['inputs']['gain']['sha256'] == binding.ACTUAL_GAIN_SHA,
                         'actual upstream identities not original frozen audits', state['work'])
            binding.need(protocol['expected']['dimensions'] == {'feature': 768, 'selected': 764, 'constraints': 42} and
                         protocol['expected']['violating_columns'] == 201 and protocol['expected']['total_columns'] == 764,
                         'actual geometry/count premise mismatch', state['work'])
        state['phase'] = 'public_aggregate_binding'
        inputs = {role: strict_json(read_frozen('input:' + role, protocol['inputs'][role], state, 2097152)) for role in sorted(INPUT_ROSTER)}
        params, report = binding.validate(inputs['uniform'], inputs['kappa'], inputs['gain'], protocol, state['work'])
        state['binding_report'] = serializable(report)
        state['phase'] = 'one_core_call'
        core = module_snapshot('frozen_all_kappa_core', sources['core'], protocol['sources']['core']['path'])
        state['work']['core_calls_attempted'] += 1
        bound = core.bound_all_kappa(params['d'], params['m'], params['norms'], params['U'], params['uc'],
            ideal_lower=params['L_all'], ideal_lower_scope='all_feasible_kappa', trace=state['core_trace'])
        state['work']['core_calls_completed'] += 1
        state['output'] = serializable(bound)
        state['phase'] = 'post_identity'
        for role in sorted(SOURCE_ROSTER):
            state['work']['source_post_checks_attempted'] += 1
            read_frozen('post:source:' + role, protocol['sources'][role], state, 262144)
            state['work']['source_post_checks_completed'] += 1
        for role in sorted(INPUT_ROSTER):
            state['work']['input_post_checks_attempted'] += 1
            read_frozen('post:input:' + role, protocol['inputs'][role], state, 2097152)
            state['work']['input_post_checks_completed'] += 1
        read_frozen('post:protocol', specification, state, 1048576)
        state.update(status='bounded_all_feasible_kappa_storage_family', source_request_bindings_unchanged=True,
                     phase='completed', full_positive_u_and_all_feasible_kappa=True,
                     result_valid_for_claim=True, actual_instantiation_completed=protocol['mode'] == 'actual_aggregate_only')
    except BaseException as error:
        state.update(status='failed', error_type=type(error).__name__, result_valid_for_claim=False,
                     actual_instantiation_completed=False)
        private_error = {'error': str(error), 'traceback': traceback.format_exc()}
        if type(error).__name__ in ('BindingError', 'ValueError', 'ArithmeticError') and '/' not in str(error) and '\\' not in str(error):
            state['error'] = str(error)
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        state['internal_cost'] = {'wall_seconds': time.monotonic() - started,
            'cpu_user_seconds': usage.ru_utime - usage0.ru_utime, 'cpu_system_seconds': usage.ru_stime - usage0.ru_stime,
            'peak_rss_kib': usage.ru_maxrss, 'scope': 'nested child main; outer operator measures complete child'}
        if output is not None and output.is_dir():
            (output / 'AGGREGATE_RESULTS.public.json').write_text(json.dumps(state, sort_keys=True, indent=2) + '\n')
            witness = {'request': request, 'private_failure': private_error, 'public_result_sha256': hashlib.sha256((output / 'AGGREGATE_RESULTS.public.json').read_bytes()).hexdigest()}
            (output / 'AGGREGATE_TRACE.private.json').write_text(json.dumps(witness, sort_keys=True, indent=2) + '\n')
    print(json.dumps({'status': state['status'], 'work': state['work']}))
    return 0 if state['status'] == 'bounded_all_feasible_kappa_storage_family' else 1


if __name__ == '__main__':
    raise SystemExit(main())
