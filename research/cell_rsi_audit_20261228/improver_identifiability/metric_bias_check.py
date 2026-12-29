"""Exact post-entry-review two-atom metric counterexample; no sampling or model call."""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def need(condition, message):
    if not condition:
        raise ValueError(message)


def text_fraction(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def calculate():
    exp2_lower = 1 + F(2) + F(2 ** 2, 2) + F(2 ** 3, 6)
    x = F(6, 5)
    term, partial = F(1), F(1)
    for order in range(1, 5):
        term *= x / order
        partial += term
    first_tail = term * x / 5
    ratio_bound = x / 6
    tail_upper = first_tail / (1 - ratio_bound)
    exp12_upper = partial + tail_upper
    candidate_moment_lower = (1 + exp2_lower) / 2
    need(exp2_lower == F(19, 3) and partial == F(2059, 625), 'Taylor partial sums')
    need(tail_upper == F(81, 3125) and exp12_upper == F(10376, 3125), 'geometric tail bound')
    need(candidate_moment_lower == F(11, 3) > exp12_upper, 'strict root-cost comparison')
    reported_gain = F(3, 5) - (F(0) + F(1)) / 2
    need(reported_gain == F(1, 10) > 0, 'single-sample reported direction')
    return {'schema': 'hepta.improver-identifiability.metric-bias-check.v1',
            'ok': True, 'eta': 2, 'inner_samples': 1,
            'parent_constant_cost': '3/5', 'candidate_cost_atoms': ['0', '1'],
            'candidate_atom_probabilities': ['1/2', '1/2'],
            'exp2_lower': text_fraction(exp2_lower),
            'exp_6over5_upper': text_fraction(exp12_upper),
            'candidate_exponential_moment_lower': text_fraction(candidate_moment_lower),
            'reported_expected_parent_minus_candidate_root_cost': text_fraction(reported_gain),
            'true_parent_minus_candidate_root_cost_is_strictly_negative': True,
            'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'rng_calls': 0, 'model_calls': 0, 'training_steps': 0, 'native_calls': 0,
            'new_scientific_task_samples': 0,
            'scope': 'Finite mathematical construction after reading the newly published training entry; no change to the earlier frozen calculation.'}


if __name__ == '__main__':
    print(json.dumps(calculate(), indent=2, sort_keys=True))
