"""Predeclared world-level bounds for complete PMF mixtures; no data at import."""
from fractions import Fraction
from math import isqrt
from shared import need, bounded, MODELS, LAWS, DOMAINS

N, EVENTS = 32, 28
RANGE, TAIL, ALPHA = Fraction(7, 2), Fraction(1, 20), Fraction(19, 20)
DELTA, LOG_UPPER = Fraction(1, 20), Fraction(8)


def exact(value):
    value = bounded(value)
    try:
        approximate = float(value)
    except OverflowError:
        approximate = None
    if approximate is not None and not (-1.7976931348623157e308 <= approximate <= 1.7976931348623157e308):
        approximate = None
    return {'n_hex': hex(value.numerator), 'd_hex': hex(value.denominator), 'display_binary64': approximate}


def ceil_sqrt(value):
    need(value >= 0, 'nonnegative rational square root')
    scale = 1 << 80
    n, d = value.numerator*scale*scale, value.denominator
    floor = isqrt(n//d)
    if floor*floor*d < n:
        floor += 1
    out = Fraction(floor, scale)
    need(out*out >= value and (floor == 0 or Fraction(floor-1, scale)**2 < value),
         'outward integer square-root identity')
    return out


def radii():
    # e > 8/3 and (8/3)^8 > 1120; no rounded logarithm is used.
    need(Fraction(8, 3)**8 > 1120, 'fixed rational logarithm bound')
    root, expected = ceil_sqrt(LOG_UPPER/(2*N)), ceil_sqrt(Fraction(1, 4*N))
    w1 = RANGE*(expected+root)
    return dict(w1=w1, risk=min(RANGE, w1/TAIL), paired_mean=2*RANGE*root, paired_calls=12*root)


def cvar_loss(pmf, q):
    need(pmf and q.total(pmf.values()) == 1, 'complete normalized finite PMF')
    remaining, cost = TAIL, Fraction(0)
    for reward, probability in sorted(pmf.items()):
        need(Fraction(-5, 2) <= reward <= 1 and probability > 0, 'full return support')
        take = min(remaining, probability)
        cost = q.add(cost, q.mul(take, -reward))
        remaining = q.sub(remaining, take)
        if remaining == 0:
            break
    need(remaining == 0, 'complete upper-loss tail')
    return q.div(cost, TAIL)


def mean(pmf, q):
    return q.total(q.mul(value, probability) for value, probability in pmf.items())


def mix(pmfs, q):
    need(len(pmfs) in (2, 32, 64), 'predeclared equal world/domain mixtures only')
    out, weight = {}, Fraction(1, len(pmfs))
    for pmf in pmfs:
        for value, mass in pmf.items():
            out[value] = q.add(out.get(value, Fraction(0)), q.mul(weight, mass))
            need(len(out) <= 65536, 'pooled PMF atom cap; no pruning')
    need(q.total(out.values()) == 1, 'whole mixture mass retained')
    return out


def contrast(new, old, radius):
    dm, dr, dc = (new[k]-old[k] for k in ('mean', 'cvar_loss95', 'calls'))
    bounds = {
        'mean': (max(-RANGE, dm-radius['paired_mean']), min(RANGE, dm+radius['paired_mean'])),
        'cvar_loss95': (max(-RANGE, dr-2*radius['risk']), min(RANGE, dr+2*radius['risk'])),
        'calls': (max(Fraction(-6), dc-radius['paired_calls']), min(Fraction(6), dc+radius['paired_calls']))}
    finite_ok = dm >= 0 and dr <= 0 and dc <= 0
    population_ok = bounds['mean'][0] >= 0 and bounds['cvar_loss95'][1] <= 0 and bounds['calls'][1] <= 0
    return {'delta_mean': exact(dm), 'delta_cvar_loss95': exact(dr), 'delta_calls': exact(dc),
        'finite_cohort_joint_noninferiority': finite_ok,
        'finite_cohort_at_least_one_strict_gain': finite_ok and (dm > 0 or dr < 0 or dc < 0),
        'population_joint_noninferiority_proved_by_declared_bound': population_ok,
        'simultaneous_intervals': {k: [exact(a), exact(b)] for k, (a, b) in bounds.items()},
        'NDU_delta_formula': 'delta_mean - kappa*delta_cvar_loss95 - call_cost*delta_calls',
        'NDU_simultaneous_lower_formula': 'L_mean - kappa*U_cvar_loss95 - call_cost*U_calls',
        'NDU_parameter_domain': 'kappa >= 0, call_cost >= 0; no result-driven selection',
        'pooled_risk_interval_is_full_possible_range': bounds['cvar_loss95'] == (-RANGE, RANGE)}


def summarize(world_results, q):
    """Exact 64x2x3 PMFs/calls; atoms are never independent observations."""
    need(len(world_results) == 64, 'complete fixed two-domain cohort')
    radius = radii()
    need(radius['risk'] == RANGE, 'n32 CVaR bound is known in advance to be vacuous')
    domain_summary, contrasts, retained_pools, scalars = {}, {}, {}, {}
    for di, domain in enumerate(DOMAINS):
        cohort = world_results[32*di:32*(di+1)]
        need(len(cohort) == N, 'world sample count32')
        domain_summary[domain], contrasts[domain] = {}, {}
        for law in LAWS:
            domain_summary[domain][law], contrasts[domain][law] = {}, {}
            for model in MODELS:
                rows = [x[law][model] for x in cohort]
                pooled = mix([x['pmf'] for x in rows], q)
                mu = mean(pooled, q)
                need(mu == q.div(q.total(x['mean'] for x in rows), Fraction(N)), 'pooled/world mean identity')
                calls = q.div(q.total(x['calls'] for x in rows), Fraction(N))
                raw = dict(mean=mu, cvar_loss95=cvar_loss(pooled, q), calls=calls)
                scalars[domain, law, model], retained_pools[domain, law, model] = raw, pooled
                domain_summary[domain][law][model] = {k: exact(v) for k, v in raw.items()}
                domain_summary[domain][law][model]['complete_pooled_atoms'] = len(pooled)
            for baseline in ('e6', 'adam'):
                contrasts[domain][law][baseline] = contrast(
                    scalars[domain, law, 'rn32'], scalars[domain, law, baseline], radius)
    overall, overall_contrasts = {}, {}
    for law in LAWS:
        overall[law], overall_contrasts[law], raw_all = {}, {}, {}
        for model in MODELS:
            pooled = mix([retained_pools[d, law, model] for d in DOMAINS], q)
            calls = q.div(q.total(scalars[d, law, model]['calls'] for d in DOMAINS), Fraction(2))
            raw_all[model] = dict(mean=mean(pooled, q), cvar_loss95=cvar_loss(pooled, q), calls=calls)
            retained_pools['equal_domain_mixture', law, model] = pooled
            overall[law][model] = {k: exact(v) for k, v in raw_all[model].items()}
            overall[law][model]['complete_pooled_atoms'] = len(pooled)
        for baseline in ('e6', 'adam'):
            overall_contrasts[law][baseline] = contrast(raw_all['rn32'], raw_all[baseline], radius)
    fixed = [contrasts[d][law][base] for d in DOMAINS for law in LAWS for base in ('e6', 'adam')]
    answer = {'schema': 'fresh64-world-level-confirmation-statistics-v1',
        'worlds_per_domain': N, 'independent_units_are_worlds_not_atoms': True,
        'target_population': 'fixed Q_d conditional on signature outside fixed H5520',
        'total_delta': exact(DELTA), 'per_event_delta': exact(DELTA/EVENTS),
        'event_allocation': {'mixture_W1': 12, 'paired_mean': 8, 'paired_calls': 8},
        'risk_confidence_alpha': exact(ALPHA), 'tail_mass': exact(TAIL),
        'return_support': [exact(Fraction(-5, 2)), exact(Fraction(1))],
        'return_width': exact(RANGE), 'paired_mean_width': exact(2*RANGE), 'paired_calls_width': exact(Fraction(12)),
        'fixed_log_upper': exact(LOG_UPPER), 'radii': {k: exact(v) for k, v in radius.items()},
        'per_domain': domain_summary, 'contrasts_by_domain': contrasts,
        'equal_domain_mixture': overall, 'equal_domain_mixture_contrasts': overall_contrasts,
        'finite_cohort_all_eight_joint_comparisons_pass': all(x['finite_cohort_joint_noninferiority'] for x in fixed),
        'population_all_eight_joint_comparisons_proved': all(x['population_joint_noninferiority_proved_by_declared_bound'] for x in fixed),
        'pooled_CVaR_bound_predeclared_vacuous_at_n32': True, 'risk_is_not_world_average_CVaR': True,
        'engineering_runtime_cost_not_folded_into_model_calls': True}
    need(not answer['population_all_eight_joint_comparisons_proved'], 'do not relabel a vacuous risk interval')
    return answer, retained_pools
