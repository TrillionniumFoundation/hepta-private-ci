"""Private CPU600 entry for the finite DP/word bound, supplied as router code.

Private inputs are exactly INPUT.json and the two pinned mathematical modules.
No original model, codec, native binary, target loader or network is invoked.
The root must supply an actually admitted extraction before dispatching this.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time

PROFILE = 'ndu.j1.text-bottleneck-bound.v1'
MODULES = {
    'ieee64_exact.py': {'bytes': 4513, 'sha256': '94712becde6cf8b592460e926443706e364dd38cf85dde5ddaf2658a9f12d964'},
    'bound_core.py': {'bytes': 18592, 'sha256': 'cf7594836ff45b791d6e225a6cab203674eafbc1b0befdcc323d7d2724bb3d8d'},
}
INPUT_NAME = 'INPUT.json'
INPUT_CAP, OUTPUT_CAP = 128 << 10, 4 << 20
PROCESS_PROFILE = {
    'name': 'private-cpu-process-600-as16g-v1', 'wall_seconds': 600,
    'cpu_soft_seconds': 550, 'cpu_hard_seconds': 560,
    'address_space_bytes': 16 << 30, 'file_bytes': 4 << 20,
    'nofile': 64, 'core_bytes': 0, 'nice': 15, 'affinity_count': 1,
    'scope': 'scientific-child-process', 'cgroup_enforced': False,
    'aggregate_memory_or_CPU_quota_claimed': False,
}
START_WALL, START_CPU = time.monotonic(), time.process_time()
OUT = Path(os.environ.get('HEPTA_PRIVATE_INPUT_ATTESTATION', __file__)).absolute().parent


def require(value, message):
    if not value:
        raise ValueError(message)


def check():
    require(time.monotonic() - START_WALL <= 480
        and time.process_time() - START_CPU <= 500, 'Finite-bound private inner deadline')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=True, allow_nan=False).encode('ascii') + b'\n'


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    def nonfinite(_):
        raise ValueError('Nonfinite JSON token')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def regular(path, maximum, expected=None):
    check()
    path = Path(path)
    require(path.is_absolute() and '..' not in path.parts, 'Absolute private/work file')
    require(all(not p.is_symlink() for p in (path, *path.parents)), 'No symlink source path')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and 0 < before.st_size <= maximum, 'Bounded complete regular source')
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    current = path.lstat()
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink')
    require(all(getattr(before, k) == getattr(after, k) == getattr(current, k) for k in fields)
        and len(raw) == before.st_size <= maximum, 'Whole stable source through EOF')
    if expected is not None:
        require(pin(raw) == expected, 'Exact source/input bytes')
    return raw


def write(name, value):
    raw = canonical(value)
    require(len(raw) <= OUTPUT_CAP, 'Private per-artifact4MiB bound')
    fd = os.open(OUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    require(regular(OUT / name, OUTPUT_CAP) == raw, 'Whole output readback')
    return pin(raw)


def main():
    os.umask(0o077)
    require(sys.version_info >= (3, 10), 'Python3.10 or newer integer/Fraction semantics')
    source_pin = pin(regular(Path(__file__).absolute(), 128 << 10))
    input_root = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
    attestation_path = Path(os.environ['HEPTA_PRIVATE_INPUT_ATTESTATION'])
    require(attestation_path == OUT / 'hepta-input-attestation.json'
        and input_root.is_absolute() and '..' not in input_root.parts,
        'Actual private600 stage paths')
    attestation = parse(regular(attestation_path, 128 << 10))
    process = parse(regular(OUT / 'hepta-process-resources.json', 128 << 10))
    require(attestation['schema'] == 'hepta-colab-private-input-attestation-cpu600-v1'
        and attestation['all_file_bytes_verified_before_child'] is True
        and attestation['all_file_bytes_unchanged_after_child'] is None
        and attestation['input_root'] == str(input_root), 'Actual parent private input attestation')
    require(process['schema'] == 'hepta-colab-private-process-resource-cpu600-v1'
        and process['profile'] == PROCESS_PROFILE and process['cgroup_enforced'] is False
        and process['source_imports_before_limits'] is False
        and process['code_sha256'] == source_pin['sha256'], 'Actual closed private CPU600 process contract')
    require(process['identity'] == {k: attestation[k] for k in
        ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id')},
        'Same actual kernel, private stage and scientific child')
    maxima = {'CPU': (550, 560), 'AS': (16 << 30, 16 << 30),
        'FSIZE': (4 << 20, 4 << 20), 'NOFILE': (64, 64), 'CORE': (0, 0)}
    for name, upper in maxima.items():
        actual = list(resource.getrlimit(getattr(resource, 'RLIMIT_' + name)))
        require(actual == process['actual_rlimits'][name]
            and all(type(x) is int and 0 <= x <= cap for x, cap in zip(actual, upper)),
            'Unchanged actual inherited process limits')
    affinity = sorted(os.sched_getaffinity(0))
    require(affinity == process['affinity'] and len(affinity) == 1
        and os.nice(0) == process['nice'] and process['nice'] >= 15,
        'Actual one-CPU affinity and priority')
    expected_names = {*MODULES, INPUT_NAME}
    require({p.name for p in input_root.iterdir()} == expected_names
        and type(attestation['files']) is list and len(attestation['files']) == 3,
        'Exactly three private inputs, no original archive upload')
    declared = {}
    for row in attestation['files']:
        require(type(row) is dict and set(row) == {'name', 'bytes', 'sha256'}
            and row['name'] not in declared, 'Unique complete private descriptors')
        declared[row['name']] = {k: row[k] for k in ('bytes', 'sha256')}
    require(set(declared) == expected_names
        and attestation['total_bytes'] == sum(row['bytes'] for row in declared.values()) <= 8 << 20,
        'Actual complete private input inventory')
    for name, expected in MODULES.items():
        require(declared[name] == expected, 'Frozen exact mathematical source')
        regular(input_root / name, 128 << 10, expected)
    raw_input = regular(input_root / INPUT_NAME, INPUT_CAP, declared[INPUT_NAME])
    data = parse(raw_input)
    require('bound_core' not in sys.modules and 'ieee64_exact' not in sys.modules,
        'Fresh finite calculator modules')
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(input_root))
    from bound_core import calculate
    result = calculate(data, check)
    check()
    for name, expected in declared.items():
        regular(input_root / name, 128 << 10, expected)
    require(pin(regular(Path(__file__).absolute(), 128 << 10)) == source_pin,
        'Actual entry source unchanged through calculation')
    result['actual_run'] = {'entry_source': source_pin, 'module_sources': MODULES,
        'private_input': declared[INPUT_NAME],
        'router_private_manifest_sha256': attestation['manifest_sha256'],
        'colab_job_id': attestation['job_id'],
        'producer_extraction': data['original_extraction']}
    checks = {'schema': PROFILE + '.proof-checks', 'calculation_complete': True,
        'finite_dp_and_rational_assertions_passed': True,
        'full_saved_producer_revalidated_here': False,
        'actual_reader_admission_is_root_supplied': True,
        'old_binary_executed_on_Colab': False, 'new_scientific_candidate_calls': 0,
        'new_original_model_native_codec_target_loader_calls': 0,
        'new_math_counts': result['new_math_counts'],
        'machine_conclusion_requires_stated_original_arithmetic_assumptions': True,
        'all_private_inputs_read_through_EOF_before_and_after': True,
        'entry_source': source_pin, 'private_input': declared[INPUT_NAME],
        'private_process_contract': PROCESS_PROFILE,
        'actual_process_limits': process['actual_rlimits'], 'actual_affinity': affinity,
        'cgroup_or_aggregate_quota_claimed': False,
        'wall_seconds': time.monotonic() - START_WALL,
        'cpu_seconds': time.process_time() - START_CPU,
        'max_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    result_pin = write('DP_BOUND.json', result)
    checks['DP_BOUND'] = result_pin
    checks_pin = write('PROOF_CHECKS.json', checks)
    print(json.dumps({'schema': PROFILE + '.receipt', 'calculation_complete': True,
        'decision': result['decision'], 'DP_BOUND': result_pin, 'PROOF_CHECKS': checks_pin},
        sort_keys=True, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        failure = {'schema': PROFILE + '.failed', 'calculation_complete': False,
            'decision': None, 'error_type': type(error).__name__,
            'no_certificate_from_partial_or_failed_run': True}
        for name in ('DP_BOUND.json', 'PROOF_CHECKS.json'):
            try:
                if not (OUT / name).exists():
                    write(name, failure)
            except Exception:
                pass
        print(json.dumps(failure, sort_keys=True, separators=(',', ':')), flush=True)
        raise SystemExit(1)
