"""One isolated, bounded, single-process finite control. No child process."""
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

ENTRY_WALL = time.monotonic_ns()
ENTRY_CPU = time.process_time_ns()
NAMES = ('dyadic_core.py', 'primary_controls.py', 'INPUTS.json',
         'fraction_reference.py', 'reference_assessment.py', 'DRIVER.py',
         'PROTOCOL.json', 'THEORY_ZH.md', 'PRIMARY_SOURCE_COMMITMENT.json',
         'ORACLE_INDEPENDENCE.json')


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=False, allow_nan=False)+'\n').encode('utf-8')


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    if len(sys.argv) != 4 or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise RuntimeError('require python -I -B -S DRIVER.py SOURCE OUT MANIFEST_SHA')
    root = Path(sys.argv[1]).resolve(strict=True)
    out = Path(sys.argv[2]).absolute()
    manifest_sha = sys.argv[3]
    if out.exists() or out.is_symlink() or out == root or root in out.parents:
        raise RuntimeError('new output directory outside source required')
    manifest_raw = (root/'SOURCE_MANIFEST.json').read_bytes()
    if identity(manifest_raw)['sha256'] != manifest_sha:
        raise RuntimeError('manifest mismatch')
    manifest = json.loads(manifest_raw)
    if set(manifest['files']) != set(NAMES):
        raise RuntimeError('manifest roster mismatch')

    def source_check():
        rows = {}
        for name in NAMES:
            path = root/name
            if path.is_symlink() or not path.is_file():
                raise RuntimeError('source link/type rejected: '+name)
            raw = path.read_bytes()
            rows[name] = identity(raw)
            if rows[name] != manifest['files'][name]:
                raise RuntimeError('source bytes changed: '+name)
        if (root/'SOURCE_MANIFEST.json').read_bytes() != manifest_raw:
            raise RuntimeError('manifest changed')
        return rows

    before = source_check()
    protocol = json.loads((root/'PROTOCOL.json').read_bytes())
    out.mkdir(mode=0o700, exist_ok=False)
    retained = {}
    retained_bytes = 0

    def save(name, value, final=False):
        nonlocal retained_bytes
        if '/' in name or not name.endswith('.json') or name in retained:
            raise RuntimeError('invalid/create-only output name')
        raw = encode(value)
        cap = 16777216 if final else 15728640
        if len(raw) > 4194304 or retained_bytes+len(raw) > cap:
            raise RuntimeError('retained output budget')
        fd = os.open(out/name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        directory_fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        if (out/name).read_bytes() != raw:
            raise RuntimeError('saved bytes differ')
        record = identity(raw)
        retained[name] = record
        retained_bytes += len(raw)
        return record

    python = Path(sys.executable).resolve(strict=True)
    python_info = {'path': str(python), 'version': sys.version,
                   **identity(python.read_bytes())}
    blocked_before = signal.pthread_sigmask(signal.SIG_BLOCK, set())
    required = {signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGXCPU, signal.SIGXFSZ}
    save('START.json', {'manifest_sha256': manifest_sha, 'sources': before,
         'protocol': protocol, 'pid': os.getpid(), 'python': python_info,
         'blocked_signals': sorted(map(int, blocked_before)),
         'scope': 'One process; guard begins after finite stdlib/source/START setup; not provider-startup total bound',
         'automatic_retry': False, 'fork_exec_popen_calls': 0})
    result = {'status': 'started', 'primary_entries': 0, 'reference_entries': 0,
              'model_calls': 0, 'owner_calls': 0, 'payment_calls': 0,
              'hia_native_model_calls': 0, 'iid_power_sample_run': False,
              'sources_before': before, 'blocked_api_attempts': []}
    phase = 'setup'
    libc = None

    def stop(number, frame):
        if phase == 'finalizing':
            os._exit(2)
        raise RuntimeError('bounded control interrupted: '+str(number))

    def load(name):
        if name in sys.modules:
            raise RuntimeError('module already loaded: '+name)
        path = root/(name+'.py')
        if path.name not in NAMES:
            raise RuntimeError('undeclared module')
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        if Path(module.__file__).resolve() != path:
            raise RuntimeError('module path mismatch')
        return module

    try:
        if python_info != protocol['provider']['python'] or os.uname().machine != protocol['provider']['machine']:
            raise RuntimeError('frozen interpreter/provider mismatch')
        if sys.platform != 'linux' or blocked_before.intersection(required):
            raise RuntimeError('Linux and unblocked guard signals required')
        for number in required:
            signal.signal(number, stop)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                              ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        if libc.prctl(4, 0, 0, 0, 0) != 0 or libc.prctl(3, 0, 0, 0, 0) != 0:
            raise RuntimeError('non-dumpable guard failed')
        limits = {resource.RLIMIT_CORE: (0, 0), resource.RLIMIT_CPU: (10, 15),
                  resource.RLIMIT_AS: (268435456, 268435456),
                  resource.RLIMIT_FSIZE: (4194304, 4194304)}
        for kind, value in limits.items():
            resource.setrlimit(kind, value)
            if resource.getrlimit(kind) != value:
                raise RuntimeError('resource limit readback')
        allowed_cpu = sorted(os.sched_getaffinity(0))
        if not allowed_cpu:
            raise RuntimeError('no available CPU')
        os.sched_setaffinity(0, {allowed_cpu[0]})
        if os.sched_getaffinity(0) != {allowed_cpu[0]}:
            raise RuntimeError('CPU affinity readback')
        signal.setitimer(signal.ITIMER_REAL, 20)
        result['guard_installed_wall_ns'] = time.monotonic_ns()
        result['nondumpable_at_entry'] = True
        result['affinity'] = [allowed_cpu[0]]

        def api_guard(event, args):
            if event.startswith(('socket.', 'subprocess.', 'os.exec', 'os.spawn',
                                 'os.posix_spawn', 'os.fork')) or event in ('os.system', 'ctypes.dlopen'):
                result['blocked_api_attempts'].append(event)
                raise RuntimeError('forbidden API: '+event)

        sys.addaudithook(api_guard)
        save('GUARD.json', {'nondumpable': True, 'limits': {str(k): list(v) for k, v in limits.items()},
                           'affinity': result['affinity'], 'wall_alarm_seconds': 20,
                           'failure_cleanup_seconds': 2,
                           'api_guard_scope': 'Python audit events only, not an OS network sandbox/audit'})
        inputs = json.loads((root/'INPUTS.json').read_bytes())
        input_memory_identity = identity(encode(inputs))
        load('dyadic_core')
        primary_module = load('primary_controls')
        primary_files = {}

        def primary_save(group):
            name = 'PRIMARY_%02d.json' % (len(primary_files)+1)
            primary_files[name] = save(name, group)

        phase = 'primary'
        result['primary_entries'] += 1
        primary = primary_module.run_primary(inputs, primary_save)
        if len(primary['groups']) != 8 or primary['checks'] != 1157 or primary['status'] != 'passed':
            raise RuntimeError('primary completeness gate')
        if identity(encode(inputs)) != input_memory_identity:
            raise RuntimeError('primary changed frozen inputs')
        result['primary_summary'] = {k: primary[k] for k in primary if k != 'groups'}
        primary_files['PRIMARY_SUMMARY.json'] = save('PRIMARY_SUMMARY.json', result['primary_summary'])
        primary_memory_identity = identity(encode(primary))
        if 'fraction_reference' in sys.modules or 'reference_assessment' in sys.modules:
            raise RuntimeError('reference imported before primary seal')
        result['primary_seal'] = save('PRIMARY_SEAL.json',
            {'files': primary_files, 'source_after_primary': source_check(),
             'reference_imported': False, 'canonical_in_memory_primary': primary_memory_identity})
        # No numerical oracle import or call occurs before every primary group is durable.
        load('fraction_reference')
        assessment = load('reference_assessment')
        reference_files = {}

        def reference_save(group):
            name = 'REFERENCE_%02d.json' % (len(reference_files)+1)
            reference_files[name] = save(name, group)

        phase = 'reference'
        result['reference_entries'] += 1
        reference = assessment.run_reference(inputs, primary['groups'], reference_save)
        stream_group = next(g for g in primary['groups'] if g['name'] == 'finite_initialized_streams')
        consumed = sum(row['consumed'] for row in stream_group['records'])
        counts = reference['counts']
        if (len(reference['groups']) != 7 or counts['expected_rejections'] != 15 or
            counts['normalize_attempts'] != 428+18*consumed or
            counts['normalize_returns'] != 414+18*consumed or
            counts['readout_attempts'] != 337+18*consumed or
            counts['readout_returns'] != 336+18*consumed):
            raise RuntimeError('reference completeness/API count gate')
        result['reference_summary'] = {k: reference[k] for k in reference if k != 'groups'}
        result['reference_summary']['stream_observations_consumed'] = consumed
        save('REFERENCE_SUMMARY.json', result['reference_summary'])
        if identity(encode(primary)) != primary_memory_identity or identity(encode(inputs)) != input_memory_identity:
            raise RuntimeError('reference mutated sealed primary/input')
        result['sources_after'] = source_check()
        if libc.prctl(3, 0, 0, 0, 0) != 0 or any(resource.getrlimit(k) != v for k, v in limits.items()):
            raise RuntimeError('resource/non-dumpable guard changed')
        if os.sched_getaffinity(0) != {allowed_cpu[0]}:
            raise RuntimeError('affinity changed')
        blocked_after = signal.pthread_sigmask(signal.SIG_BLOCK, set())
        if blocked_after.intersection(required):
            raise RuntimeError('guard signal became blocked')
        result['nondumpable_at_exit'] = True
        result['blocked_signals_after'] = sorted(map(int, blocked_after))
        result['status'] = 'passed'
    except BaseException as error:
        result['status'] = 'failed'
        result['failure_phase'] = phase
        result['error'] = {'type': type(error).__name__, 'message': str(error),
                           'traceback': traceback.format_exc()}
        phase = 'finalizing'
        signal.setitimer(signal.ITIMER_REAL, 2)
        save('FAILURE.json', result['error'], final=True)
    phase = 'finalizing'
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result['entry_wall_ns_before_final_receipt'] = time.monotonic_ns()-ENTRY_WALL
    result['entry_cpu_ns_before_final_receipt'] = time.process_time_ns()-ENTRY_CPU
    result['self_usage_before_final_receipt'] = {'user_seconds': usage.ru_utime,
        'system_seconds': usage.ru_stime, 'peak_rss_kib_linux': usage.ru_maxrss}
    result['cost_scope'] = 'Self usage includes process startup; sampled before final receipt/stdout/exit. External tool terminal required.'
    result['retained_before_final'] = dict(retained)
    final_identity = save('FINAL.json', result, final=True)
    print(json.dumps({'status': result['status'], 'out': str(out), 'final': final_identity,
                      'primary_entries': result['primary_entries'],
                      'reference_entries': result['reference_entries']}))
    sys.stdout.flush()
    os._exit(0 if result['status'] == 'passed' else 1)


if __name__ == '__main__':
    main()
