"""Exact finite counterexamples, never sampled model benchmarks or real causal observations."""

import argparse
import copy
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import itertools
import json
from math import comb
from pathlib import Path
import platform
import resource
import sys
import time

from admission import (ARMS, CONTRASTS, contrast_bounds, contrast_value, evaluate_family,
                       fixed_lcb, log_bounds, measured_utility, need, radius, utility_bounds, wire)


BASE = Path(__file__).resolve().parent
DELTA = F(1, 20)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def scalar_contrasts(values):
    return {name: wire(contrast_value(coefficients, values)) for name, coefficients in CONTRASTS.items()}


def exact_binomial_gate(amplitude, count, assumed_width, delta):
    cutoff = radius(assumed_width, count, delta)
    total, accepted = 1 << count, 0
    rows = []
    for positives in range(count + 1):
        mean = amplitude * F(2 * positives - count, count)
        take = mean > cutoff
        ways = comb(count, positives)
        accepted += ways * take
        rows.append({'positive_blocks': positives, 'mean': wire(mean),
                     'multiplicity': ways, 'accept': take})
    return {'radius': wire(cutoff), 'accepted_sequences': accepted, 'all_sequences': total,
            'false_accept_probability': wire(F(accepted, total)), 'rows': rows}


def factorial_examples():
    beneficial = [F(1, 4), F(1, 2), F(1, 2), F(3, 4)]
    harmful = [F(1, 4), F(0), F(1), F(3, 4)]
    interaction_harmful = [F(3, 4), F(1, 4), F(3, 4), F(1, 2)]
    need(beneficial[0] == harmful[0] and beneficial[3] == harmful[3], 'same diagonal')
    need(all(contrast_value(CONTRASTS[name], beneficial) > 0 > contrast_value(CONTRASTS[name], harmful)
             for name in ('improver_at_parent0', 'improver_at_parent1')), 'opposite causal simple effects')
    need(contrast_value(CONTRASTS['interaction'], interaction_harmful) > 0, 'positive interaction')
    need(all(contrast_value(CONTRASTS[name], interaction_harmful) < 0
             for name in ('improver_at_parent0', 'improver_at_parent1')), 'both effects harmful')
    records = []
    for name, values in [('beneficial', beneficial), ('harmful_same_diagonal', harmful),
                         ('positive_interaction_both_harmful', interaction_harmful)]:
        records.append({'case': name, 'arm_order': list(ARMS), 'utilities': [wire(x) for x in values],
                        'contrasts': scalar_contrasts(values)})
    ranges = []
    for name, coefficients in CONTRASTS.items():
        corners = [contrast_value(coefficients, point) for point in itertools.product((F(0), F(1)), repeat=4)]
        support = contrast_bounds(coefficients, [(F(0), F(1))] * 4)
        need(support == (min(corners), max(corners)), 'linear contrast corner bounds')
        ranges.append({'name': name, 'support': [wire(x) for x in support], 'corner_checks': len(corners)})
    return {'worlds': records, 'linear_ranges': ranges, 'corner_checks': 96}


def interaction_range_example():
    wrong = exact_binomial_gate(F(2), 8, F(2), DELTA)
    correct = exact_binomial_gate(F(2), 8, F(4), DELTA)
    need(wrong['accepted_sequences'] == 37 and correct['accepted_sequences'] == 1, 'known exact binomial counts')
    need(F(37, 256) > DELTA and F(1, 256) <= DELTA, 'wrong versus correct error control')
    caught = False
    try:
        fixed_lcb([F(2)] * 8, (F(-1), F(1)), DELTA, 8)
    except ValueError:
        caught = True
    need(caught, 'range violation must reject')
    return {'scope': 'Existing theorem is correct on [-1,1]; this counterexample violates that premise by using a raw factorial interaction.',
            'iid_block_law': [{'probability': '1/2', 'arms_00_01_10_11': [1, 0, 0, 1]},
                             {'probability': '1/2', 'arms_00_01_10_11': [0, 1, 1, 0]}],
            'mean_interaction': '0', 'allocated_delta': '1/20',
            'incorrect_width_two': wrong, 'correct_width_four': correct,
            'implementation_rejects_incorrect_declared_range': caught}


