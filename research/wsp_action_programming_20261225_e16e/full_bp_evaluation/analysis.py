from collections import Counter
from fractions import Fraction
import math
from pathlib import Path
import time

from common import load_member, module
from evaluate import LABEL


def secondary_bounds(records, protocol, helper):
    scale = 1 << 80
    logarithm = Fraction(8)
    family_size = 60
    alpha = Fraction(1, 20)
    exponential_lower = sum((logarithm ** degree / math.factorial(degree) for degree in range(33)), Fraction())
    assert exponential_lower > 2 * family_size / alpha
    examples = ((Fraction(-1, 3), Fraction(1, 7), Fraction(2, 5)), (Fraction(-4), Fraction(4), Fraction()), (Fraction(1, 3),) * 4)
    for values in examples:
        integers = [value.numerator * scale // value.denominator for value in values]
        rounded = sum(Fraction(integer, scale) != value for integer, value in zip(integers, values, strict=True))
        lower, upper, variance_upper = helper.moments_from_integers(sum(integers), sum(integer * integer for integer in integers), len(values), 8, rounded)
        exact_mean = sum(values, Fraction()) / len(values)
        exact_variance = sum(((value - exact_mean) ** 2 for value in values), Fraction()) / (len(values) - 1)
        assert lower <= exact_mean <= upper and exact_variance <= variance_upper
        assert helper.upward_root(variance_upper) ** 2 >= variance_upper
    specifications = [dict(law=law, baseline=baseline, label=LABEL, metric=metric)
        for law in protocol['laws'] for baseline in protocol['confirmation_comparators'] for metric in ('mean', 'calls')]
    assert len(specifications) == family_size and len(records) == 512
    integer_sums, squared_sums, rounded_counts = [0] * family_size, [0] * family_size, [0] * family_size
    for record in records:
        parsed = {(law, label, metric): Fraction(record['laws'][law][label][metric])
            for law in protocol['laws'] for label in (*protocol['confirmation_comparators'], LABEL) for metric in ('mean', 'calls')}
        for position, specification in enumerate(specifications):
            law, baseline, metric = (specification[name] for name in ('law', 'baseline', 'metric'))
            difference = parsed[law, LABEL, metric] - parsed[law, baseline, metric]
            if metric == 'calls':
                difference = -difference
            width = 8 if metric == 'mean' else 12
            assert -width // 2 <= difference <= width // 2
            integer = difference.numerator * scale // difference.denominator
            integer_sums[position] += integer
            squared_sums[position] += integer * integer
            rounded_counts[position] += integer * difference.denominator != difference.numerator * scale
    comparisons = []
    for position, specification in enumerate(specifications):
        width = 8 if specification['metric'] == 'mean' else 12
        lower, upper, variance_upper = helper.moments_from_integers(integer_sums[position], squared_sums[position], 512, width, rounded_counts[position])
        radius = helper.upward_root(2 * variance_upper * logarithm / 512) + Fraction(7 * width, 3 * 511) * logarithm
        comparisons.append(dict(specification, empirical_lower=helper.scalar(lower), empirical_upper=helper.scalar(upper),
            sample_variance_upper=helper.scalar(variance_upper), bernstein_radius_upper=helper.scalar(radius),
            bernstein_lower=helper.scalar(lower - radius), simultaneous_positive=lower > radius))
    return dict(completed=True, family_size=60, family_alpha='1/20', per_comparison_failure='1/1200', log_upper=8,
        log_argument=2400, positive_exponential_series_degree=32, exact_log_bound_verified=True,
        finite_arithmetic_checks=len(examples), rounding_bits=80, range_widths=dict(mean=8, calls=12),
        positive_count=sum(entry['simultaneous_positive'] for entry in comparisons), comparisons=comparisons,
        target=protocol['inference']['formal_target'], method=protocol['inference']['formal_method'],
        role=protocol['inference']['role'], new_bootstrap_runs=0, population_CVaR_or_J_claim=False,
        combined_primary_secondary95percent_claim=False, across_research_iterations95percent_claim=False)


def analyze(entries, reference, protocol, descriptor, evidence):
    records = [load_member(evidence.root, entry) for entry in entries]
    confirmation = [record for record in records if record['dataset'] == 'confirmation']
    development = [record for record in records if record['dataset'] == 'development']
    assert len(confirmation) == 512 and len(development) == 177
    assert Counter(record['split'] for record in confirmation) == {'iid': 256, 'ood': 256}
    original_statistics = module(Path(descriptor['external']['statistics']), 'bp_original_statistics')
    helper = module(Path(descriptor['external']['moments']), 'bp_moments_helpers')
    groups = dict(development=development, confirmation_pooled=confirmation,
        confirmation_iid=[record for record in confirmation if record['split'] == 'iid'],
        confirmation_ood=[record for record in confirmation if record['split'] == 'ood'])
    cohorts, cohort_files = {}, {}
    for name, members in groups.items():
        comparators = [label for label in protocol['confirmation_comparators'] if name != 'development' or label != 'exact_fixed_eta_teacher']
        labels = [*comparators, LABEL]
        assert all(set(record['laws'][law]) == set(labels) for record in members for law in protocol['laws'])
        metrics = original_statistics.pooled_metrics(members, labels, reference['summary'], reference['eta'])
        displayed = {law: {label: reference['summary'].display(values) for label, values in selected.items()} for law, selected in metrics.items()}
        budgets = {law: {baseline: original_statistics.budget(selected[LABEL], selected[baseline])
                         for baseline in ('e6', 'zero159')} for law, selected in metrics.items()}
        differences = {law: {baseline: reference['summary'].display({metric: selected[LABEL][metric] - selected[baseline][metric]
            for metric in selected[LABEL]}) for baseline in comparators} for law, selected in metrics.items()}
        cohort_files[name] = evidence.save('COHORT_' + name + '.json', dict(cohort=name, worlds=len(members), labels=labels,
            metrics=displayed, BP_minus_comparator=differences, empirical_admission=budgets,
            descriptive_only=name != 'confirmation_pooled', production_adoption=False))
        cohorts[name] = dict(worlds=len(members), comparator_count=len(comparators), empirical_admission=budgets,
            candidate_metrics={law: values[LABEL] for law, values in displayed.items()},
            all_four_gates={law: {baseline: all(gates.values()) for baseline, gates in selected.items()} for law, selected in budgets.items()})
        print({'phase': 'cohort_metrics', 'cohort': name, 'CPU_seconds': time.process_time()}, flush=True)
    inference = secondary_bounds(confirmation, protocol, helper)
    inference_pin = evidence.save('SECONDARY_60_COMPARISONS.json', inference)
    return dict(cohorts=cohorts, cohort_files=cohort_files, inference=inference_pin,
                family_size=60, positive_bounds=inference['positive_count'], new_bootstrap_runs=0)
