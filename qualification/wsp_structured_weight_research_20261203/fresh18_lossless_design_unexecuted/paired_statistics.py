"""Draft, not executed: exact descriptive statistics and gated simultaneous CIs.

The sampling unit is a complete world, never a state.  This module cannot read
model files, generate graphs, train, edit parameters, draw entropy, or select a
checkpoint.  A future source-reviewed owner must bind all supplied records.
"""

from fractions import Fraction
from math import factorial, isqrt


TEACHERS = ('FULL_RAW', 'FIXED_B_RAW', 'FIXED_B_CALIBRATED')
SOLVERS = ('DIRECT_KKT', 'PGD_FIXED')
COMPONENTS = ('FULL', 'COMMON_ONLY', 'CONTRAST_ONLY')
DOMAINS = ('IID', 'OOD')
PRE_ENTROPY_SAMPLE_SIZE_CHOICES = (64, 128, 256)
MEAN_ENDPOINTS = 66
TAIL_ENDPOINTS = 72
H_ALPHA_PER_ENDPOINT = Fraction(1, 6600)
EB_ALPHA_PER_ENDPOINT = Fraction(1, 3300)
TAIL_ALPHA_PER_ENDPOINT = Fraction(1, 3600)
LOG_UPPER = Fraction(10)
MEAN_MATERIAL_EFFECT = Fraction(1, 20)
ALGORITHM_EQUIVALENCE_MARGIN = Fraction(1, 100)
SEVERE_LOSS_THRESHOLD = -Fraction(1, 20)
SEVERE_RATE_TARGET = Fraction(1, 20)
SQRT_GRID_BITS = 96
BINOMIAL_BISECTIONS = 80


def need(ok, message):
    if not ok:
        raise ValueError(message)


def encode(value):
    value = Fraction(value)
    return {'numerator_hex': format(value.numerator, 'x'),
            'denominator_hex': format(value.denominator, 'x')}


def decode(value):
    need(type(value) is dict and set(value) == {'numerator_hex', 'denominator_hex'},
         'one exact rational record')
    numerator = int(value['numerator_hex'], 16)
    denominator = int(value['denominator_hex'], 16)
    need(denominator > 0, 'positive exact denominator')
    return Fraction(numerator, denominator)


def model_id(teacher, solver, component):
    return teacher + '__' + solver + '___' + component


def fixed_order():
    return ['KEEP'] + [model_id(t, s, c) for t in TEACHERS
                       for s in SOLVERS for c in COMPONENTS]