def dependent_cluster_example():
    incorrect, correct = radius(F(2), 64, DELTA), radius(F(2), 1, DELTA)
    need(incorrect < 1 < correct, 'cluster example cutoff ordering')
    return {'law': 'One fair sign X; all 64 measurements equal X. There is one independent cluster.',
            'incorrect_64_unit_radius': wire(incorrect), 'correct_one_cluster_radius': wire(correct),
            'incorrect_false_accept_probability': wire(F(1, 2)),
            'correct_false_accept_probability': wire(F(0)),
            'meaning': 'Many questions for one stochastic offspring do not repeat the improver randomness.'}


def reused_data_example():
    population, inspected = 1024, 64
    cutoff = radius(F(2), inspected, DELTA)
    need(cutoff < F(1, 2), 'memorizer empirical improvement crosses naive cutoff')
    upper_true_gain = F(inspected, population) - F(1, 2)
    need(upper_true_gain == -F(7, 16), 'finite population gain bound')
    return {'population': population, 'final_points_inspected': inspected,
            'construction': 'After seeing final point IDs, candidate rewards one on that seen set and zero elsewhere; parent reward is always 1/2.',
            'observed_gain_for_every_possible_final_sample': wire(F(1, 2)),
            'future_uniform_gain_upper_bound': wire(upper_true_gain),
            'naively_applied_radius': wire(cutoff), 'false_accept_probability': wire(F(1)),
            'proof': 'Every inspected point is memorized; the seen set has at most 64 of 1024 points, even with duplicates.',
            'not_claimed': 'This does not invalidate a separately established uniform confidence event over a whole predeclared policy class.'}


def multiple_candidate_example():
    count = 20
    one = exact_binomial_gate(F(1), 8, F(2), DELTA)
    corrected = exact_binomial_gate(F(1), 8, F(2), DELTA / count)
    need(one['accepted_sequences'] == 1 and corrected['accepted_sequences'] == 0, 'candidate family counts')
    family_error = 1 - (1 - F(1, 256)) ** count
    need(family_error > DELTA, 'uncorrected family exceeds global budget')
    telescoping = sum((DELTA / (k * (k + 1)) for k in range(1, 101)), F(0))
    need(telescoping == DELTA * F(100, 101) < DELTA, 'candidate-index spending sum')
    return {'predeclared_independent_candidates': count, 'blocks_per_candidate': 8,
            'individual_false_accept_probability': wire(F(1, 256)),
            'reusing_delta_family_false_accept_probability': wire(family_error),
            'divided_delta_family_false_accept_probability': wire(F(0)),
            'first_100_alpha_spend_sum': wire(telescoping),
            'status': 'Necessity check of a condition already stated correctly in the existing report.'}


def drift_and_finite_pool():
    p_mean, q_mean, tv = F(1), F(-1), F(1)
    need(abs(p_mean - q_mean) == 2 * tv, 'tight total variation example')
    split, covariance = F(0), F(0)
    split_rows = []
    for observed_b in (-1, 1):
        selected = int(observed_b > 0)
        held_out = -observed_b
        split += F(selected * held_out, 2)
        covariance += F(selected * observed_b, 2)
        split_rows.append({'B_difference': observed_b, 'C_difference': held_out, 'selected': selected})
    fresh = sum((F(int(b > 0) * c, 4) for b, c in itertools.product((-1, 1), repeat=2)), F(0))
    need(split == -F(1, 2) and covariance == F(1, 2) and fresh == 0, 'finite-pool versus independent future')
    return {'distribution_drift': {'difference_on_two_tasks': [1, -1], 'source_law': ['1', '0'],
            'future_law': ['0', '1'], 'source_mean': wire(p_mean), 'future_mean': wire(q_mean),
            'TV': wire(tv), 'exact_shift': wire(2 * tv), 'known_TV_correction': 'LCB_future >= LCB_source - contrast_width * TV'},
            'finite_pool_REG129_scope': {'population_differences': [-1, 1], 'B_size': 1, 'C_size': 1,
            'rows': split_rows, 'expected_selected_C_gain': wire(split), 'covariance': wire(covariance),
            'fresh_independent_C_expected_selected_gain': wire(fresh),
            'not_a_rerun': 'This two-atom proof example is distinct from the already-seen 6720-record REG129 diagnosis.'}}


