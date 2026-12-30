"""One bounded execution of the reviewed video bundle; retain the original failure."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import time
import traceback


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--admission', type=Path, required=True)
    parser.add_argument('--admission-sha256', required=True)
    args = parser.parse_args()
    stage = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/video_state_actual_rog_v1')
    source = stage / 'source.py'
    freeze = stage / 'SOURCE_FREEZE.json'
    assert sha(source.read_bytes()) == '3b038588a2f5b8d01e2db02c1f10e4b3198281fdb1cc4017460fefc5625a65b0'
    assert sha(freeze.read_bytes()) == 'ce0cba3cdf42bb26d7554bfcfa3454564ec44875ebe9456c4d6f6ebb8c1a88ab'
    assert sha(args.admission.read_bytes()) == args.admission_sha256
    admission = json.loads(args.admission.read_bytes())
    assert admission['decision'] == 'authorized_rog_fallback'
    assert admission['fresh_readiness_observation_sha256']
    for name in ('ROG_RUN_RECEIPT.json', 'process.stdout.log', 'process.stderr.log', 'bundle_receipt.json'):
        assert not (stage / name).exists(), ('existing execution artifact', name)
    assert sys.executable == '/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python'
    os.umask(0o077)
    allowed = sorted(os.sched_getaffinity(0))
    assert len(allowed) >= 2
    os.sched_setaffinity(0, set(allowed[:2]))
    address_space = 2 * 1024 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))
    assert resource.getrlimit(resource.RLIMIT_AS) == (address_space, address_space)
    os.environ.update(OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2',
        NUMEXPR_NUM_THREADS='2', PYTHONDONTWRITEBYTECODE='1',
        HEPTA_PRIVATE_INPUT_ROOT='/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/davis-rgb32-subset-20261229-v1')
    os.chdir(stage)
    started = time.monotonic()
    error = None
    code = 1
    with (stage / 'process.stdout.log').open('x') as out, (stage / 'process.stderr.log').open('x') as err:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                runpy.run_path(str(source), run_name='__main__')
                code = 0
            except SystemExit as exc:
                code = 0 if exc.code is None else int(exc.code)
            except BaseException as exc:
                error = {'type': type(exc).__name__, 'message': str(exc)}
                traceback.print_exc()
    receipt = {
        'schema': 'hepta.video-rog-supervisor.v1', 'exit_code': code,
        'elapsed_seconds': time.monotonic() - started, 'error': error,
        'python_executable': sys.executable, 'source_py_sha256': sha(source.read_bytes()),
        'source_freeze_sha256': sha(freeze.read_bytes()),
        'supervisor_sha256': sha(Path(__file__).read_bytes()),
        'admission_path': str(args.admission), 'admission_sha256': args.admission_sha256,
        'resource_limits': {'address_space_soft_hard_bytes': list(resource.getrlimit(resource.RLIMIT_AS)),
            'cpu_affinity': sorted(os.sched_getaffinity(0)), 'requested_cgroup_memory_max_bytes': address_space,
            'requested_cgroup_cpu_quota_percent': 200, 'requested_outer_timeout_seconds': 600,
            'bundle_shared_scientific_timeout_seconds': 240},
        'logs': {}, 'original_artifacts_retained': True, 'scientific_reruns': 0}
    for name in ('process.stdout.log', 'process.stderr.log'):
        b = (stage / name).read_bytes()
        receipt['logs'][name] = {'bytes': len(b), 'sha256': sha(b)}
    bundle = stage / 'bundle_receipt.json'
    if bundle.is_file():
        b = bundle.read_bytes()
        receipt['bundle_receipt'] = {'bytes': len(b), 'sha256': sha(b)}
        receipt['execution_passed'] = json.loads(b).get('execution_passed') is True
    (stage / 'ROG_RUN_RECEIPT.json').write_text(json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + '\n')
    print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
