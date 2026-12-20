"""Finite deterministic controls. No external calls, hidden models or RNG."""

from itertools import combinations, product
import json
from math import comb

from stratified import lower, region


def exact_controls():
    # Unstratified instance: the first bad total is 18.
    one = region((48,), (6,), (0,), (1,), 1, 20)
    assert 20 * comb(30, 6) <= comb(48, 6) < 20 * comb(31, 6)
    assert one == tuple((x,) for x in range(18))
    simple = lower(one, ([(7, 16)] * 42,), 12)
    assert simple == 10

    # At K=3 the tail is 3/15 exactly; exclude ties at alpha=1/5.
    counts = region((6,), (2,), (0,), (1,), 1, 5)
    assert counts == ((0,), (1,), (2,))
    role = lower(counts, ([(10, 12)] * 2,), 2)
    pool = lower(counts, ([(10, 12)] * 4,), 4)
    assert role == -6 and pool == 12

    # One zero-weight stratum, one informative stratum, one unsampled stratum.
    possible = region((3, 2, 2), (1, 1, 0), (0, 0, 0), (0, 2, 1), 1, 2)
    assert possible == tuple(product(range(3), (0,), range(3)))
    return {'single_layer_upper': 17, 'single_layer_net_floor': simple,
            'pooled_positive_both_roles_negative': [pool, role, role],
            'weight_zero_and_unsampled_residual_vectors': possible}


def exhaustive():
    strata = ((0, 1, 2, 3, 4), (5, 6, 7, 8))
    lengths = (1, 2, 3, 1, 2, 1, 2, 3, 1)
    all_draws = tuple(product(*(tuple(combinations(g, 2)) for g in strata)))
    regions = {k: region((5, 4), (2, 2), k, (2, 1), 1, 20)
               for k in product(range(3), repeat=2)}
    assert len(all_draws) == 60

    # Each label pattern has exactly 60 equiprobable draws. Check all
    # simultaneous comparisons by a brute-force enumeration of assignments.
    # No hidden label is passed to the lower-bound calculation.
    policy_count = 0
    records = [[0, 0, 0] for _ in range(512)]
    totals = {'pooled_allowed_role_floor_nonpositive': 0,
              'pool_and_both_role_floors_positive': 0,
              'pool_positive_regardless_of_roles': 0}
    for draw in all_draws:
        inspected = set(draw[0] + draw[1])
        charges = [1 + 2 * sum(i % 2 == r for i in inspected) for r in range(2)]
        charges.append(sum(charges))
        remaining = tuple(i for i in range(9) if i not in inspected)
        assert len(remaining) == 5
        bounds = {}
        for bits in range(32):
            selected = tuple(i for j, i in enumerate(remaining) if bits & (1 << j))
            for k, possible in regions.items():
                floors = []
                for r in range(3):
                    rows = [[(7 * lengths[i], 16 * lengths[i]) for i in layer
                             if i in selected and (r == 2 or i % 2 == r)] for layer in strata]
                    floors.append(lower(possible, rows, charges[r]))
                assert floors[2] >= floors[0] + floors[1]
                bounds[k, bits] = selected, floors
        for pattern, report in enumerate(records):
            errors = {i for i in range(9) if pattern & (1 << i)}
            k = tuple(len(set(group) & errors) for group in draw)
            residual = tuple(len((set(g) - inspected) & errors) for g in strata)
            missed = residual not in regions[k]
            violation = bad_release = False
            for bits in range(32):
                selected, floors = bounds[k, bits]
                actual = [-charges[0], -charges[1]]
                for i in selected:
                    actual[i % 2] += lengths[i] * (-9 if i in errors else 7)
                actual.append(sum(actual))
                violation |= any(y < bound for y, bound in zip(actual, floors, strict=True))
                bad_release |= any(y <= 0 < bound for y, bound in zip(actual, floors, strict=True))
                totals['pool_positive_regardless_of_roles'] += int(floors[2] > 0)
                totals['pooled_allowed_role_floor_nonpositive'] += int(floors[2] > 0 >= min(floors[:2]))
                totals['pool_and_both_role_floors_positive'] += int(min(floors) > 0)
                policy_count += 1
            assert bad_release <= violation <= missed
            report[0] += int(missed)
            report[1] += int(violation)
            report[2] += int(bad_release)
    worst = [max(v) for v in zip(*records, strict=True)]
    assert all(20 * x <= len(all_draws) for x in worst)
    assert policy_count == 512 * 60 * 32
    return {'columns': ['joint_region_missed', 'any_endpoint_or_subset_below_floor',
                        'any_strict_positive_floor_but_nonpositive_actual'],
            'risk_denominator_per_fixed_pattern': len(all_draws),
            'max_counts_over_fixed_patterns': worst, 'label_patterns': len(records),
            'joint_subset_comparisons': policy_count, 'individual_endpoint_comparisons': policy_count * 3,
            'policy_draw_pattern_counts_not_independent_tasks': totals,
            'counts_by_label_pattern_integer_0_through_511': records}


if __name__ == '__main__':
    print(json.dumps({'schema': 'hepta.fixed_cluster_stratified_controls.v1',
                      'hand_checks': exact_controls(), 'finite_population': exhaustive(),
                      'new_experiments_with_users_or_models': 0}, separators=(',', ':')))
