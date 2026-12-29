"""Independent saved-result arithmetic; no model/candidate import or H execution."""
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

ROOT = Path('/tmp/ndu_fold_wrapper_r338_282018')
summary = json.loads((ROOT / 'COUNTERFACTUAL_RESULT.json').read_bytes())
outer = json.loads((ROOT / 'OUTER_RESULT.json').read_bytes())
checks = 0

def require(value, label):
    global checks
    checks += 1
    if not value:
        raise AssertionError(label)

def near(a, b, tolerance=2e-12):
    return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= tolerance

def ratio(row):
    return Fraction(int(row['numerator']), int(row['denominator']))

def flow(v):
    e = math.exp(1 / 16)
    return 4 * e * v / (4 + (1 - e) * v)

require(summary['complete'] and outer['complete'], 'complete original outputs')
require(summary['first_error'] is None and not summary['cleanup_errors'], 'original error domain')
require(summary['model_forwards'] == summary['model_backwards'] == summary['training_entries'] == 0, 'no model entry')
require(summary['work']['counts']['rows'] == 384 and summary['work']['counts']['groups'] == 96, 'fixed result scope')
all_rows, rows_out = [], []
for snapshot in summary['snapshots']:
    pin = snapshot['file']
    raw = (ROOT / pin['name']).read_bytes()
    require(len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256'], 'physical snapshot pin')
    value = json.loads(raw)
    require(value['complete'] and len(value['rows']) == 64 and len(value['context_groups']) == 16, 'snapshot coverage')
    require(value['snapshot'] == snapshot['snapshot'] and value['splits'] == snapshot['splits'], 'full-to-summary join')
    require(len({(r['context'], r['observed_mode']) for r in value['rows']}) == 64, 'unique request identities')
    for row in value['rows']:
        require(row['status'] == 'COMPLETE' and row['stage'] == 'complete', 'complete request')
        require(not row['primary_root_weights_renormalized'], 'original raw root weights')
        require(row['ndu_reconstruction_absolute_error'] <= 2e-11 and row['rn_reconstruction_absolute_error'] <= 2e-11, 'original value reconstruction')
        moved = sum((Fraction(pair['moved_probability']) for pair in row['dominance_pairs']), Fraction(0))
        require(moved == ratio(row['p_dom_exact_stored_mass']), 'exact moved mass')
        require(moved / 64 == ratio(row['analytic_lower_bound_expression']['coefficient']), 'exact theorem coefficient')
        bound = float(moved / 64) * math.exp(-1 / 16)
        require(near(bound, row['analytic_bound_float_estimate']), 'bound estimate')
        terms = []
        for child, pair in zip(row['child_nodes'], row['dominance_pairs']):
            require(pair['hidden_mse_difference'] == pair['bounded_loss_difference'] == 0, 'exact quality invariance')
            require(child['first_action'] == pair['first_action'], 'ordered child join')
            require(child['stop_minus_dominated_action'] >= 1 / 64 - 2e-12, 'terminal action dominance')
            before, after = child['conditional_law'], child['counterfactual_conditional_law']
            k = row['observed_mode'] + 1
            require(near(after[0], before[0] + before[k]) and after[k] == 0, 'conditional probability fold')
            require(all(after[j] == before[j] for j in range(1, 5) if j != k), 'other actions unchanged')
            require(near(child['counterfactual_child_value'] - child['original_child_value'], before[k] * child['stop_minus_dominated_action']), 'local linear expectation gain')
            terms.append(child['root_group_mass'] * (flow(child['counterfactual_child_value']) - flow(child['original_child_value'])))
        require(near(math.fsum(terms), row['counterfactual_gain']), 'independent nonlinear root gain')
        require(near(row['counterfactual_ndu'] - row['reconstructed_ndu'], row['counterfactual_gain']), 'reported difference')
        require(row['counterfactual_gain'] >= bound - 2e-11, 'theorem lower bound diagnostic')
        require(row['negative_float_gain'] == (row['counterfactual_gain'] < 0), 'retain negative flag')
        all_rows.append(row)
    for group in value['context_groups']:
        subset = [r for r in value['rows'] if r['context'] == group['context'] and r['split'] == group['split']]
        require(len(subset) == 4 and {r['observed_mode'] for r in subset} == {0, 1, 2, 3}, 'context grouping')
        require(all(near(math.fsum(r[key] for r in subset) / 4, mean) for key, mean in group['means'].items()), 'all context means')
    for split in ('train', 'eval'):
        subset = [r for r in value['rows'] if r['split'] == split]
        means = value['splits'][split]['means']
        require(len(subset) == 32, 'split domain')
        require(all(near(math.fsum(r[key] for r in subset) / 32, mean) for key, mean in means.items()), 'all split means')
        rows_out.append({'snapshot': snapshot['snapshot']['label'], 'split': split, **means})

report = {'schema': 'ndu.saved-fold.root-independent-result-review.v1', 'complete': True,
    'checks_passed': checks, 'requests': len(all_rows), 'snapshots': len(summary['snapshots']),
    'maximum_ndu_reconstruction_error': max(r['ndu_reconstruction_absolute_error'] for r in all_rows),
    'maximum_rn_reconstruction_error': max(r['rn_reconstruction_absolute_error'] for r in all_rows),
    'minimum_gain_minus_bound': min(r['counterfactual_gain'] - r['analytic_bound_float_estimate'] for r in all_rows),
    'negative_gain_rows': sum(r['counterfactual_gain'] < 0 for r in all_rows),
    'means': rows_out, 'model_entries': 0, 'candidate_imports': 0,
    'scope': 'Independent output joins, exact moved probability and theorem coefficient, nonlinear root gain and group means; original input verification is linked by frozen analyzer read records.',
    'rounded_float_lower_bound_is_a_formal_numeric_proof': False}
with (ROOT / 'ROOT_ARITHMETIC_REVIEW.json').open('x') as handle:
    json.dump(report, handle, sort_keys=True, ensure_ascii=True, allow_nan=False, indent=2)
    handle.write('\n')
print(json.dumps({k: report[k] for k in report if k != 'means'}, sort_keys=True))
