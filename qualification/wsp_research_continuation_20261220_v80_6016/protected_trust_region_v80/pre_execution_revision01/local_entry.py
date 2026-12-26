"""Single bounded protected-response diagnostic on already captured private inputs."""
import os
import resource
import sys
import time

CPU0, WALL0 = time.process_time(), time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (45, 46))
resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
if os.getpriority(os.PRIO_PROCESS, 0) < 15:
    os.setpriority(os.PRIO_PROCESS, 0, 15)
sys.dont_write_bytecode = True

import hashlib
import json
from pathlib import Path
import signal
import traceback

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / 'actual'
OUTPUT.mkdir(mode=0o700, exist_ok=False)
index, total_bytes, event_bytes, event_count = [], 0, 0, 0
events = (OUTPUT / 'OPERATIONS.jsonl').open('xb', buffering=0)
os.fchmod(events.fileno(), 0o600)


class Unresolved(Exception):
    pass


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def complete_write(handle, raw):
    at = 0
    while at < len(raw):
        n = handle.write(raw[at:])
        require(bool(n), 'complete_output_write')
        at += n


def save(name, value, metadata=None):
    global total_bytes
    require(Path(name).name == name and name not in ('', '.', '..'), 'flat_output_name')
    raw = value if isinstance(value, bytes) else json_bytes(value)
    require(len(raw) <= 4194304 and total_bytes + len(raw) <= 16777216 and len(index) < 48,
            'predeclared_output_caps')
    with (OUTPUT / name).open('xb', buffering=0) as handle:
        os.fchmod(handle.fileno(), 0o600)
        complete_write(handle, raw)
        os.fsync(handle.fileno())
    require((OUTPUT / name).read_bytes() == raw, 'original_output_readback')
    index.append({'name': name, **pin(raw), 'metadata': metadata})
    total_bytes += len(raw)


def event(kind, details, sync=False):
    global event_bytes, event_count
    raw = json_bytes({'sequence': event_count, 'kind': kind, 'details': details,
                      'source_CPU_seconds': time.process_time() - CPU0,
                      'source_wall_seconds': time.monotonic() - WALL0})
    require(len(raw) <= 4096 and event_bytes + len(raw) <= 1048576 and event_count < 2048,
            'bounded_operation_journal')
    complete_write(events, raw)
    event_bytes += len(raw)
    event_count += 1
    if sync:
        os.fsync(events.fileno())


def budget():
    if time.process_time() - CPU0 > 40 or time.monotonic() - WALL0 > 55:
        raise Unresolved('fixed_source_CPU40_wall55')


def limit(signum, frame):
    raise Unresolved('process_signal_limit:' + str(signum))


signal.signal(signal.SIGALRM, limit)
signal.signal(signal.SIGXCPU, limit)
signal.signal(signal.SIGTERM, limit)
signal.alarm(60)
runtime_counts, denials = {}, []
original, old_q, old_raw, result, after = None, None, None, None, None
status, error, phase = 'FAILED', None, 'source_binding'
try:
    freeze = json.loads((HERE / 'SOURCE_FREEZE.json').read_bytes())
    protocol_path = HERE / 'PROTOCOL_FROZEN.json'
    require(pin(Path(__file__).read_bytes()) == freeze['wrapper'], 'wrapper_pin')
    require(pin(protocol_path.read_bytes()) == freeze['protocol'], 'protocol_pin')
    q = json.loads(protocol_path.read_bytes())
    exe = Path(sys.executable).resolve()
    require(str(exe) == q['python_executable']['path'] and
            pin(exe.read_bytes()) == {k: q['python_executable'][k] for k in ('bytes', 'sha256')}, 'actual_executable_pin')
    paths = [HERE / 'SOURCE_FREEZE.json', protocol_path]
    for item in q['bound_files']:
        path = Path(item['path'])
        require(not path.is_symlink() and path.resolve() == path and
                pin(path.read_bytes()) == {k: item[k] for k in ('bytes', 'sha256')}, 'bound_file:' + path.name)
        paths.append(path)
    proof = json.loads(Path(q['prior_rank_result']).read_bytes())
    terminal = json.loads(Path(q['prior_rank_terminal']).read_bytes())
    require(proof['status'] == terminal['status'] == 'COMPLETED' and
            proof['decision']['real_joint_rank'] == 504 and proof['decision']['all_504_pivots_nonzero']
            and proof['decision']['minor_determinant_in_that_order_mod_p'] == 2299,
            'prior_exact_rank_result_identity_and_scope')
    source_root = Path(q['original_source_root'])
    require(not (HERE / 'unused_pycache').exists(), 'fresh_no_task_bytecode_cache')
    sys.pycache_prefix = str(HERE / 'unused_pycache')
    sys.path.insert(0, str(source_root / 'source'))
    sys.path.insert(0, str(Path(q['candidate_actual_root']).parent))
    sys.path.insert(0, str(HERE))
    from cloud_numeric_runtime import Runtime, early_deny_network_and_process
    from modular_cloud_binding import admit, recheck
    from trust_region_worker import experiment
    for name, expected in [('cloud_numeric_runtime', source_root / 'source/cloud_numeric_runtime.py'),
                           ('modular_cloud_binding', source_root / 'source/modular_cloud_binding.py'),
                           ('candidate_worker', Path(q['candidate_actual_root']).parent / 'candidate_worker.py'),
                           ('trust_region_worker', HERE / 'trust_region_worker.py')]:
        require(Path(sys.modules[name].__file__).resolve() == expected, 'imported_module_source:' + name)
    denials = early_deny_network_and_process()
    save('START.json', {'schema': 'protected-trust-region-v80-start-v75', 'key': q['key'],
        'pid': os.getpid(), 'protocol': freeze['protocol'], 'wrapper': freeze['wrapper'],
        'limits': {name: list(resource.getrlimit(kind)) for name, kind in [
            ('CPU', resource.RLIMIT_CPU), ('AS', resource.RLIMIT_AS), ('FSIZE', resource.RLIMIT_FSIZE),
            ('NOFILE', resource.RLIMIT_NOFILE), ('CORE', resource.RLIMIT_CORE)]},
        'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.getpriority(os.PRIO_PROCESS, 0),
        'single_scientific_execution_intent': 1, 'HeptaRuntime_cloud_qualification': False})
    phase = 'runtime_before'
    runtime = Runtime(paths, OUTPUT, runtime_counts)
    np = runtime.import_numeric()
    budget()
    save('RUNTIME_BEFORE.json', runtime.freeze_runtime_origins())
    runtime.install_audit()
    phase = 'original_input_binding'
    old_q, old_raw, original, _ = admit(q['original_protocol'], q['original_input_root'], source_root)
    budget()
    phase = 'protected_trust_region_science'
    result = experiment(np, original, save, event, budget, q)
    save('RESULT.json', result)
    phase = 'runtime_after'
    after = runtime.finish()
    save('RUNTIME_AFTER.json', after)
    require(after['ending_passed'] and not denials, 'runtime_finish')
    status = result['status']
