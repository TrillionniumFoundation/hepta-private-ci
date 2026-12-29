"""Bounded factorial contrasts and conditional fixed-sample research decisions.

No data generation, model call, training, authorization or production adoption.
Exact fractions and outward bounds avoid a floating-point decision at the cutoff.
"""

import argparse
from fractions import Fraction
from functools import lru_cache
import json
from math import isqrt
from pathlib import Path


ARMS = ('00', '01', '10', '11')  # parent first, improver second
CONTRASTS = {
    'improver_at_parent0': (-1, 1, 0, 0),
    'improver_at_parent1': (0, 0, -1, 1),
    'parent_at_improver0': (-1, 0, 1, 0),
    'parent_at_improver1': (0, -1, 0, 1),
    'interaction': (1, -1, -1, 1),
    'diagonal': (-1, 0, 0, 1),
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    need(type(value) in (int, str), 'Use exact integer or rational-string values, not bool/float.')
    return Fraction(value)


def wire(value):
    value = Fraction(value)
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator),
            'decimal_approximation': float(value)}


def log_unit_interval(value, terms=40):
    """Bounds log(value) for 1 <= value <= 2 by the positive atanh series."""
    need(Fraction(1) <= value <= 2, 'log reduction domain')
    x = (value - 1) / (value + 1)
    power, total = x, Fraction(0)
    for index in range(terms):
        total += power / (2 * index + 1)
        power *= x * x
    lower = 2 * total
    upper = lower + 2 * power / ((2 * terms + 1) * (1 - x * x))
    return lower, upper


@lru_cache(maxsize=256)
def log_bounds(value):
    need(value >= 1, 'This bound is used for log(1/delta), delta<=1.')
    power, reduced = 0, value
    while reduced >= 2:
        reduced /= 2
        power += 1
    lo, hi = log_unit_interval(reduced)
    lo2, hi2 = log_unit_interval(Fraction(2))
    return lo + power * lo2, hi + power * hi2


