import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import unittest

START_WALL, START_CPU = time.monotonic(), time.process_time()


def expired(signum, frame):
    raise TimeoutError('fixed functional verification wall budget')


def bounded(which, soft, hard):
    old_soft, old_hard = resource.getrlimit(which)
    hard = hard if old_hard == resource.RLIM_INFINITY else min(hard, old_hard)
    soft = min(soft, hard) if old_soft == resource.RLIM_INFINITY else min(soft, old_soft, hard)
    resource.setrlimit(which, (soft, hard))


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


def main():
    signal.signal(signal.SIGALRM, expired)
    signal.alarm(40)
    bounded(resource.RLIMIT_CPU, 20, 21)
    bounded(resource.RLIMIT_AS, 1024 ** 3, 1024 ** 3)
    bounded(resource.RLIMIT_FSIZE, 1024 ** 2, 1024 ** 2)
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    input_bytes = Path(args.input).read_bytes()
    spec = json.loads(input_bytes)
    assert spec['schema'] == 'hepta.ndu.shared-parameter-bridge.functional-input.v1'
    assert (importlib.util.find_spec('torch') is not None) == spec['torch_present_at_freeze']
    assert all(os.environ.get(name) == '1' for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'))
    for row in spec['sources']:
        path = base / row['path']
        assert not path.is_symlink() and identity(path.read_bytes()) == {key: row[key] for key in ('bytes', 'sha256', 'git_blob')}
    out = base / 'actual_one'
    out.mkdir(exist_ok=False)
    sys.path.insert(0, str(base))
    import test_neural_ndu_bridge as cases
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(cases))
    log = stream.getvalue()
    (out / 'TEST_LOG.txt').write_text(log)
    record = {
        'schema': 'hepta.ndu.shared-parameter-bridge.functional-result.v1',
        'input': identity(input_bytes), 'sources': spec['sources'],
        'tests_run': result.testsRun, 'passed': result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped),
        'failures': [(str(test), trace) for test, trace in result.failures],
        'errors': [(str(test), trace) for test, trace in result.errors],
        'skipped': [(str(test), reason) for test, reason in result.skipped],
        'successful_available_checks': result.wasSuccessful(),
        'torch_installed': importlib.util.find_spec('torch') is not None,
        'torch_execution_complete': importlib.util.find_spec('torch') is not None and result.wasSuccessful() and not result.skipped,
        'metrics': cases.METRICS,
        'actual_media_model_trained': False, 'native_hia_executed': False,
        'cpu_seconds': time.process_time() - START_CPU, 'wall_seconds': time.monotonic() - START_WALL,
    }
    for row in spec['sources']:
        assert identity((base / row['path']).read_bytes()) == {key: row[key] for key in ('bytes', 'sha256', 'git_blob')}
    encoded = (json.dumps(record, indent=2) + '\n').encode()
    (out / 'RESULT.json').write_bytes(encoded)
    signal.alarm(0)
    print(json.dumps({'result': identity(encoded), 'tests_run': record['tests_run'], 'passed': record['passed'],
                      'skipped': record['skipped'], 'successful_available_checks': result.wasSuccessful()}))
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
