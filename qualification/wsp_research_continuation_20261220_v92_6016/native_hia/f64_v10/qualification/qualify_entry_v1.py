"""Source-pinned, bounded entry; preparation alone does not run this program."""
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import stat
import sys
import time
import traceback


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def frozen(path, expected):
    path = Path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise RuntimeError('one regular source/input required')
    raw = path.read_bytes()
    after = path.lstat()
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    if any(getattr(before, x) != getattr(after, x) for x in fields) or pin(raw) != expected:
        raise RuntimeError('source/input identity changed: ' + str(path))
    return raw


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())


def main():
    started, cpu = time.monotonic(), time.process_time()
    if len(sys.argv) != 3:
        raise SystemExit('SPEC_PATH SPEC_SHA256 required')
    spec_path = Path(sys.argv[1]).resolve(strict=True)
    raw = spec_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise SystemExit('spec SHA differs')
    spec = json.loads(raw)
    if (spec['schema'] != 'hepta.wsp.target012-f64-host-qualification.v1'
            or spec['exact_tests'] != 10 or spec['real_native_calls'] != 0 or spec['model_calls'] != 0):
        raise SystemExit('qualification scope differs')
    executable = Path(sys.executable).resolve(strict=True)
    if str(executable) != spec['python']['path']:
        raise SystemExit('interpreter path differs')
    frozen(executable, {k: spec['python'][k] for k in ('bytes', 'sha256')})
    for item in spec['files']:
        frozen(item['path'], {k: item[k] for k in ('bytes', 'sha256')})
    out = Path(spec['new_output'])
    out.mkdir(mode=0o700, exist_ok=False)
    result = {'schema': spec['schema'], 'completed': False, 'successful': False,
              'spec_sha256': sys.argv[2], 'real_native_calls': 0, 'real_HIA_calls': 0,
              'model_calls': 0, 'training_calls': 0, 'production_changes': 0,
              'python_fixture_backend_only': True}
    save(out / 'START.json', result)
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
        resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)
        def expired(*_args):
            raise TimeoutError('fixed qualification CPU/wall budget')
        signal.signal(signal.SIGXCPU, expired)
        # The preserved whole-transaction cost owner requires its own timers.
        # Do not occupy ITIMER_REAL/ITIMER_PROF with a second inner watchdog.
        # The frozen launcher owns the 30s wall limit; the completion check
        # below enforces the cooperative 27s target before declaring success.
        sys.dont_write_bytecode = True
        sys.pycache_prefix = str(out / '.unused-pycache')
        if Path(sys.pycache_prefix).exists():
            raise RuntimeError('new absent bytecode-cache namespace required')
        namespace = runpy.run_path(spec['test_source'], run_name='f64_host_qualification_definitions')
        observed = namespace['run'](out / 'cases')
        result.update(observed)
        for item in spec['files']:
            frozen(item['path'], {k: item[k] for k in ('bytes', 'sha256')})
        result['source_inputs_unchanged'] = True
        result['completed'] = observed['tests_run'] == 10
        if not (result['completed'] and result['successful']):
            raise RuntimeError('finite qualification did not pass all10 cases')
        if time.monotonic() - started >= 27:
            raise TimeoutError('qualification completion crossed fixed wall budget')
    except BaseException as exc:
        result.update(successful=False, error_type=type(exc).__name__, error=str(exc), traceback=traceback.format_exc())
    finally:
        result.update(CPU_seconds=time.process_time() - cpu, wall_seconds=time.monotonic() - started,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save(out / 'RESULT.json', result)
        print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result['completed'] and result['successful'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
