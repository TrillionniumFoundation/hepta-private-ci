"""Fixed five-arm, two-law summaries; caller owns all I/O and resource limits.

No random numbers, model calls, graph solving, or new root-PMF generation.
Only the approximate descriptive standard-error display uses binary floating point.
"""
from fractions import Fraction as F
import hashlib
import json
import math
import directed_mixture_512 as mixture

ARMS = ('parent', 'exact_active', 'rejected_qp', 'gradient_original', 'gradient_guard')
LAWS = ('learned', 'independent')
SCALARS = ('mean', 'cvar95', 'calls', 'continuation', 'completion', 'fees',
           'first_hit_vs_parent', 'root_brier')
PRIMARY = (('exact_active', 'parent'), ('exact_active', 'gradient_original'),
           ('exact_active', 'gradient_guard'))
SECONDARY = (('rejected_qp', 'parent'), ('gradient_original', 'parent'),
             ('gradient_guard', 'parent'), ('exact_active', 'rejected_qp'))
Q = mixture.Q128


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def axis_digest(ids):
    return hashlib.sha256(json.dumps(ids, ensure_ascii=False,
        separators=(',', ':')).encode()).hexdigest()


def directed_average(values):
    """A rational enclosure without a cross-world denominator product."""
    n = len(values)
    need(1 <= n <= 512, 'bounded mean axis')
    lo = sum(mixture.floor_scaled(v, Q) for v in values)
    hi = sum(-mixture.floor_scaled(-v, Q) for v in values)
    need(lo <= hi <= lo+n, 'directed scalar mean grid')
    return [str(F(lo, n*Q)), str(F(hi, n*Q))]


def paired_scalar(candidate, baseline, ordinals, check):
    need(len(candidate) == len(baseline) == len(ordinals), 'paired scalar axes')
    delta = []
    for i, (c, b) in enumerate(zip(candidate, baseline)):
        if i % 64 == 0:
            check()
        delta.append(mixture.add(c, -b))
    negative = [ordinals[i] for i, v in enumerate(delta) if v < 0]
    positive = [ordinals[i] for i, v in enumerate(delta) if v > 0]
    low, high = min(delta), max(delta)
    low_i, high_i = delta.index(low), delta.index(high)
    numbers = [float(v) for v in delta]
    need(all(math.isfinite(v) for v in numbers), 'finite descriptive differences')
    n = len(numbers)
    average = math.fsum(numbers)/n
    variance = math.fsum((v-average)**2 for v in numbers)/(n-1)
    se = math.sqrt(variance/n)
    need(all(math.isfinite(v) for v in (average, variance, se)), 'finite paired display')
    def extreme(value, index):
        lo = mixture.floor_scaled(value, Q)
        hi = -mixture.floor_scaled(-value, Q)
        return dict(delta_directed_interval=[str(F(lo, Q)), str(F(hi, Q))],
            ordinal=ordinals[index], ties=delta.count(value),
            exact_delta_source='candidate minus baseline scalar at this original world ordinal')
    return dict(n=n, mean_delta_directed_interval=directed_average(delta),
        negative_count=len(negative), positive_count=len(positive),
        equal_count=n-len(negative)-len(positive),
        negative_ordinals=negative, positive_ordinals=positive,
        minimum=extreme(low, low_i), maximum=extreme(high, high_i),
        approximate_descriptive=dict(mean=average, sample_sd=math.sqrt(variance),
            standard_error=se, interval_1_96=[average-1.96*se, average+1.96*se],
            simultaneous_or_exact_coverage_claimed=False,
            finite_population_correction_used=False))


