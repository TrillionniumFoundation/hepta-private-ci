"""Deterministic exact synthetic fixtures; no learned or downloaded dataset."""
import itertools
import json
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUPPORT = list(itertools.product((-1, 1), repeat=3))


def feature(name, state):
    a, b, c = state
    return {
        'zero': 0, 'one': 1, 'x1': a, 'x2': b, 'x3': c,
        'xor': a*b, 'sum12': a+b, 'diff12': a-b,
        '2x1': 2*a, '-3x1': -3*a, '2x2': 2*b,
        'near_x1': F(a) + F(a*b, 1000),
    }[name]


def rows(states, names):
    return [[str(F(feature(name, state))) for name in names] for state in states]


def target_value(name, state):
    a, b, _ = state
    return {'x1': F(a), 'mix12': F(a) + F(b, 2), 'xor': F(a*b), 'one': F(1)}[name]


def make(name, parent, candidate, target='x1', train=None, reference=None,
         candidate_evaluation=None, cost='0', margin='0', expected=None):
    train = SUPPORT if train is None else train
    reference = SUPPORT if reference is None else reference
    # The probe rows have a different fixed order to catch accidental row-index assumptions.
    evaluation = list(reversed(SUPPORT))
    answer = {
        'name': name,
        'feature_descriptions': {'parent': parent, 'candidate': candidate,
                                 'candidate_evaluation_override': candidate_evaluation},
        'finite_state_ids': {
            'train': [list(x) for x in train],
            'reference': [list(x) for x in reference],
            'evaluation': [list(x) for x in evaluation],
        },
        'parent_train': rows(train, parent),
        'parent_reference': rows(reference, parent),
        'parent_evaluation': rows(evaluation, parent),
        'candidate_train': rows(train, candidate),
        'candidate_reference': rows(reference, candidate),
        'candidate_evaluation': rows(evaluation, candidate_evaluation or candidate),
        'train_target': [[str(target_value(target, s))] for s in train],
        'evaluation_target': [[str(target_value(target, s))] for s in evaluation],
        'train_weights': [str(F(1, len(train)))] * len(train),
        'reference_weights': [str(F(1, len(reference)))] * len(reference),
        'evaluation_weights': [str(F(1, len(evaluation)))] * len(evaluation),
        'lambda': '1', 'additional_cost': cost, 'minimum_net_gain': margin,
        'expected': expected or {},
    }
    return answer


def fixtures():
    alias = [s for s in SUPPORT if s[0] == s[1]]
    spurious = [s for s in SUPPORT if s[0] == s[2]]
    return [
        make('duplicate_cell', ['x1'], ['x1', 'x1'], expected={
            'decision': 'NO_FUNCTIONAL_EXTENSION', 'raw_parameter_ridge_gain': '5/36',
            'function_ridge_gain': '0', 'matched_parent_parameter_metric': [['1/2']]}),
        make('full_rank_scaled_rotation', ['x1', 'x2'], ['sum12', 'diff12'], 'mix12', expected={
            'decision': 'NO_FUNCTIONAL_EXTENSION', 'raw_parameter_ridge_gain': '25/144',
            'function_ridge_gain': '0', 'matched_parent_parameter_metric': [['1/2', '0'], ['0', '1/2']]}),
        make('rank_deficient_nonisotropic_replication', ['x1', 'x2'],
             ['2x1', '-3x1', 'x2', '2x2', 'sum12'], 'mix12', expected={
                 'decision': 'NO_FUNCTIONAL_EXTENSION', 'raw_parameter_ridge_gain': '39/128',
                 'function_ridge_gain': '0',
                 'matched_parent_parameter_metric': [['6/83', '-1/83'], ['-1/83', '14/83']]}),
        make('zero_coordinate', ['x1'], ['x1', 'zero'], expected={
            'decision': 'NO_FUNCTIONAL_EXTENSION', 'function_ridge_gain': '0'}),
        make('irrelevant_noise_function', ['x1'], ['x1', 'x3'], expected={
            'decision': 'NO_DECLARED_PANEL_GAIN', 'new_function_directions': 1,
            'function_ridge_gain': '0'}),
        make('spurious_training_noise', ['x1'], ['x1', 'x3'], train=spurious, expected={
            'decision': 'NO_DECLARED_PANEL_GAIN', 'new_function_directions': 1,
            'function_ridge_gain': '-11/36'}),
        make('xor_composition', ['one', 'x1', 'x2'], ['one', 'x1', 'x2', 'xor'], 'xor', expected={
            'decision': 'STRUCTURAL_GAIN_ON_DECLARED_PANEL', 'new_function_directions': 1,
            'function_ridge_gain': '3/4'}),
        make('within_candidate_reference_alias', ['x1'], ['x1', 'x2'], train=alias,
             reference=alias, expected={'decision': 'INCONCLUSIVE_REFERENCE_ALIAS'}),
        make('cross_arm_reference_alias', ['x1'], ['x2'], train=alias,
             reference=alias, expected={'decision': 'INCONCLUSIVE_REFERENCE_ALIAS'}),
        make('near_duplicate_useful_direction', ['one', 'x1', 'x2'],
             ['one', 'x1', 'x2', 'near_x1'], 'xor', expected={
                 'decision': 'STRUCTURAL_GAIN_ON_DECLARED_PANEL', 'new_function_directions': 1,
                 'function_ridge_gain': '3/4'}),
        make('xor_cost_exhausts_gain', ['one', 'x1', 'x2'],
             ['one', 'x1', 'x2', 'xor'], 'xor', cost='3/4', expected={
                 'decision': 'NO_DECLARED_PANEL_GAIN', 'function_ridge_gain': '3/4',
                 'function_ridge_net_gain': '0'}),
        make('non_nested_replacement', ['x1'], ['x2'], expected={
            'decision': 'INCONCLUSIVE_NON_NESTED_FUNCTION_SPACE'}),
        make('all_zero_quotient', ['zero'], ['zero', 'zero'], 'one', expected={
            'decision': 'NO_FUNCTIONAL_EXTENSION', 'function_ridge_gain': '0'}),
    ]


if __name__ == '__main__':
    destination = HERE / 'fixtures.json'
    with destination.open('x', encoding='utf-8') as handle:
        json.dump({'schema': 'hepta.function-space-synthetic-fixtures.v1',
                   'support': [list(x) for x in SUPPORT], 'cases': fixtures()}, handle, indent=2)
        handle.write('\n')
    print(destination)
