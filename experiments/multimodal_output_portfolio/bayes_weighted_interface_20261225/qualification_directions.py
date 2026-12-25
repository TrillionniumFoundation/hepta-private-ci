"""Fixed full-graph directions, including joint mass and all returned pathways."""
from decimal import Decimal, localcontext
from joint_adjoint import mass_tangent, pullback, softmax_pullback
from qualification_reference import decimal_case, reference
from qualification_support import call, changed, fixture, mass_case, mass_direction


def directions(evaluation, bars):
    result = []
    joint = softmax_pullback(evaluation, bars)
    for y in range(3):
        for e in range(2):
            result.append((f'joint_logit_{y}_{e}', [(('joint_logits', y, e), 1)], joint[y][e]))
    for e in range(2):
        for a in range(3):
            result.append((f'output_logit_{e}_{a}', [(('children', e, 'logits', a), 1)], bars.output_logits[e][a]))
        for y in range(3):
            for a in range(3):
                result.append((f'reward_{e}_{y}_{a}', [(('children', e, 'rewards', y, a), 1)], bars.rewards[e][y][a]))
        result.append((f'future_fee_{e}', [(('children', e, 'future_fee'), 1)], bars.future_fees[e]))
    for i in range(8):
        result.append((f'preference_{i}', [(('preference_features', i), 1)], bars.preference_features[i]))
    result.append(('current_fee', [(('current_fee',), 1)], bars.current_fee))
    lookup = {row[0]: row for row in result}
    shared = [(( 'joint_logit_0_0', '.7'), ('preference_2', '-.3'), ('reward_1_2_0', '.4')),
              (('output_logit_1_0', '.6'), ('output_logit_1_1', '-.6'), ('joint_logit_2_1', '.2')),
              (('current_fee', '.6'), ('future_fee_0', '-.2'), ('preference_5', '.1')),
              (('reward_0_1_0', '.3'), ('reward_1_0_2', '-.2'), ('joint_logit_1_0', '.4'))]
    for i, terms in enumerate(shared):
        edits, derivative = [], 0.0
        for name, scale in terms:
            entry = lookup[name]
            edits.extend((path, Decimal(scale)*factor) for path, factor in entry[1])
            derivative += float(scale)*entry[2]
        result.append((f'shared_parameter_{i}', edits, derivative))
    if len(result) != 45:
        raise AssertionError('The fixed smooth parameter direction inventory changed')
    return result


def run(emit=lambda row: None):
    case = fixture()
    evaluation = call(case)
    bar = 1.25
    bars = pullback(evaluation, bar)
    records = []
    with localcontext() as context:
        context.prec = 130
        base = decimal_case(case)
        if abs(float(reference(base)['value'])-evaluation.value) > 4e-14:
            raise AssertionError('Independent full-law forward value differs')
        for name, edits, analytic in directions(evaluation, bars):
            for h in (Decimal('1e-5'), Decimal('5e-6')):
                positive, negative = base, base
                for path, factor in edits:
                    positive = changed(positive, path, h*factor)
                    negative = changed(negative, path, -h*factor)
                difference = Decimal('1.25')*(reference(positive)['value']-reference(negative)['value'])/(2*h)
                error = abs(float(difference)-analytic)/(1+abs(float(difference)))
                row = {'direction': name, 'step': str(h), 'analytic': analytic,
                       'independent_difference': str(difference), 'scaled_error': error}
                records.append(row)
                emit(row)
                if error > 5e-8:
                    raise AssertionError('Complete joint-law parameter VJP differs: '+name)
        mass_base = decimal_case(mass_case(case, evaluation.law))
        for index in range(5):
            direction = mass_direction(index, 5)
            analytic = mass_tangent(evaluation, bars, direction)
            for h in (Decimal('1e-5'), Decimal('5e-6')):
                positive, negative = mass_base, mass_base
                for y in range(3):
                    for e in range(2):
                        amount = Decimal(direction[y][e].numerator)/Decimal(direction[y][e].denominator)*h
                        positive = changed(positive, ('masses', y, e), amount)
                        negative = changed(negative, ('masses', y, e), -amount)
                difference = Decimal('1.25')*(reference(positive)['value']-reference(negative)['value'])/(2*h)
                error = abs(float(difference)-analytic)/(1+abs(float(difference)))
                row = {'direction': f'joint_mass_tangent_{index}', 'step': str(h),
                       'analytic': analytic, 'independent_difference': str(difference), 'scaled_error': error}
                records.append(row)
                emit(row)
                if error > 5e-8:
                    raise AssertionError('The normalized joint-mass tangent differs')
    if len(records) != 100:
        raise AssertionError('The fixed 50-direction, two-step inventory changed')
    return {'comparisons': records, 'maximum_scaled_error': max(r['scaled_error'] for r in records),
            'upstream_cotangent': bar, 'forward_value': evaluation.value,
            'cotangents': {'joint_logits': softmax_pullback(evaluation, bars), 'event': bars.event,
                'belief': bars.belief, 'output_logits': bars.output_logits, 'reward': bars.rewards,
                'preference': bars.preference_features, 'future_fee': bars.future_fees,
                'current_fee': bars.current_fee}}
