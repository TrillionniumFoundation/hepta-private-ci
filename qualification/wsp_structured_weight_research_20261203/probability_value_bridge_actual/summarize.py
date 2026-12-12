"""Fixed descriptive aggregation of the completed, already retained experiment."""
import time
start, wall = time.process_time(), time.monotonic()
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).parent
SOURCE_RESULT_SHA = 'fc731426a810c58be5fe935f0809f4e4e481cf0f67e1e6191bc8db668446442c'


def value(x):
    return F(int(x['numerator_hex'], 16), int(x['denominator_hex'], 16))


def packed(x):
    return {'numerator_hex': format(x.numerator, 'x'), 'denominator_hex': format(x.denominator, 'x'), 'approx': float(x)}


raw = (ROOT/'actual_v1/RESULT.json').read_bytes()
assert hashlib.sha256(raw).hexdigest() == SOURCE_RESULT_SHA
r = json.loads(raw)
cost_raw = (ROOT/'owner_v1/EXTERNAL_COST.json').read_bytes()
cost = json.loads(cost_raw)
assert cost['status'] == 'COMPLETE_WITHIN_BUDGET' and cost['child_artifacts']['RESULT.json']['sha256'] == SOURCE_RESULT_SHA
worlds = r['worlds']
policies = ('ORIGINAL/KEEP', 'ORIGINAL/SEALED_DIRECT', 'ORIGINAL/SEALED_BP_RAW_DESCRIPTIVE', 'ZERO_CHARGES/KEEP')
summary = {'source_result_sha256': SOURCE_RESULT_SHA, 'source_cost_sha256': hashlib.sha256(cost_raw).hexdigest(),
           'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'work': r['work'], 'cost': cost,
           'worlds': 16, 'states': 8688, 'exact_nonunit_rows': sum(w['nonunit_exact_rows'] for w in worlds),
           'continuation_rows': sum(w['continuation_rows'] for w in worlds),
           'maximum_exact_mass_defect': packed(max(value(w['epsilon']) for w in worlds)),
           'maximum_Delta6': packed(max(value(w['Delta_0_through_6'][6]) for w in worlds)),
           'maximum_observed_state_discrepancy': packed(max(value(w['policy_results'][p]['maximum_all_state_absolute_normalization_change']) for w in worlds for p in policies)),
           'policies': {}, 'comparisons': {}, 'per_world': []}
for p in policies:
    weighted = [value(w['policy_results'][p]['root_weighted']) for w in worlds]
    normalized = [value(w['policy_results'][p]['root_normalized']) for w in worlds]
    summary['policies'][p] = {'weighted_root_mean': packed(sum(weighted, F())/16),
        'normalized_root_mean': packed(sum(normalized, F())/16),
        'maximum_absolute_root_shift': packed(max(abs(a-b) for a, b in zip(weighted, normalized))),
        'weighted_normalized_different_states': sum(w['policy_results'][p]['states_changed_by_normalization'] for w in worlds)}
    if p == policies[0]:
        continue
    cs = [w['comparisons'][p] for w in worlds]
    comparison = {}
    for suffix in ('weighted', 'normalized'):
        gains = [value(c['root_gain_'+suffix]) for c in cs]
        comparison[suffix] = {'root_gain_mean': packed(sum(gains, F())/16),
            'roots_improved_equal_worse': [sum(g > 0 for g in gains), sum(g == 0 for g in gains), sum(g < 0 for g in gains)],
            'negative_states': sum(c['negative_states_'+suffix] for c in cs),
            'strictly_positive_states': sum(c['strictly_positive_states_'+suffix] for c in cs),
            'minimum_state_gain': packed(min(value(c['minimum_delta_'+suffix]) for c in cs))}
    comparison['weighted_nonnegative_to_normalized_negative_states'] = sum(len(c['weighted_nonnegative_became_normalized_negative']) for c in cs)
    comparison['weighted_positive_to_normalized_nonpositive_states'] = sum(len(c['weighted_positive_became_normalized_nonpositive']) for c in cs)
    summary['comparisons'][p] = comparison
for w in worlds:
    summary['per_world'].append({'world': w['world'], 'states': w['states'],
        'epsilon': packed(value(w['epsilon'])), 'Delta6': packed(value(w['Delta_0_through_6'][6])),
        'nonunit_rows': w['nonunit_exact_rows'], 'rows': w['continuation_rows'],
        'mean_values_not_new_policy_selection': True})
summary['aggregation_CPU_seconds_before_write'] = time.process_time()-start
summary['aggregation_wall_seconds_before_write'] = time.monotonic()-wall
summary['new_DP_or_model_evaluations'] = 0
summary['scope'] = 'Descriptive aggregation of all four predeclared policies and both laws, without ranking-based selection or newly measured model values.'
with (ROOT/'SUMMARY.json').open('x') as stream:
    json.dump(summary, stream, indent=2, sort_keys=True, allow_nan=False)
    stream.write('\n')
print(json.dumps({k: v for k, v in summary.items() if k not in ('cost', 'per_world')}, sort_keys=True))
