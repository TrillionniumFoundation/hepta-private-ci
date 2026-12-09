"""Read-only finite-family proof over already consumed, saved predictions."""
import argparse
import hashlib
import json
import tarfile
from pathlib import Path

EXPECTED_ARCHIVE_SHA256 = '87ca4efaa71e1285c924369deea242a02640d13158a6e7f162374f5859e5ac8d'
MEMBER = 'final-attempt-v1/final/evaluations/final-intact/RESULT.json'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Assertions are required; do not use -O/PYTHONOPTIMIZE')
    archive_bytes = args.archive.read_bytes()
    assert hashlib.sha256(archive_bytes).hexdigest() == EXPECTED_ARCHIVE_SHA256
    with tarfile.open(args.archive, 'r:gz') as archive:
        raw_predictions = archive.extractfile(MEMBER).read()
    rows = json.loads(raw_predictions)['predictions']
    assert len(rows) == 3823
    assert [row['index'] for row in rows] == list(range(len(rows)))
    old = [r for r in rows if r['actual'] < 5]
    new = [r for r in rows if r['actual'] >= 5]
    assert len(old) == 1921 and len(new) == 1902
    assert all(row['parent'] != row['actual'] for row in new)
    danger = [r for r in old if r['parent'] == r['actual'] and r['child'] != r['actual']]
    helpful_new = [r for r in new if r['child'] == r['actual']]
    required_new = (4 * len(new) + 4) // 5
    largest_danger = max(danger, key=lambda r: int(r['route_margin_q24']))
    danger_bound = int(largest_danger['route_margin_q24'])
    new_under_zero = sum(int(r['route_margin_q24']) > danger_bound for r in helpful_new)
    ordered = sorted(helpful_new, key=lambda r: int(r['route_margin_q24']), reverse=True)
    kth = ordered[required_new - 1]
    cutoff = int(kth['route_margin_q24'])
    mandatory_danger = [r for r in danger if int(r['route_margin_q24']) >= cutoff]
    # Independent direct enumeration: all distinct strict-threshold selection sets.
    margins = sorted({int(r['route_margin_q24']) for r in rows})
    partitions = [margins[0] - 1, *margins]
    maximum_new_zero = 0
    minimum_old_required_new = None
    jointly_feasible = 0
    for threshold in partitions:
        old_regressions = sum(
            r['parent'] == r['actual'] and
            (r['child'] if int(r['route_margin_q24']) > threshold else r['parent']) != r['actual']
            for r in old
        )
        new_correct = sum(
            (r['child'] if int(r['route_margin_q24']) > threshold else r['parent']) == r['actual']
            for r in new
        )
        if old_regressions == 0:
            maximum_new_zero = max(maximum_new_zero, new_correct)
        if new_correct >= required_new:
            minimum_old_required_new = old_regressions if minimum_old_required_new is None else min(minimum_old_required_new, old_regressions)
        jointly_feasible += old_regressions == 0 and new_correct >= required_new
    assert maximum_new_zero == new_under_zero == 239
    assert minimum_old_required_new == len(mandatory_danger) == 49
    assert jointly_feasible == 0
    assert len(danger) == 108 and len(helpful_new) == 1690
    report = {
        'schema': 'hepta.calibrated-router.consumed-prediction-threshold-family-review.v1',
        'source_main': '7b19b2269f57776d464d0f5364dd601a2765ba2b',
        'archive_sha256': EXPECTED_ARCHIVE_SHA256,
        'prediction_member': MEMBER,
        'prediction_member_sha256': hashlib.sha256(raw_predictions).hexdigest(),
        'scope': 'Fixed saved parent/child predictions and one-dimensional strict margin threshold on this already consumed final sample only.',
        'rule': 'choose child iff route_margin_q24 > threshold_q24; otherwise choose parent',
        'old_rows': len(old), 'new_rows': len(new),
        'old_parent_correct_child_wrong': len(danger),
        'new_child_correct': len(helpful_new),
        'new_parent_correct': 0,
        'required_new_correct': required_new,
        'zero_old_regressions_requires_threshold_at_least': danger_bound,
        'max_new_correct_subject_to_zero_old_regressions': new_under_zero,
        'required_new_kth_largest_helpful_margin_q24': cutoff,
        'min_old_regressions_subject_to_required_new_correct': len(mandatory_danger),
        'largest_danger_witness': largest_danger,
        'required_new_rank_witness': kth,
        'unavoidable_old_regression_indices_at_new_gate': sorted(r['index'] for r in mandatory_danger),
        'direct_enumeration': {'distinct_partitions_checked': len(partitions), 'jointly_feasible_partitions': jointly_feasible, 'max_new_at_zero_old': maximum_new_zero, 'min_old_at_required_new': minimum_old_required_new},
        'native_model_executions': 0, 'training_fits': 0, 'selected_candidate_changed': False,
        'post_final_policy_applied': False, 'new_untouched_holdout': False,
        'original_result_modified': False,
        'generalization_or_universal_cell_impossibility_claim': False,
    }
    rendered = json.dumps(report, indent=2, sort_keys=True) + '\n'
    with args.output.open('x') as destination:
        destination.write(rendered)
    print(json.dumps({k: report[k] for k in ['old_rows','new_rows','required_new_correct','max_new_correct_subject_to_zero_old_regressions','min_old_regressions_subject_to_required_new_correct','direct_enumeration']}, indent=2))

if __name__ == '__main__':
    main()
