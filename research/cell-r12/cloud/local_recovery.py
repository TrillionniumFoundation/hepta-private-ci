"""Prospectively selected pure-simulation primary, with old cloud costs retained."""
import argparse
import concurrent.futures
import hashlib
import json
import re

from local_run import HERE, run, utc


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-commit', required=True)
    args = parser.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', args.source_commit):
        raise ValueError('full published amendment commit required')
    scientific = HERE.parent / 'plasticity'
    for name, expected in json.loads((scientific / 'MANIFEST.json').read_text()).items():
        assert hashlib.sha256((scientific / name).read_bytes()).hexdigest() == expected
    # This controller has no path for constructing audit randomization.
    assert not (HERE / 'audit-plans').exists(), 'primary recovery must precede formal audit plans'
    jobs = json.loads((HERE / 'jobs/recovery-manifest.json').read_text())
    assert len(jobs) == 2 and {j['task'] for j in jobs} == {'CartPole-v1', 'MountainCar-v0'}
    for job in jobs:
        assert job['replicate'] == 0 and job['conditions'] == ['adaptive']
        assert not (HERE / 'artifacts' / job['request_id']).exists(), 'inspect this physical attempt; never overwrite'
        job['source_commit'] = args.source_commit
    print(json.dumps({'started_utc': utc(), 'phase': 'selection', 'primary_rule_commit': args.source_commit,
                      'original_colab_jobs': 'unmodified, unresolved, fully retained in physical cost bounds',
                      'audit_randomization_created': False}), flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run, job) for job in jobs]
        for future in concurrent.futures.as_completed(futures):
            print(json.dumps(future.result()), flush=True)
