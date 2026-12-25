#!/usr/bin/env python3
"""Post-hoc, data-only audit of the observed constant text output.

No model imports, forward passes, parameter edits, or target-fed inference.
The candidate byte 'p' is chosen AFTER observation and is diagnostic only.
"""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path


def rational(x):
    return Fraction(int(x[0]), int(x[1]))


def pair(x):
    return [str(x.numerator), str(x.denominator)]


def edit_distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        previous, row = row, [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1] + 1, previous[j] + 1,
                           previous[j-1] + (x != y)))
    return row[-1]


def review(originals, targets_path):
    target_bytes = targets_path.read_bytes()
    targets = json.loads(target_bytes)
    by_digest = {}
    for entry in targets.values():
        raw = entry['text'].encode('utf-8')
        assert hashlib.sha256(raw).hexdigest() == entry['sha256']
        by_digest[entry['sha256']] = raw
    root = originals / 'calculation'
    verification_bytes = (root / 'verification.json').read_bytes()
    verification = json.loads(verification_bytes)
    observed = b'p'
    observed_sha = hashlib.sha256(observed).hexdigest()
    arms = {}
    for comparison in verification['comparisons']:
        arm = comparison['arm']
        trees = sorted((root / arm / 'eval_final').glob('tree_*.json'))
        assert len(trees) == 8
        means = []
        digests = Counter()
        leaves_count = 0
        contexts = []
        for path in trees:
            tree = json.loads(path.read_bytes())
            target = by_digest[tree['targets_sha256'][0]]
            expected = Fraction(1) - Fraction(edit_distance(observed, target),
                                             max(1, len(observed), len(target)))
            analytic = Fraction(1, len(target)) if 112 in target else Fraction(0)
            assert expected == analytic
            for payload in tree['payloads']:
                if payload['mode'] == 'text':
                    assert payload['bytes'] == 1
                    assert payload['sha256'] == observed_sha
                    assert payload['decoded_valid'] and payload['structural_complete']
                    assert rational(payload['quality']) == expected
                    digests[payload['sha256']] += 1
            leaf_values = []
            assert len(tree['leaves']) == 73
            for leaf in tree['leaves']:
                payload = tree['payloads'][leaf['payload_ids'][0]]
                assert payload['mode'] == 'text'
                leaf_values.append(rational(payload['quality']))
            assert set(leaf_values) == {expected}
            leaves_count += len(leaf_values)
            means.append(sum(leaf_values, Fraction()) / len(leaf_values))
            contexts.append({'video_id': tree['video_id'],
                             'target_sha256': tree['targets_sha256'][0],
                             'target_bytes': len(target),
                             'constant_quality': pair(expected)})
        mean = sum(means, Fraction()) / len(means)
        recorded = rational(comparison['evaluation_content_after']['quality_means'][0])
        assert mean == recorded
        before = rational(comparison['evaluation_content_before']['quality_means'][0])
        assert before == 0
        representatives = sorted((root / arm / 'representatives').glob('*/text.txt'))
        assert len(representatives) == 8
        for path in representatives:
            assert path.read_bytes() == observed
        arms[arm] = {'contexts': contexts, 'fixed_mu_quality': pair(mean),
                     'fixed_mu_quality_decimal': float(mean),
                     'full_recorded_text_gain_explained_by_constant': True,
                     'text_payload_records': sum(digests.values()),
                     'unique_text_payload_hashes': len(digests),
                     'terminal_paths': leaves_count,
                     'representative_text_files_verified': len(representatives)}
    return {'schema': 'hepta.ndu.constant-text-posthoc-review.v1',
            'experiment_source_commit': '17c28d0dfea78ba8ad9a327ebbb569a525043a19',
            'verification_sha256': hashlib.sha256(verification_bytes).hexdigest(),
            'targets_json_sha256': hashlib.sha256(target_bytes).hexdigest(),
            'target_sha_bindings_verified': len(targets),
            'candidate': {'utf8': 'p', 'hex': '70', 'sha256': observed_sha},
            'comparison_chosen_after_observing_outputs': True,
            'confirmatory_baseline_experiment': False,
            'neural_model_calls': 0, 'training_calls': 0,
            'all_evaluation_text_improvement_equals_input_independent_constant': True,
            'new_population_generalization_claim': False,
            'scope': 'All final evaluation trees and saved representative texts; '
                     'quality equality under the existing byte edit-distance metric.',
            'arms': arms}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--originals', required=True, type=Path)
    parser.add_argument('--targets', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(review(args.originals, args.targets), indent=2,
                     ensure_ascii=False, sort_keys=True))