def sqrt_upper(value, bits=80):
    need(value >= 0, 'square-root domain')
    numerator = value.numerator << (2 * bits)
    denominator = value.denominator
    root = isqrt(numerator // denominator)
    if root * root * denominator < numerator:
        root += 1
    return Fraction(root, 1 << bits)


@lru_cache(maxsize=256)
def radius(width, count, delta):
    need(type(count) is int and count > 0, 'fixed positive sample count')
    need(width >= 0 and 0 < delta < 1, 'width or error budget')
    upper_log = log_bounds(1 / delta)[1]
    return sqrt_upper(width * width * upper_log / (2 * count))


def contrast_bounds(coefficients, bounds):
    lower, upper = Fraction(0), Fraction(0)
    for coefficient, (lo, hi) in zip(coefficients, bounds, strict=True):
        need(lo <= hi, 'utility support ordering')
        lower += coefficient * (lo if coefficient >= 0 else hi)
        upper += coefficient * (hi if coefficient >= 0 else lo)
    return lower, upper


def contrast_value(coefficients, values):
    return sum((coefficient * value for coefficient, value in zip(coefficients, values, strict=True)), Fraction(0))


def fixed_lcb(values, bounds, delta, fixed_count):
    lo, hi = bounds
    need(len(values) == fixed_count and fixed_count > 0, 'fixed count changed or incomplete')
    need(all(lo <= value <= hi for value in values), 'observed contrast outside its declared support')
    mean = sum(values, Fraction(0)) / fixed_count
    penalty = radius(hi - lo, fixed_count, delta)
    return mean, penalty, mean - penalty


def utility_bounds(spec):
    lo, hi = rational(spec['quality_lower']), rational(spec['quality_upper'])
    need(lo < hi, 'quality range')
    need(bool(spec['costs']), 'Declare the measured total-cost objective; empty cost scope is insufficient here.')
    positive_cost_weight = False
    for item in spec['costs'].values():
        weight, cap = rational(item['weight']), rational(item['cap'])
        need(weight >= 0 and cap >= 0, 'cost weight/cap')
        positive_cost_weight = positive_cost_weight or weight > 0
        lo -= weight * cap
    need(positive_cost_weight, 'At least one cost weight must be positive for a net-utility claim.')
    return lo, hi


def measured_utility(arm, spec):
    quality = rational(arm['quality'])
    need(rational(spec['quality_lower']) <= quality <= rational(spec['quality_upper']), 'quality range violation')
    need(set(arm['costs']) == set(spec['costs']), 'missing or undeclared cost category')
    result = quality
    for name, settings in spec['costs'].items():
        observed = arm['costs'][name]
        need(observed['status'] == 'measured', 'unknown cost is not zero')
        cost = rational(observed['value'])
        need(0 <= cost <= rational(settings['cap']), 'cost exceeds predeclared support')
        result -= rational(settings['weight']) * cost
    return result


def evaluate_family(request):
    """Arithmetic/schema checks only; external owner must establish causal/sampling facts."""
    need(request['schema'] == 'hepta.improver-factorial.fixed-family.v1', 'schema')
    alpha = rational(request['alpha'])
    k, n = request['candidate_test_index'], request['fixed_blocks']
    need(type(k) is int and k >= 1 and type(n) is int and n >= 1, 'candidate index/sample count')
    need(0 < alpha < 1, 'global alpha')
    assumptions = request['assumptions']
    need(assumptions['sampling'] == 'fresh_conditionally_iid_clusters', 'unsupported sampling law')
    need(assumptions['all_arms_frozen_before_final_feedback'] is True, 'freeze order')
    need(assumptions['isolated_forks_without_cross_arm_state'] is True, 'interference boundary')
    need(assumptions['declared_cost_scope_complete'] is True, 'cost completeness not declared')
    scope = request['estimand_scope']
    need(scope in ('improver_episodes', 'fixed_offspring_tasks'), 'estimand scope')
    family = request['contrasts']
    need(bool(family) and set(family) <= set(CONTRASTS), 'requested contrast family')
    weights = {name: rational(settings['alpha_weight']) for name, settings in family.items()}
    need(all(weight > 0 for weight in weights.values()) and sum(weights.values()) <= 1, 'family error-budget weights')
    blocks = request['blocks']
    need(len(blocks) == n, 'incomplete fixed experiment')
    bounds = utility_bounds(request['utility_spec'])
    seen_batches = set(request['previously_used_final_batches'])
    seen_blocks, seen_runs, fixed_bindings = set(), set(), {}
    values_by_name = {name: [] for name in family}
    for block in blocks:
        need(block['id'] not in seen_blocks, 'duplicate independent block identity')
        seen_blocks.add(block['id'])
        batch = block['evaluation_batch_id']
        need(batch not in seen_batches, 'final data reused without a separate uniform-valid method')
        seen_batches.add(batch)
        need(block['evaluation_law_id'] == request['evaluation_law_id'], 'changed target distribution')
        need(block['training_budget_id'] == request['training_budget_id'], 'budget mismatch')
        need(set(block['arms']) == set(ARMS), 'all four crossed arms are required')
        run_ids = [block['arms'][key]['improvement_run_id'] for key in ARMS]
        need(len(set(run_ids)) == 4, 'four crossed interventions require four distinct run identities')
        arm_values = []
        for key in ARMS:
            arm = block['arms'][key]
            need(arm['parent_id'] == request['parent_ids'][int(key[0])], 'parent identity mismatch')
            need(arm['improver_id'] == request['improver_ids'][int(key[1])], 'improver identity mismatch')
            need(arm['training_data_id'] == block['training_data_id'], 'visible training data mismatch')
            need(bool(arm['child_frozen_id']) and bool(arm['improvement_run_id']), 'missing child/run identity')
            if scope == 'improver_episodes':
                need(arm['improvement_run_id'] not in seen_runs, 'one offspring run cannot be counted as independent improver repetitions')
            else:
                binding = tuple(arm[name] for name in ('parent_id', 'improver_id', 'training_data_id',
                                                       'improvement_run_id', 'child_frozen_id'))
                if key not in fixed_bindings:
                    fixed_bindings[key] = binding
                need(binding == fixed_bindings[key], 'fixed-offspring estimand requires the same four frozen offspring')
            seen_runs.add(arm['improvement_run_id'])
            arm_values.append(measured_utility(arm, request['utility_spec']))
        for name in family:
            values_by_name[name].append(contrast_value(CONTRASTS[name], arm_values))
    outputs = {}
    for name, settings in family.items():
        support = contrast_bounds(CONTRASTS[name], [bounds] * 4)
        delta = alpha * weights[name] / (k * (k + 1))
        mean, penalty, lower = fixed_lcb(values_by_name[name], support, delta, n)
        threshold = rational(settings['minimum_effect'])
        outputs[name] = {'support': [wire(v) for v in support], 'delta': wire(delta),
                         'mean': wire(mean), 'outward_radius': wire(penalty), 'lcb': wire(lower),
                         'minimum_effect': wire(threshold), 'supported_given_assumptions': lower > threshold}
    return {'schema': 'hepta.improver-factorial.conditional-research-decision.v1',
            'estimand_scope': scope, 'candidate_test_index': k, 'independent_units_declared': n,
            'contrasts': outputs, 'adoption_authority': False, 'rsi_established': False,
            'external_obligations': [
                'Identity fields and booleans do not authenticate owner, freeze order, independence or unseen data.',
                'The existing owner/evaluator/ledger must establish these facts; this tool creates no provenance channel.',
                'Global candidate numbering and error budget must not reset per generation, branch or outcome.',
                'Completeness covers the declared measured cost objective; undeclared external costs remain outside the claim.'
            ]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = evaluate_family(json.loads(args.input.read_text()))
    with args.output.open('x') as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n')
