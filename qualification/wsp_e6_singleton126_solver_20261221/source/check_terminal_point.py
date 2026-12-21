"""One returned real F64 vector, original exact gates; no F32 or model generation."""
from fractions import Fraction as F
import numpy as np
import exact_shared_final
import load_shared_problem as common


def check(compiled, selected, values, count, save, event, budget):
    if len(values) != 147 or not all(np.isfinite(float(x)) for x in values):
        return dict(checked=False, weak_pass=False, strict_pass=False,
                    reason='terminal_x_not_complete_finite_F64')
    q = [F.from_float(float(x)) for x in values]
    count['terminal_finite_point_checks_started'] = 1
    event('REAL_TERMINAL_POINT_EXACT_CHECK_INTENT', maximum_points=1)
    theta = np.concatenate([np.asarray(values, dtype='<f8'), compiled['theta0'][147:]]).astype('<f8')
    original = exact_shared_final.check(compiled, theta, count, budget)
    save('TERMINAL_ORIGINAL_EXACT_CHECK.json', original)
    box = [abs(x-p) <= compiled['halfside'] for x, p in zip(q, compiled['parent_exact'][:147])]
    count['terminal_original_outer_box_checks'] = 147
    weak_failed, strict_failed, residuals, forms = [], [], [], []
    for gi, group in enumerate(selected['groups']):
        budget('terminal_selected_group', gi)
        scores = dict(group['fixed'])
        used = sorted({a for item in group['comparisons'] for a in (item['target'], item['competitor'])
                       if a in (1, 2, 3)})
        for action in used:
            count['selected_point_forms_started'] = count.get('selected_point_forms_started', 0) + 1
            score = common.dot(group['h'], q[49*(action-1):49*action])
            scores[action] = score
            forms.append(dict(group=group['group'], action=action, exact_score=str(score)))
            count['selected_point_forms_completed'] = count.get('selected_point_forms_completed', 0) + 1
            count['selected_point_coefficient_products'] = count.get('selected_point_coefficient_products', 0) + 49
        for item in group['comparisons']:
            difference = scores[item['target']] - scores[item['competitor']]
            weak = difference >= 0
            strict = difference > 0 if item['strict'] else weak
            identity = dict(group=item['group'], target=item['target'], competitor=item['competitor'],
                            strict=item['strict'], margin_exact=str(difference), weak_pass=weak, strict_pass=strict)
            residuals.append(identity)
            if not weak:
                weak_failed.append(identity)
            if not strict:
                strict_failed.append(identity)
            count['terminal_selected_pairwise_checks'] = count.get('terminal_selected_pairwise_checks', 0) + 1
        event('REAL_TERMINAL_SELECTED_GROUP_COMPLETED', group=group['group'])
    if len(residuals) != 479 or count.get('selected_point_coefficient_products', 0) > 126*3*49:
        raise ValueError('complete bounded selected-point exact readout')
    passed_original = original['passed'] and all(box)
    result = dict(checked=True, weak_pass=passed_original and not weak_failed,
                  strict_pass=passed_original and not strict_failed,
                  original46686_pass=original['passed'], original147_box_pass=all(box),
                  original_box_failed_coordinates=[i for i, flag in enumerate(box) if not flag],
                  selected_weak_failed_count=len(weak_failed), selected_strict_failed_count=len(strict_failed),
                  complete_selected_pairwise_count=479, only126_necessary_groups_checked=True,
                  full_state_safe_action_qualification=False, F32_candidate_generated=False,
                  actual_head_or_NDU_qualification=False)
    save('TERMINAL_SELECTED_EXACT_CHECK.private.json.gz',
         dict(summary=result, forms=forms, comparisons=residuals))
    count['terminal_finite_point_checks_completed'] = 1
    event('REAL_TERMINAL_POINT_EXACT_CHECK_COMPLETED', weak_pass=result['weak_pass'], strict_pass=result['strict_pass'])
    return result