def predictable_example():
    nodes = 0
    for length in range(8):
        for history in itertools.product((-1, 1), repeat=length):
            amplitude = F(1) if sum(history) >= 0 else F(1, 2)
            children = (-amplitude, amplitude)
            need(sum(children) / 2 == 0 and all(-1 <= value <= 1 for value in children), 'conditional bounded mean')
            nodes += 1
    need(nodes == 255, 'binary history tree nodes')
    return {'checked_prefix_nodes': nodes,
            'law': 'Independent fair innovations; amplitude is 1 or 1/2 according to the preceding sign history.',
            'conditional_means': 'zero at all nodes', 'not_iid': True,
            'scope': 'A bounded predictable conditional-mean theorem can cover this law; it does not identify an arbitrary future task law.'}


def fixture_request():
    request = {'schema': 'hepta.improver-factorial.fixed-family.v1',
        'alpha': '1/20', 'candidate_test_index': 1, 'fixed_blocks': 2,
        'estimand_scope': 'improver_episodes',
        'assumptions': {'sampling': 'fresh_conditionally_iid_clusters',
                        'all_arms_frozen_before_final_feedback': True,
                        'isolated_forks_without_cross_arm_state': True,
                        'declared_cost_scope_complete': True},
        'parent_ids': ['synthetic-parent0', 'synthetic-parent1'],
        'improver_ids': ['synthetic-improver0', 'synthetic-improver1'],
        'training_budget_id': 'synthetic-budget', 'evaluation_law_id': 'synthetic-law',
        'previously_used_final_batches': [],
        'contrasts': {'interaction': {'alpha_weight': '1', 'minimum_effect': '0'}},
        'utility_spec': {'quality_lower': '0', 'quality_upper': '1',
                         'costs': {'declared_cost': {'weight': '1', 'cap': '1'}}},
        'blocks': []}
    for block_id in range(2):
        block = {'id': 'synthetic-block-' + str(block_id), 'training_data_id': 'synthetic-train-' + str(block_id),
                 'evaluation_batch_id': 'synthetic-final-' + str(block_id),
                 'evaluation_law_id': 'synthetic-law', 'training_budget_id': 'synthetic-budget', 'arms': {}}
        for arm in ARMS:
            block['arms'][arm] = {'parent_id': request['parent_ids'][int(arm[0])],
                'improver_id': request['improver_ids'][int(arm[1])],
                'training_data_id': block['training_data_id'],
                'improvement_run_id': 'synthetic-run-' + str(block_id) + '-' + arm,
                'child_frozen_id': 'synthetic-child-' + str(block_id) + '-' + arm,
                'quality': '1/2', 'costs': {'declared_cost': {'status': 'measured', 'value': '1/4'}}}
        request['blocks'].append(block)
    return request


