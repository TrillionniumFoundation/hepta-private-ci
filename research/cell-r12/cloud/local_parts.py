"""Run only the unexecuted rep-0 conditions; never repeat uncertain Colab work."""
import argparse
import concurrent.futures
import json
import re

from local_run import HERE, run, utc


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-commit', required=True)
    args = parser.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', args.source_commit):
        raise ValueError('full published source commit required')
    jobs = json.loads((HERE / 'jobs/remaining-manifest.json').read_text())
    expected = {'fixed_author', 'direct_search', 'fixed_dictionary', 'handwritten',
                'no_perception', 'no_memory', 'no_specialist', 'no_differentiation',
                'no_author', 'no_margin', 'no_learning'}
    assert len(jobs) == 2 and {j['task'] for j in jobs} == {'CartPole-v1', 'MountainCar-v0'}
    for job in jobs:
        assert job['replicate'] == 0 and set(job['conditions']) == expected
        assert len(job['conditions']) == len(expected)
        assert not (HERE / 'artifacts' / job['request_id']).exists(), 'inspect existing attempt first'
        job['source_commit'] = args.source_commit
    print(json.dumps({'started_utc': utc(), 'parallel_jobs': 2,
                      'registered_jobs': 2, 'phase': 'selection',
                      'uncertain_colab_adaptive_jobs_repeated': False}), flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run, job) for job in jobs]
        for future in concurrent.futures.as_completed(futures):
            print(json.dumps(future.result()), flush=True)
