"""Read-only digest checks plus an independent full-joint enumeration of existing observations."""

from collections import defaultdict
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import time


BASE = Path(__file__).resolve().parent


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def fraction(item):
    return Fraction(int(item['numerator']), int(item['denominator']))


def check():
    started = time.perf_counter()
    freeze = read(BASE / 'ANALYSIS_FREEZE.json')
    for item in freeze['files']:
        need(sha(BASE / item['path']) == item['sha256'], 'frozen source/input digest')
    run = BASE / 'run_1'
    result = read(run / 'RESULT.json')
    need(result['analysis_freeze_sha256'] == sha(BASE / 'ANALYSIS_FREEZE.json'), 'freeze binding')
    need(result['source_sha256'] == sha(BASE / 'analyze_existing.py'), 'analysis source binding')
    for item in result['outputs']:
        need(sha(run / item['name']) == item['sha256'], 'result output digest')
    posterior, observations = read(run / 'POSTERIOR.json'), read(run / 'OBSERVATIONS.json')
    need(posterior['observations_sha256'] == sha(run / 'OBSERVATIONS.json'), 'observation binding')
    need(not posterior['targets_consumed'] and not observations['target_fields_included'], 'information-boundary label')
    for observation in observations['episodes']:
        need(set(observation) == {'episode', 'events', 'prefix_length', 'query_address', 'observed_writes'},
             'observation schema may not contain target/hidden kind')
        for event in observation['observed_writes']:
            need(set(event) == {'event_index', 'address', 'payload_q12'}, 'observed event schema')
    enumerated = 0
    for observation, claimed in zip(observations['episodes'], posterior['episodes']):
        events = [e for e in observation['observed_writes'] if e['event_index'] < 64]
        m = len(events)
        joint, normalizer, admissible = defaultdict(Fraction), Fraction(0), 0
        # Alternate enumeration: all binary class assignments, retaining all
        # uncancelled subset/count/marker/address factors of the reference law.
        for assignment in itertools.product((0, 1), repeat=m):
            enumerated += 1
            n = sum(assignment)
            if not 4 <= n <= 8:
                continue
            chosen = [event for bit, event in zip(assignment, events) if bit]
            if chosen[0]['address'] == chosen[1]['address']:
                continue
            likelihood = (Fraction(1, 5) / math.comb(64, n)
                          * Fraction(1, 500) ** (m - n)
                          * Fraction(499, 500) ** (64 - m)
                          * Fraction(1, 2) ** (m - 1))
            selected = [e for e in chosen if e['address'] == observation['query_address']]
            joint[selected[-1]['payload_q12']] += likelihood
            normalizer += likelihood
            admissible += 1
        need(admissible == claimed['admissible_subsets'], 'compatible subset count')
        actual = {target: mass / normalizer for target, mass in joint.items()}
        expected = {row['payload_q12']: fraction(row['probability']) for row in claimed['query_target_pmf_q12']}
        need(actual == expected, 'full-joint posterior differs from cancelled formula')
        mean = sum((p * target for target, p in actual.items()), Fraction(0))
        risk = sum((p * (target - mean) ** 2 for target, p in actual.items()), Fraction(0)) / 4096 ** 2
        need(mean == fraction(claimed['query_posterior_mean_q12']), 'posterior query mean')
        need(risk == fraction(claimed['query_bayes_mse_normalized']), 'conditional query risk')
    # Closed-form check of the five-marker episode: four n=4 assignments have
    # relative mass 3/125 each, while the single n=5 assignment has mass 1.
    e1 = posterior['episodes'][1]
    need(e1['admissible_subsets_by_n'] == {'4': 4, '5': 1}, 'episode-1 closed-form scope')
    need({e['payload_q12']: fraction(e['probability']) for e in e1['query_target_pmf_q12']}
         == {-1121: Fraction(134, 137), 1068: Fraction(3, 137)}, 'episode-1 exact hand reduction')
    scores = read(run / 'SCORE.json')
    need(scores['posterior_sha256_before_scoring'] == sha(run / 'POSTERIOR.json'), 'prediction-before-score digest')
    receipt = read(BASE / 'RUN_RECEIPT.json')
    need(receipt['returncode'] == 0 and receipt['stderr_bytes'] == 0, 'analysis process success')
    need(receipt['stdout_sha256'] == sha(BASE / 'run_1.stdout.json'), 'stdout digest')
    need(receipt['stderr_sha256'] == sha(BASE / 'run_1.stderr.txt'), 'stderr digest')
    if '--check-manifest' in sys.argv:
        manifest = read(BASE / 'PUBLIC_FILES.json')
        repo = BASE.parents[2]
        for item in manifest['files']:
            path = repo / item['path']
            need(path.stat().st_size == item['bytes'] <= 512000, 'manifest size')
            need(sha(path) == item['sha256'], 'manifest digest')
    return {'schema': 'hepta.write-identifiability.readonly-verification.v1', 'ok': True,
            'source_sha256': sha(__file__), 'posterior_sha256': sha(run / 'POSTERIOR.json'),
            'independent_binary_assignments_enumerated': enumerated,
            'closed_form_episode_1_checked': True,
            'new_training_steps': 0, 'new_test_samples': 0, 'new_native_calls': 0,
            'elapsed_seconds': time.perf_counter() - started,
            'scope': 'Exact arithmetic under the same declared reference population law; no theorem-prover or new experiment.'}


if __name__ == '__main__':
    print(json.dumps(check(), sort_keys=True))