def admission_guards():
    base = fixture_request()
    result = evaluate_family(base)
    support = result['contrasts']['interaction']['support']
    need([F(int(x['numerator']), int(x['denominator'])) for x in support] == [F(-4), F(4)],
         'Costs widen utility to [-1,1] and interaction to [-4,4].')
    cases = []
    def reject(name, mutate):
        changed = copy.deepcopy(base)
        mutate(changed)
        try:
            evaluate_family(changed)
        except ValueError as error:
            cases.append({'case': name, 'rejected': True, 'error': str(error)})
        else:
            raise ValueError('Accepted invalid fixture: ' + name)
    reject('unknown_cost', lambda x: x['blocks'][0]['arms']['00']['costs']['declared_cost'].update(status='unknown'))
    reject('cost_above_cap', lambda x: x['blocks'][0]['arms']['00']['costs']['declared_cost'].update(value='2'))
    reject('parent_identity_changed', lambda x: x['blocks'][0]['arms']['00'].update(parent_id='different'))
    reject('training_data_changed', lambda x: x['blocks'][0]['arms']['00'].update(training_data_id='different'))
    reject('missing_factorial_arm', lambda x: x['blocks'][0]['arms'].pop('11'))
    reject('final_batch_reused', lambda x: x['previously_used_final_batches'].append('synthetic-final-0'))
    reject('changed_target_law', lambda x: x['blocks'][0].update(evaluation_law_id='different'))
    reject('different_budget', lambda x: x['blocks'][0].update(training_budget_id='different'))
    reject('repeated_improver_run', lambda x: x['blocks'][1]['arms']['00'].update(improvement_run_id='synthetic-run-0-00'))
    reject('reused_run_from_other_arm', lambda x: x['blocks'][1]['arms']['00'].update(improvement_run_id='synthetic-run-0-01'))
    reject('one_run_used_for_two_arms', lambda x: x['blocks'][0]['arms']['01'].update(improvement_run_id='synthetic-run-0-00'))
    reject('fixed_n_changed', lambda x: x.update(fixed_blocks=3))
    repeat = copy.deepcopy(base)
    repeat['estimand_scope'] = 'fixed_offspring_tasks'
    repeat['blocks'][1]['training_data_id'] = repeat['blocks'][0]['training_data_id']
    repeat['blocks'][1]['arms'] = copy.deepcopy(repeat['blocks'][0]['arms'])
    allowed = evaluate_family(repeat)
    need(allowed['estimand_scope'] == 'fixed_offspring_tasks' and not allowed['rsi_established'], 'narrow estimand preserved')
    return {'fixture_status': 'Deliberately synthetic schema cases; no real owner, provenance, measurements or model outcomes are asserted.',
            'valid_fixture_result': result, 'negative_cases': cases,
            'reused_offspring_allowed_only_as_narrower_declared_scope': allowed['estimand_scope']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    freeze = json.loads((BASE / 'SOURCE_FREEZE.json').read_text())
    for item in freeze['files']:
        need(sha(BASE / item['path']) == item['sha256'], 'frozen source identity ' + item['path'])
    args.output.mkdir(parents=True, exist_ok=False)
    cases = {'factorial_identifiability': factorial_examples(),
             'interaction_range': interaction_range_example(),
             'cluster_pseudoreplication': dependent_cluster_example(),
             'adaptive_final_data_reuse': reused_data_example(),
             'multiple_candidates': multiple_candidate_example(),
             'distribution_and_pool': drift_and_finite_pool(),
             'predictable_conditional_means': predictable_example(),
             'admission_contract_guards': admission_guards()}
    write(args.output / 'FINITE_CASES.json', cases)
    result = {'schema': 'hepta.improver-identifiability.actual-mathematical-check.v1',
              'ok': True, 'source_freeze_sha256': sha(BASE / 'SOURCE_FREEZE.json'),
              'source_sha256': sha(__file__), 'admission_sha256': sha(BASE / 'admission.py'),
              'cases_sha256': sha(args.output / 'FINITE_CASES.json'),
              'case_families': len(cases), 'linear_corner_checks': 96,
              'conditional_mean_nodes': 255, 'negative_schema_cases': 12,
              'actual_utc': datetime.now(timezone.utc).isoformat(),
              'python': sys.version, 'platform': platform.platform(),
              'elapsed_seconds': time.perf_counter() - started, 'cpu_seconds': time.process_time() - cpu,
              'peak_rss_kib_on_linux': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'rng_calls': 0, 'model_calls': 0, 'training_steps': 0, 'native_calls': 0,
              'new_scientific_task_samples': 0,
              'scope': 'Exact finite constructions and deterministic algebra checks; not a performance benchmark, formal theorem-prover run or RSI experiment.'}
    write(args.output / 'RESULT.json', result)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