except BaseException as exc:
    status = 'UNRESOLVED_RESOURCE_CAP' if isinstance(exc, Unresolved) else 'FAILED'
    error = {'phase': phase, 'type': type(exc).__name__, 'message': str(exc),
             'traceback': traceback.format_exc()[-12000:]}
finally:
    signal.alarm(0)
    try:
        if original is not None:
            recheck(old_q, original, q['original_input_root'], q['original_source_root'])
            require(Path(q['original_protocol']).read_bytes() == old_raw, 'original_protocol_unchanged')
        if 'q' in globals():
            for item in q['bound_files']:
                require(pin(Path(item['path']).read_bytes()) == {k: item[k] for k in ('bytes', 'sha256')},
                        'bound_file_after:' + item['path'])
            require(pin(protocol_path.read_bytes()) == freeze['protocol'], 'new_protocol_unchanged')
        os.fsync(events.fileno())
        events.close()
        event_raw = (OUTPUT / 'OPERATIONS.jsonl').read_bytes()
        require(len(event_raw) == event_bytes, 'event_journal_extent')
        index.append({'name': 'OPERATIONS.jsonl', **pin(event_raw), 'events': event_count})
    except BaseException as exc:
        status = 'FAILED_RETENTION_OR_IDENTITY'
        error = {'type': type(exc).__name__, 'message': str(exc), 'previous': error}
    terminal = {'schema': 'protected-trust-region-v80-terminal-v75', 'status': status, 'error': error,
        'source_CPU_seconds_from_first_imports': time.process_time() - CPU0,
        'source_wall_seconds_from_first_imports': time.monotonic() - WALL0,
        'full_process_rusage_self': list(resource.getrusage(resource.RUSAGE_SELF)),
        'runtime_counts': runtime_counts, 'network_or_process_denials': denials,
        'scientific_result_available': result is not None,
        'runtime_after_available': after is not None,
        'production_mutation': 0, 'new_full_model_forward': 0, 'new_full_model_training': 0,
        'cloud_qualification_claimed': False, 'old_unknown_outcomes_changed': False}
    save('TERMINAL.json', terminal)
    save('OUTPUT_INDEX.json', {'schema': 'protected-trust-region-v80-raw-output-index-v75',
        'records': list(index), 'raw_bytes_before_index': total_bytes + event_bytes,
        'index_includes_itself': False})
    print(json.dumps({'status': status, 'phase': phase,
                      'error_type': None if error is None else error['type']}), flush=True)
raise SystemExit(0 if status in ('COMPLETED_PROTECTED_RESPONSE_DIAGNOSTIC', 'BLOCKED_FIXED_OTHER_BUDGET', 'UNRESOLVED_RESOURCE_CAP') else 2)