def sqrt_upper(value):
    """A proved rational upper endpoint, not a nearest-float display value."""
    value = Fraction(value)
    need(value >= 0, 'nonnegative square root')
    scale = 1 << SQRT_GRID_BITS
    numerator = value.numerator * scale * scale
    root = isqrt(numerator // value.denominator)
    if root * root * value.denominator < numerator:
        root += 1
    need(root * root * value.denominator >= numerator, 'outward square root')
    return Fraction(root, scale)


def interval_constants_are_proved():
    # A finite positive Taylor prefix is strictly less than exp(10), so this
    # proves log(13200)<10 without evaluating a floating logarithm/exponential.
    prefix = sum((Fraction(10 ** k, factorial(k)) for k in range(33)), Fraction(0))
    need(prefix > 13200, 'fixed analytic logarithm upper bound')
    need(MEAN_ENDPOINTS * (H_ALPHA_PER_ENDPOINT + EB_ALPHA_PER_ENDPOINT)
         + TAIL_ENDPOINTS * TAIL_ALPHA_PER_ENDPOINT == Fraction(1, 20),
         'complete predeclared family error budget')


def descriptive(values):
    n = len(values)
    need(n >= 2, 'complete nontrivial sample')
    total = sum(values, Fraction(0))
    mean = total / n
    variance = sum(((x - mean) ** 2 for x in values), Fraction(0)) / (n - 1)
    return {'n': n, 'mean': encode(mean), 'sample_variance': encode(variance),
            'minimum': encode(min(values)), 'maximum': encode(max(values)),
            'positive': sum(x > 0 for x in values),
            'negative': sum(x < 0 for x in values),
            'zero': sum(x == 0 for x in values)}


def simultaneous_mean(values, low, high, population_enabled):
    info = descriptive(values)
    info['population_interval'] = None
    if not population_enabled:
        info['population_interval_status'] = 'DISABLED_GLOBAL_SUPPORT_COMPLETION_NOT_PROVED'
        return info
    n = len(values)
    need(all(low <= x <= high for x in values), 'stored values inside independently proved global range')
    mean, variance = decode(info['mean']), decode(info['sample_variance'])
    width = high - low
    h_hoeffding = width * sqrt_upper(LOG_UPPER / (2 * n))
    h_bernstein = sqrt_upper(2 * variance * LOG_UPPER / n) + 7 * width * LOG_UPPER / (3 * (n - 1))
    radius = min(h_hoeffding, h_bernstein)
    lower, upper = max(low, mean - radius), min(high, mean + radius)
    info['population_interval_status'] = 'SIMULTANEOUS_UNDER_PREBOUND_IID_SUPPORT_COMPLETION_PREMISES'
    info['population_interval'] = {
        'lower': encode(lower), 'upper': encode(upper),
        'hoeffding_radius': encode(h_hoeffding),
        'empirical_bernstein_radius': encode(h_bernstein),
        'individual_error_allowance': encode(H_ALPHA_PER_ENDPOINT + EB_ALPHA_PER_ENDPOINT),
        'material_positive_mean_certified': lower > MEAN_MATERIAL_EFFECT,
        'positive_mean_certified': lower > 0,
        'within_algorithm_equivalence_margin': lower >= -ALGORITHM_EQUIVALENCE_MARGIN
                                               and upper <= ALGORITHM_EQUIVALENCE_MARGIN,
    }
    return info


def binomial_cdf_leq(k, n, probability, alpha):
    """Exact integer lower-tail comparison at a rational trial probability."""
    if probability == 0:
        return Fraction(1) <= alpha
    if probability == 1:
        return Fraction(int(k == n)) <= alpha
    a, denominator = probability.numerator, probability.denominator
    remainder = denominator - a
    term, total = remainder ** n, remainder ** n
    for j in range(k):
        numerator = term * (n - j) * a
        divisor = (j + 1) * remainder
        term, extra = divmod(numerator, divisor)
        need(extra == 0, 'exact integer binomial term recurrence')
        total += term
    return total * alpha.denominator <= denominator ** n * alpha.numerator


def one_sided_binomial_upper(k, n):
    need(type(k) is int and type(n) is int and 0 <= k <= n, 'complete Bernoulli count')
    if k == n:
        return Fraction(1)
    lower, upper = Fraction(0), Fraction(1)
    for _ in range(BINOMIAL_BISECTIONS):
        midpoint = (lower + upper) / 2
        if binomial_cdf_leq(k, n, midpoint, TAIL_ALPHA_PER_ENDPOINT):
            upper = midpoint
        else:
            lower = midpoint
    # upper is on the conservative side of the exact inversion root.
    need(binomial_cdf_leq(k, n, upper, TAIL_ALPHA_PER_ENDPOINT), 'outward exact binomial upper endpoint')
    return upper


def tail_record(values, threshold, population_enabled):
    k = sum(value < threshold for value in values)
    record = {'n': len(values), 'events': k, 'strict_threshold': encode(threshold),
              'sample_fraction': encode(Fraction(k, len(values))),
              'population_upper': None}
    if population_enabled:
        upper = one_sided_binomial_upper(k, len(values))
        record.update(population_upper=encode(upper),
                      individual_error_allowance=encode(TAIL_ALPHA_PER_ENDPOINT),
                      upper_at_most_five_percent=upper <= SEVERE_RATE_TARGET)
    return record


def analyze(records, manifest_order, protocol):
    """All-or-none fixed-world final analysis; no incomplete-prefix inference.

The future owner authenticates actual model/source/profile/full-graph/root
receipts.  This arithmetic function does not grant authority to a supplied SHA.
    """
    interval_constants_are_proved()
    order = fixed_order()
    need(manifest_order == order, 'nineteen precommitted model identities')
    n_per_domain = protocol['n_per_domain']
    need(type(n_per_domain) is int and n_per_domain in PRE_ENTROPY_SAMPLE_SIZE_CHOICES,
         'resource-qualified sample size fixed in the protocol before entropy')
    need(protocol['statistical_mean_endpoint_count'] == MEAN_ENDPOINTS
         and protocol['statistical_tail_endpoint_count'] == TAIL_ENDPOINTS,
         'frozen comparison family')
    need(len(records) == 2 * n_per_domain, 'all fixed sampled worlds accounted for')
    expected = [(domain, index) for block in range(n_per_domain // 16)
                for domain in DOMAINS for index in range(16 * block, 16 * (block + 1))]
    need([(row['domain'], row['index']) for row in records] == expected,
         'complete precommitted interleaved world order')
    failures = [{'domain': r['domain'], 'index': r['index'], 'status': r['status']}
                for r in records if r['status'] != 'COMPLETE_ALL19_FIXED_POLICIES']
    if failures:
        return {'status': 'INCOMPLETE_FIXED_BATCH_ALL_FAILURES_RETAINED',
                'failures': failures, 'all_records_retained': len(records),
                'population_inference': False, 'complete_sample_statistics': None,
                'partial_root_results_are_descriptive_only': True}
    enabled = protocol['population_inference_enabled']
    need(type(enabled) is bool, 'explicit immutable inference switch')
    if enabled:
        gate = protocol['global_support_completion_receipt']
        need(gate is not None and gate['status'] == 'PROVED_AND_SOURCE_BOUND_BEFORE_ENTROPY',
             'source-bound whole-law prerequisite before any fresh draw')
        need(len(gate['sha256']) == 64 and set(gate['sha256']) <= set('0123456789abcdef'),
             'bound independently reviewed proof identity')
    by_domain = {domain: [] for domain in DOMAINS}
    for record in records:
        need(set(record['root_values']) == set(order), 'all nineteen exact raw-policy roots')
        by_domain[record['domain']].append({key: decode(record['root_values'][key]) for key in order})
    means, tails = {}, {}
    for domain in DOMAINS:
        worlds = by_domain[domain]
        for identity in order[1:]:
            delta = [row[identity] - row['KEEP'] for row in worlds]
            key = domain + '/' + identity + '/MINUS_KEEP'
            means[key] = simultaneous_mean(delta, Fraction(-4), Fraction(4), enabled)
            tails[key + '/ANY_LOSS'] = tail_record(delta, Fraction(0), enabled)
            tails[key + '/SEVERE_LOSS'] = tail_record(delta, SEVERE_LOSS_THRESHOLD, enabled)
        for teacher in TEACHERS:
            for component in COMPONENTS:
                direct = model_id(teacher, 'DIRECT_KKT', component)
                gradient = model_id(teacher, 'PGD_FIXED', component)
                delta = [row[direct] - row[gradient] for row in worlds]
                key = domain + '/' + teacher + '/' + component + '/DIRECT_MINUS_PGD'
                means[key] = simultaneous_mean(delta, Fraction(-4), Fraction(4), enabled)
        for teacher in TEACHERS:
            for solver in SOLVERS:
                full, common, contrast = [model_id(teacher, solver, part) for part in COMPONENTS]
                delta = [row[full] - row[common] - row[contrast] + row['KEEP'] for row in worlds]
                key = domain + '/' + teacher + '/' + solver + '/FULL_COMMON_CONTRAST_INTERACTION'
                means[key] = simultaneous_mean(delta, Fraction(-8), Fraction(8), enabled)
    need(len(means) == MEAN_ENDPOINTS and len(tails) == TAIL_ENDPOINTS, 'all fixed endpoints reported')
    return {'status': 'COMPLETE_FIXED_BATCH_DESCRIPTIVE' if not enabled else 'COMPLETE_FIXED_BATCH_WITH_PREQUALIFIED_SIMULTANEOUS_INTERVALS',
            'n_per_domain': n_per_domain,
            'population_inference': enabled,
            'population_interval_scope': 'NONE' if not enabled else 'both declared IID/OOD own-law supports with the separately proved numerical-completion and iid premises',
            'mean_endpoints': means, 'tail_endpoints': tails,
            'model_selection_performed': False, 'reference_truth_rollback_used_as_raw_quality': False,
            'state_rows_used_as_independent_samples': False,
            'family_error_allowance_if_enabled': encode(Fraction(1, 20))}
