"""Rare marginals and dominant-logit derivatives against 400-digit differences."""
import copy
from decimal import Decimal, localcontext
import math
from joint_adjoint import pullback, softmax_pullback
from qualification_reference import decimal_case, reference
from qualification_support import call, changed, fixture


def rare_case(event, single):
    case = copy.deepcopy(fixture())
    if single:
        case['target_ids'] = ('target0',)
        case['joint_logits'], case['mask'] = ((0.0, 0.0),), ((True, True),)
        case['children'] = tuple({'event_id': label, 'target_ids': ('target0',),
            'output_ids': ('emit0', 'emit1'), 'logits': (0.0, 0.0),
            'rewards': ((reward, reward),), 'future_fee': 0.0}
            for label, reward in (('minus', .2), ('plus', .8)))
    case['joint_logits'] = tuple(tuple(v-(550.0 if e == event else 0.0)
                                       for e, v in enumerate(row)) for row in case['joint_logits'])
    return case


def run(emit=lambda row: None):
    rows, cases, lost_center = [], [], []
    with localcontext() as context:
        context.prec = 440
        for single in (False, True):
            for rare_event in (0, 1):
                case = rare_case(rare_event, single)
                result = call(case)
                bars = pullback(result)
                analytic = softmax_pullback(result, bars)
                if (float(result.law.marginal(1-rare_event)) != 1.0
                        or not float(result.law.marginal(rare_event)) > 0
                        or result.step.probability_derivative is None):
                    raise AssertionError('The fixed rare-tail fixture lost a supported event')
                base = decimal_case(case)
                for y in range(len(case['target_ids'])):
                    for e in range(2):
                        for h in (Decimal('1e-12'), Decimal('5e-13')):
                            positive = changed(base, ('joint_logits', y, e), h)
                            negative = changed(base, ('joint_logits', y, e), -h)
                            exact = (reference(positive, 400)['value']-
                                     reference(negative, 400)['value'])/(2*h)
                            relative = abs(Decimal.from_float(analytic[y][e])-exact)/max(abs(exact), Decimal('1e-290'))
                            row = {'single_target': single, 'rare_event': rare_event,
                                'coordinate': [y, e], 'step': str(h), 'analytic': analytic[y][e],
                                'decimal_difference': str(exact), 'relative_error': str(relative)}
                            rows.append(row)
                            emit(row)
                            if exact == 0 or analytic[y][e] == 0 or relative > Decimal('5e-10'):
                                raise AssertionError('A rare complete softmax derivative was lost')
                if single and rare_event == 0:
                    g = bars.joint_table()[0]
                    masses = tuple(float(x) for x in result.law.masses[0])
                    naive = masses[1]*(g[1]-math.fsum(m*g0 for m, g0 in zip(masses, g)))
                    if naive != 0 or analytic[0][1] == 0:
                        raise AssertionError('The dominant-minus-mean negative control is not exposed')
                    lost_center.append({'naive_dominant_logit': naive, 'complete_dominant_logit': analytic[0][1]})
                cases.append({'single_target': single, 'rare_event': rare_event,
                              'exact_marginals': [str(result.law.marginal(e)) for e in range(2)],
                              'float_marginals': [float(result.law.marginal(e)) for e in range(2)],
                              'joint_logit_gradient': analytic})
    if len(rows) != 32 or len(lost_center) != 1:
        raise AssertionError('The frozen rare comparison inventory changed')
    return {'comparisons': rows, 'cases': cases, 'dominant_center_negative_control': lost_center,
            'ordinary_f64_forward_difference_is_not_used_to_resolve_rare_gradients': True}
