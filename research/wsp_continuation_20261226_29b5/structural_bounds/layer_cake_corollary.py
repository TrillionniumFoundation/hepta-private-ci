"""Integrate an already simultaneous finite tail envelope; no new error budget."""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import argparse
import hashlib
import json
import time

SOURCE_SHA = 'a819d3b0eefc1cfaf9496e11777174bbab5220608b486216cc7591275a3accdc'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def run(source, output):
    cpu, wall = time.process_time(), time.monotonic()
    raw = source.read_bytes()
    assert pin(raw)['sha256'] == SOURCE_SHA
    parent = json.loads(raw)
    assert parent['passed'] and len(parent['all_computed_bounds']) == 84
    groups = defaultdict(list)
    for row in parent['all_computed_bounds']:
        groups[row['candidate'], row['cohort']].append(row)
    results = []
    for (candidate, cohort), rows in sorted(groups.items()):
        rows.sort(key=lambda r: r['j'])
        assert [r['j'] for r in rows] == list(range(21))
        previous, bound = F(), F()
        extremal_atoms, intervals = [], []
        for index, row in enumerate(rows):
            threshold = F(row['threshold'])
            lower = max(previous, F(row['event_probability_lower']))
            next_threshold = F(rows[index + 1]['threshold']) if index + 1 < len(rows) else F()
            assert 0 <= previous <= lower <= 1 and threshold > next_threshold
            mass = lower - previous
            if mass:
                extremal_atoms.append((threshold, mass))
            contribution = (threshold - next_threshold) * lower
            intervals.append({'upper': str(threshold), 'lower': str(next_threshold),
                              'tail_probability_lower': str(lower), 'mean_contribution': str(contribution)})
            bound += contribution
            previous = lower
        extremal_atoms.append((F(), 1 - previous))
        assert sum((p for x, p in extremal_atoms), F()) == 1
        assert sum((x * p for x, p in extremal_atoms), F()) == bound
        for row in rows:
            assert sum((p for x, p in extremal_atoms if x >= F(row['threshold'])), F()) >= F(row['event_probability_lower'])
        single = max(F(r['expected_task_calls_saved_lower']) for r in rows)
        assert bound >= single
        results.append({'candidate': candidate, 'cohort': cohort, 'parent': 'e6',
                        'integrated_calls_saved_lower': str(bound), 'J_proxy_improvement_lower': str(bound / 100),
                        'best_single_threshold_lower': str(single), 'ratio_to_single_threshold': str(bound / single),
                        'calls_lower_display': float(bound), 'J_lower_display': float(bound / 100),
                        'intervals': intervals,
                        'sharp_finite_envelope_witness': [{'value': str(x), 'probability': str(p)} for x, p in extremal_atoms],
                        'sharpness_scope': 'minimum nonnegative-law mean subject only to these 21 tail lower constraints'})
    pooled = []
    for candidate in ('fosd_direct', 'fosd_adam'):
        selected = [r for r in results if r['candidate'] == candidate]
        assert len(selected) == 2
        bound = sum((F(r['integrated_calls_saved_lower']) for r in selected), F()) / 2
        single = sum((F(r['best_single_threshold_lower']) for r in selected), F()) / 2
        pooled.append({'candidate': candidate, 'cohort': 'pooled', 'parent': 'e6',
                       'model_mean_improvement_lower': '0', 'model_CVaR_reduction_lower': '0',
                       'integrated_calls_saved_lower': str(bound), 'J_proxy_improvement_lower': str(bound / 100),
                       'calls_lower_display': float(bound), 'J_lower_display': float(bound / 100),
                       'ratio_to_previous_pooled_lower': str(bound / single)})
    report = {'schema': 'hepta.wsp.model-structural-layer-cake-corollary.v1', 'passed': True,
              'parent_analysis': pin(raw), 'source': pin(Path(__file__).read_bytes()),
              'cohort_bounds': results, 'pooled_bounds': pooled,
              'same_simultaneous_event_as_parent_analysis': True,
              'additional_failure_budget': '0',
              'combined_four_analysis_error_upper': parent['combined_four_analysis_error_upper'],
              'combined_error_upper_display': parent['combined_error_upper_display'],
              'posthoc_analysis': True, 'not_preregistered': True,
              'new_model_calls': 0, 'new_PMF_calls': 0, 'new_worlds': 0, 'model_updates': 0,
              'all_world_guard_theorem_required': True, 'all_world_implementation_proof_completed': False,
              'within_cohort_iid_world_draws_required': True,
              'cohort_independence_required_for_pooling': False,
              'scope': 'conditional own-model law; task-decision J proxy excluding auxiliary compute',
              'external_population_validity_verified': False, 'deployment_eligible': False,
              'original_42_gates_revised': False,
              'assumptions': parent['assumptions'],
              'CPU_seconds': time.process_time() - cpu, 'wall_seconds': time.monotonic() - wall}
    encoded = (json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    assert not output.exists()
    output.write_bytes(encoded)
    print(json.dumps({'pooled': pooled, 'result': pin(encoded), 'CPU_seconds': report['CPU_seconds']}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    run(a.source, a.output)
