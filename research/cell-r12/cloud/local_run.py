"""Run the already sealed independent jobs while Runtime transport is unavailable.

No audit is generated here. Original uncertain Colab jobs are never repeated.
Each scientific subprocess has its own immutable payload and output directory.
"""
import concurrent.futures
import datetime
import gzip
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def run(job):
    assert np.__version__ == '2.3.5'
    source = HERE / 'jobs' / pathlib.Path(job['source']).name
    assert hashlib.sha256(source.read_bytes()).hexdigest() == job['source_sha256']
    folder = HERE / 'artifacts' / job['request_id']
    folder.mkdir(parents=True, exist_ok=False)
    before = dict(job, actual_provider='chatgpt-cloud-linux', operator_job_id=None,
                  started_utc=utc(), source_commit=job.get('source_commit', 'c3953a32d58a7582d433c62551e7fa045fde4437'),
                  status='starting', numpy=np.__version__, python=sys.version,
                  fallback_reason='Runtime operator became unreachable; all h read/status calls returned internal errors')
    (folder / 'attempt.json').write_text(json.dumps(before, sort_keys=True, indent=2) + '\n')
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1',
               PYTHONDONTWRITEBYTECODE='1')
    started = time.perf_counter()
    with (folder / 'stdout.txt').open('w') as out, (folder / 'stderr.txt').open('w') as err:
        child = subprocess.Popen([sys.executable, '-B', str(source)], cwd=folder, env=env,
                                 stdout=out, stderr=err)
        before.update(status='running', pid=child.pid)
        (folder / 'attempt.json').write_text(json.dumps(before, sort_keys=True, indent=2) + '\n')
        try:
            code = child.wait(timeout=job['timeout_seconds'])
        except subprocess.TimeoutExpired:
            # This controller owns this child. Termination is recorded as an
            # incomplete paid attempt, not converted to a successful sample.
            child.terminate()
            try:
                code = child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                code = child.wait()
            before['controller_timeout'] = True
    before.update(status='terminated', returncode=code, ended_utc=utc(),
                  elapsed_seconds=time.perf_counter() - started)
    artifact = folder / 'result.json'
    if artifact.is_file():
        raw = artifact.read_bytes()
        parsed = json.loads(raw)
        before.update(artifact_sha256=hashlib.sha256(raw).hexdigest(), artifact_bytes=len(raw),
                      complete=parsed['complete'], execution_id=parsed['execution_id'],
                      actual_numpy=parsed['numpy'])
        (folder / 'result.json.gz').write_bytes(gzip.compress(raw, mtime=0))
    (folder / 'attempt.json').write_text(json.dumps(before, sort_keys=True, indent=2) + '\n')
    return {k: before.get(k) for k in ('request_id', 'status', 'returncode', 'complete',
                                      'elapsed_seconds', 'artifact_sha256', 'execution_id')}


if __name__ == '__main__':
    jobs = json.loads((HERE / 'jobs/manifest.json').read_text())
    # Interleave tasks across independent repetitions; no scientific order changes.
    jobs.sort(key=lambda j: (j['replicate'], j['task']))
    for job in jobs:
        assert job['replicate'] in (1, 2, 3)
        assert not (HERE / 'artifacts' / job['request_id']).exists(), 'inspect existing attempts; do not rerun'
    print(json.dumps({'started_utc': utc(), 'parallel_jobs': 2, 'registered_jobs': len(jobs),
                      'numpy': np.__version__, 'phase': 'selection'}), flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run, job) for job in jobs]
        for future in concurrent.futures.as_completed(futures):
            print(json.dumps(future.result()), flush=True)
