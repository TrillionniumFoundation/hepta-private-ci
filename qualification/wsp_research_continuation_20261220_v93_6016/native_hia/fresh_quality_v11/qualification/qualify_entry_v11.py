"""One bounded local source qualification; actual science/native calls zero."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import unittest


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def check_sources(root, manifest):
    for relative, identity in manifest['files'].items():
        p = root / relative
        before = p.lstat()
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        raw = p.read_bytes()
        assert len(raw) == identity['bytes'] and sha256(raw).hexdigest() == identity['sha256']
        after = p.lstat()
        assert all(getattr(after, k) == getattr(before, k) for k in
                   ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink'))


def main():
    started = time.monotonic()
    assert len(sys.argv) == 3
    path = Path(sys.argv[1]).resolve()
    raw = path.read_bytes()
    assert len(raw) <= 1048576 and sha256(raw).hexdigest() == sys.argv[2]
    manifest = json.loads(raw)
    assert manifest['schema'] == 'hepta.wsp.fresh-quality-host-qualification.v11'
    root = Path(__file__).resolve().parent
    assert root == path.parent
    output = root / 'qualification_actual_v1'
    assert not output.exists()
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS, 0, 15)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    def expire(*_):
        raise TimeoutError('fixed qualification budget')
    signal.signal(signal.SIGXCPU, expire)
    # The original cost owner owns ITIMER_REAL and ITIMER_PROF. The frozen
    # /usr/bin/timeout carrier supplies 45s hard wall; completion requires 40s.
    sys.dont_write_bytecode = True
    sys.pycache_prefix = str(root / 'uncreated-qualification-pycache')
    assert not Path(sys.pycache_prefix).exists()
    check_sources(root, manifest)
    exe = Path(sys.executable).resolve()
    expected = manifest['python']
    assert str(exe) == expected['path'] and sys.version == expected['version']
    data = exe.read_bytes()
    assert len(data) == expected['bytes'] and sha256(data).hexdigest() == expected['sha256']
    output.mkdir(mode=0o700)
    (output / 'START.json').write_bytes(wire({'source_manifest_sha256': sys.argv[2],
        'science_calls': 0, 'native_calls': 0, 'model_calls': 0, 'tests_planned': 14}) + b'\n')
    report = {'schema': manifest['schema'], 'completed': False, 'passed': False,
              'model_calls': 0, 'Actor_calls': 0, 'PMF_calls': 0, 'HIA_calls': 0,
              'native_calls': 0, 'process_starts': 0, 'fixture_only': True,
              'source_manifest_sha256': sys.argv[2]}
    try:
        sys.path[:0] = [str(root / 'candidate'), str(root)]
        spec = importlib.util.spec_from_file_location('v11_finite_qualification', root / 'qualify_fresh_owner_v11.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.INPUT_ROOT, module.OUTPUT = root / 'qualification_inputs', output
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(module.Qualification)
        assert suite.countTestCases() == 14
        with (output / 'finite_tests.stdout').open('x') as stream:
            result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
        (output / 'ENDPOINT_STORAGE_GATES.json').write_bytes(wire(module.GATES) + b'\n')
        check_sources(root, manifest)
        report.update(completed=True, passed=result.wasSuccessful(), tests=result.testsRun,
                      failures=len(result.failures), errors=len(result.errors),
                      candidate_source_and_inputs_unchanged=True,
                      both_endpoint_storage_gates_passed=all(x['passed'] for x in module.GATES.values()) and len(module.GATES) == 2)
    except BaseException as error:
        report.update(error_type=type(error).__name__, error_message=str(error))
    report.update(CPU_seconds=time.process_time(), wall_seconds=time.monotonic() - started)
    if report['CPU_seconds'] >= 15 or report['wall_seconds'] >= 40:
        report.update(completed=False, passed=False, budget_exceeded=True)
    with (output / 'RESULT.json').open('xb') as stream:
        stream.write(wire(report) + b'\n'); stream.flush(); os.fsync(stream.fileno())
    assert time.process_time() < 15 and time.monotonic() - started < 40
    print(wire(report).decode(), flush=True)
    return 0 if report['completed'] and report['passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