def summarize(records, check):
    """Return all predeclared groups and contrasts without selecting any arm.

Every sign list refers to the full ordinal-to-case-ID axis below, so every bad
world can be recovered without repeating long IDs in all 336 scalar summaries.
For payoff/completion a negative difference is adverse; for loss CVaR/calls/
fees/Brier a positive difference is adverse. Continuation and first-hit counts
are descriptive and have no universal quality ordering.
"""
    need(type(records) is list and len(records) == 512 and callable(check),
         'fixed512 records and resource callback')
    parsed = {law: {arm: {k: [] for k in SCALARS} for arm in ARMS} for law in LAWS}
    ids, splits, state_counts = [], [], []
    for i, row in enumerate(records):
        check()
        need(type(row) is dict and row['ordinal'] == i
             and row['case_id'] == 'fresh512_'+str(i).zfill(3)
             and row['split'] == ('iid' if i < 256 else 'ood'), 'fixed ordered world axis')
        need(type(row['states']) is int and 1 <= row['states'] <= 5461,
             'bounded complete world state count')
        need(set(row['changed_actions']) == set(ARMS), 'five complete changed-action counts')
        for arm in ARMS:
            count = row['changed_actions'][arm]
            need(type(count) is int and 0 <= count <= row['states'], 'changed-action count range')
        need(row['changed_actions']['parent'] == 0, 'parent compared with itself')
        need(set(row['laws']) == set(LAWS), 'both fixed evaluation laws')
        ids.append(row['case_id']); splits.append(row['split']); state_counts.append(row['states'])
        for law in LAWS:
            need(set(row['laws'][law]) == set(ARMS), 'every arm under every law')
            for arm in ARMS:
                observed = row['laws'][law][arm]
                need(type(observed['payoff']) is list and 1 <= len(observed['payoff']) <= 10000,
                     'bounded retained root PMF')
                for scalar in SCALARS:
                    value = mixture.parse(observed[scalar])
                    need(abs(value) <= 1 << 32, 'bounded saved scalar magnitude')
                    if scalar in ('completion', 'first_hit_vs_parent', 'root_brier'):
                        need(0 <= value <= 1, 'probability or binary Brier range')
                    if scalar in ('calls', 'continuation', 'fees'):
                        need(value >= 0, 'nonnegative event/cost measure')
                    parsed[law][arm][scalar].append(value)
                need(arm != 'parent' or observed['first_hit_vs_parent'] == '0',
                     'parent has no first divergence from itself')
    need(len(set(ids)) == 512, 'unique complete case IDs')
    groups = (('all', list(range(512))), ('iid', list(range(256))),
              ('ood', list(range(256, 512))))
    mixtures, contrasts, lookup = [], [], {}
    for group, ordinals in groups:
        check()
        group_ids = [ids[i] for i in ordinals]
        for law in LAWS:
            for arm in ARMS:
                check()
                pmfs = [records[i]['laws'][law][arm]['payoff'] for i in ordinals]
                envelope = mixture.envelopes(pmfs, group_ids)
                scalar_means = {}
                for scalar in SCALARS:
                    check()
                    scalar_means[scalar] = directed_average(
                        [parsed[law][arm][scalar][i] for i in ordinals])
                # Different directed enclosures of the same mean must intersect.
                mlo, mhi = map(F, scalar_means['mean'])
                elo, ehi = map(F, envelope['reward_mean_interval'])
                need(max(mlo, elo) <= min(mhi, ehi), 'saved mean and full PMF mixture agree')
                item = dict(group=group, law=law, arm=arm, worlds=len(ordinals),
                    world_axis_sha256=axis_digest(group_ids), mixture=envelope,
                    saved_scalar_mean_intervals=scalar_means,
                    mean_of_world_cvar_is_not_pooled_cvar=True,
                    complete_state_count=sum(state_counts[i] for i in ordinals),
                    changed_actions_vs_parent=sum(records[i]['changed_actions'][arm] for i in ordinals))
                mixtures.append(item); lookup[(group, law, arm)] = item
        for law in LAWS:
            for family, pairs in (('primary', PRIMARY), ('secondary', SECONDARY)):
                for candidate, baseline in pairs:
                    check()
                    scalar_results = {}
                    for scalar in SCALARS:
                        scalar_results[scalar] = paired_scalar(
                            [parsed[law][candidate][scalar][i] for i in ordinals],
                            [parsed[law][baseline][scalar][i] for i in ordinals],
                            ordinals, check)
                    contrasts.append(dict(group=group, law=law, family=family,
                        candidate=candidate, baseline=baseline, worlds=len(ordinals),
                        world_axis_sha256=axis_digest(group_ids), scalar=scalar_results,
                        pooled_distribution=mixture.compare(
                            lookup[(group, law, candidate)]['mixture'],
                            lookup[(group, law, baseline)]['mixture'])))
    need(len(mixtures) == 30 and len(contrasts) == 42
         and sum(c['family'] == 'primary' for c in contrasts) == 18,
         'all fixed comparisons retained')
    check()
    return dict(schema='hepta.b49-fresh512-five-arm-statistics.v1', complete=True,
        world_axis=[dict(ordinal=i, case_id=ids[i], split=splits[i], states=state_counts[i])
                    for i in range(512)], world_axis_sha256=axis_digest(ids),
        arms=list(ARMS), laws=list(LAWS), mixtures=mixtures, contrasts=contrasts,
        counts=dict(worlds=512, iid=256, ood=256, mixtures=30, contrasts=42,
                    primary_contrasts=18, secondary_contrasts=24,
                    root_brier_scalars=5120, new_model_calls=0, new_graph_solves=0,
                    new_root_PMFs=0, random_draws=0),
        interpretation=dict(
            iid_is_domain_label_not_independence_proof=True,
            sampling='prospective within-domain draws without replacement; known history excluded',
            interval='1.96 sample standard error is a descriptive normal approximation only',
            primary_mean_interval_family=18,
            multiple_comparison_adjustment='none; no simultaneous/significance claim',
            total_reported_paired_scalar_intervals=336,
            paired_CVaR_scalar_interval='mean of per-world loss CVaR differences, not pooled CVaR',
            pooled_CVaR='directed128-bit envelope of the actual uniform PMF mixture',
            bad_world_mapping='negative_ordinals for mean/completion; positive_ordinals for loss CVaR/calls/fees/root_brier; recover all IDs from world_axis',
            continuation_and_first_hit_ordering='descriptive only',
            Brier='q*(1-p)^2+(1-q)*p^2 for one binary probability; law-conditional expected score',
            real_world_calibration_or_production_NDU_claimed=False,
            arm_selection_or_additional_training=False))
