"""Post-hoc finite-world sensitivity and extra-cost certificates, no new inference."""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).parent
RADII = (F(0), F(1, 64), F(1, 32), F(1, 16), F(1, 8), F(1, 4), F(1, 2), F(1))


def down(value):
    result = float(value)
    if F(result) > value:
        result = math.nextafter(result, -math.inf)
    assert F(result) <= value
    return result


def ratio(value):
    return [str(value.numerator), str(value.denominator)]


def certificate(values, radius):
    """Exact primal and dual for a uniform center with at least one zero gain."""
    assert values and min(values) == 0 and 0 <= radius <= 1
    n = len(values)
    mass = F(1, n)
    center = [mass] * n
    q = center.copy()
    recipient = values.index(F(0))
    order = sorted(range(n), key=lambda i: (-values[i], i))
    remaining = radius
    threshold = max(values) if radius == 0 else F(0)
    for i in order:
        if values[i] == 0 or remaining == 0:
            break
        amount = min(mass, remaining)
        q[i] -= amount
        q[recipient] += amount
        remaining -= amount
        threshold = values[i] if remaining == 0 else F(0)
    primal = sum((q[i] * values[i] for i in range(n)), F(0))
    nominal = sum(values, F(0)) / n
    dual = nominal - radius * threshold - sum((max(F(0), v - threshold) for v in values), F(0)) / n
    tv = sum((abs(q[i] - center[i]) for i in range(n)), F(0)) / 2
    assert min(q) >= 0 and sum(q, F(0)) == 1 and tv <= radius
    assert 0 <= primal == dual <= nominal
    return {
        'world_tv_radius': ratio(radius),
        'worst_expected_gross_gain': ratio(primal),
        'downward_binary64_extra_cost_ceiling': down(primal),
        'primal_distribution': [ratio(v) for v in q],
        'actual_tv': ratio(tv),
        'dual_threshold': ratio(threshold),
        'exact_primal_dual_equality': True,
    }


def main():
    source = HERE / 'NATIVE_GAIN_OBSERVATIONS.private.json'
    source_bytes = source.read_bytes()
    data = json.loads(source_bytes)
    groups = defaultdict(list)
    for row in data:
        key = row['domain'], row['posterior_radius'], row['transition_radius']
        groups[key].append((row['ordinal'], F(row['native_root_lower'])))
    assert len(groups) == 42 and len(data) == 2688
    results = []
    for (domain, posterior_radius, transition_radius), pairs in sorted(groups.items()):
        pairs.sort()
        assert len(pairs) == 64 and len({i for i, _ in pairs}) == 64
        values = [v for _, v in pairs]
        assert min(values) == 0
        positive = sum(v > 0 for v in values)
        rows = [certificate(values, radius) for radius in RADII]
        positive_mass = F(positive, len(values))
        assert F(*map(int, certificate(values, positive_mass)['worst_expected_gross_gain'])) == 0
        results.append({'domain': domain, 'posterior_radius': posterior_radius,
                        'transition_radius': transition_radius,
                        'world_ordinals': [i for i, _ in pairs],
                        'positive_worlds': positive,
                        'minimum_tv_to_zero_gross_bound': ratio(positive_mass),
                        'certificates': rows})
    report = {
        'schema': 'hepta.world-shift-cost-sensitivity.v2',
        'status': 'PASS_EXACT_FINITE_WORLD_PRIMAL_DUAL',
        'source_sha256': hashlib.sha256(source_bytes).hexdigest(),
        'analysis_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'worlds': 128, 'condition_groups': len(groups),
        'primal_dual_equalities': sum(len(r['certificates']) for r in results),
        'new_forward_passes': 0, 'new_random_worlds': 0, 'training_steps': 0,
        'post_hoc_diagnostic': True, 'production_adoption': False,
        'cost_semantics': 'A uniform per-episode incremental cost measured in the same utility units. Net lower bound is the gross bound minus that cost. No CPU-time-to-utility conversion is asserted.',
        'world_law_semantics': 'Declared TV ball around the uniform distribution of 64 already-disclosed worlds in each domain. This is a sensitivity calculation, not calibration of future market probabilities.',
        'arbitrary_future_world_law_gross_lower_bound': 0,
        'positive_extra_cost_universally_covered': False,
        'results': results,
    }
    target = HERE / 'WORLD_SHIFT_COST_CERTIFICATES_v2.private.json'
    with target.open('x') as f:
        json.dump(report, f, indent=2)
        f.write('\n')
    display = []
    for r in results:
        if (r['posterior_radius'], r['transition_radius']) not in ((0, 0), (1/256, 1/256)):
            continue
        display.append({k: r[k] for k in ('domain', 'posterior_radius', 'transition_radius', 'positive_worlds', 'minimum_tv_to_zero_gross_bound')} |
                       {'cost_ceilings': [(x['world_tv_radius'], x['downward_binary64_extra_cost_ceiling']) for x in r['certificates']]})
    print(json.dumps({'status': report['status'], 'primal_dual_equalities': report['primal_dual_equalities'], 'selected': display}))


if __name__ == '__main__':
    main()
