"""Exact aggregate support of interval point replies; no silent fallback."""
from fractions import Fraction as F
from interval_point_oracle import IntervalPointOracle


def support(point, lo, hi, c, a):
    a.inc('supports_attempted')
    a.need(0 < lo <= hi <= 1 and c > 0, 'support domain')
    tl, th = a.sub(lo, point['u']), a.sub(hi, point['u'])
    candidates = []
    for gradient in (point['left'], point['right']):
        if gradient is None:
            continue
        low, high = gradient
        a.need(low <= high, 'gradient interval reversed')
        halves = []
        for l, h, slope in ((tl, min(th, F(0)), high), (max(tl, F(0)), th, low)):
            if l > h:
                continue
            vertex = a.div(a.sub(F(0), slope), a.mul(F(2), c))
            t = max(l, min(h, vertex))
            halves.append(a.add(a.mul(c, a.sq(t)), a.mul(slope, t)))
        a.need(bool(halves), 'empty support interval')
        candidates.append(a.add(point['energy'][0], min(halves)))
    a.need(bool(candidates), 'missing derivative interval')
    result = max(F(0), *candidates)
    a.inc('supports_completed')
    return result


def solve(G, columns, ownership, context, *, target_gap=F(1, 10**6), max_rounds=96,
          limits=None, trace=None):
    oracle = IntervalPointOracle(G, columns, ownership, context, limits=limits, trace=trace)
    a, trace = oracle.a, oracle.trace
    trace.update(api='solve', status='running')
    try:
        target = a.check(target_gap)
        a.need(target >= 0 and type(max_rounds) is int and 0 <= max_rounds <= a.caps['rounds'], 'solve budget')
        first = oracle.query(F(1), 0)
        upper, best = first['energy'][1], F(1)
        rounds, cutoff = 0, None
        uncertain = False
        termination = 'round_budget'
        if first['left'][1] <= 0:
            lower, lo, hi = max(F(0), first['energy'][0]), F(1), F(1)
            termination = 'endpoint_optimum'
        else:
            n = a.add(F(1), a.op('ceil', a.div(upper, oracle.c)))
            lo, hi = a.div(F(1), a.add(F(1), n)), F(1)
            head_cutoff = a.mul(oracle.c, a.sq(n))
            a.need(head_cutoff > upper, 'strict positive-domain truncation')
            cutoff = dict(u_min=lo, N=n, head_lower=head_cutoff, f_at_1_upper=upper)
            lower = support(first, lo, hi, oracle.c, a)
            a.need(lower <= upper, 'support exceeds feasible upper')
            if a.sub(upper, lower) <= target:
                termination = 'target_gap'
            else:
                for r in range(1, max_rounds + 1):
                    a.inc('midpoint_rounds_attempted')
                    point = oracle.query(a.div(a.add(lo, hi), F(2)), r)
                    if point['energy'][1] < upper:
                        upper, best = point['energy'][1], point['u']
                    if point['right'][1] < 0:
                        lo = point['u']
                    elif point['left'][0] > 0:
                        hi = point['u']
                    else:
                        uncertain = True
                    lower = max(lower, support(point, lo, hi, oracle.c, a))
                    a.need(lower <= upper, 'global enclosure inconsistent')
                    rounds += 1
                    a.inc('midpoint_rounds_completed')
                    if a.sub(upper, lower) <= target:
                        termination = 'target_gap'
                        break
                    if uncertain:
                        termination = 'derivative_uncertain'
                        break
        gap = a.sub(upper, lower)
        a.need(gap >= 0, 'negative final gap')
        distance = a.div(gap, oracle.c)
        answer = dict(schema='hepta.interval-point.solve.v1',
            status='bounded_all_feasible_kappa_ideal_family',
            lower=lower, upper=upper, gap=gap, best_u=best, bracket=(lo, hi), c=oracle.c,
            cutoff=cutoff, target_gap=target, target_gap_met=gap <= target,
            termination=termination, derivative_uncertain_observed=uncertain,
            midpoint_rounds_completed=rounds, query_count=a.work.get('queries_completed', 0),
            squared_distance_to_unique_u_minimizer_upper=distance,
            full_positive_domain_covered=True, all_feasible_kappa=True,
            endpoint_right_derivative_semantics='null; only left derivative used',
            numeric_enclosure_conditional_on='binary64 RN-even, adjacent nextafter, gradual underflow, no fusion',
            node_honesty_proven=False, conditional_on_correct_worker_computation=True,
            initial_distribution_measured=False, initial_serialization_measured=True,
            initial_distribution_scope='actual serialized logical input bytes; no physical transfer',
            physical_network_measured=False, physical_network_operations=0,
            communication_scope='initial logical inputs; queries times recipients; actual reply bytes',
            exact_query_fallbacks=0, model_forwards=0, NPZ_reads=0, candidate_constructions=0,
            stored_weight_optimality=False, caps=dict(a.caps), work=dict(a.work))
        trace.update(status='completed', completed=True)
        return answer
    except BaseException as error:
        trace.update(status='failed', completed=False, failure_stage='solve',
                     error_type=type(error).__name__, error=str(error))
        raise
