"""Fixed labels, absent branches, complete unknown-target credit and refusals."""
import copy
from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction
from unittest.mock import patch
import joint_forward
from joint_adjoint import mass_tangent, pullback, softmax_pullback
from joint_numerics import product, total
from joint_types import ConditionalTerminal, JointLaw, from_logits
from qualification_reference import decimal_case, reference
from qualification_support import call, changed, fixture, mass_case, mass_direction


def refusals():
    case = fixture()
    base = call(case)
    children = tuple(t.terminal for t in base.terminals)
    feature = base.features
    fixed = JointLaw(base.law.target_ids, base.law.masses)
    endpoint = JointLaw(base.law.target_ids, tuple((b, Fraction(0)) for b in base.law.posterior(0)))
    endpoint_value = joint_forward.evaluate(endpoint, (children[0], None), feature, .04)
    endpoint_bars = pullback(endpoint_value)
    fixed_value = joint_forward.evaluate(fixed, children, feature, .04)
    one = ('target0',)
    tiny = Fraction(1, 2**1000)
    invalid = [
        ('negative_mass', lambda: JointLaw(one, ((Fraction(-1, 10), Fraction(11, 10)),))),
        ('unnormalized_mass', lambda: JointLaw(one, ((Fraction(2, 5), Fraction(2, 5)),))),
        ('lost_float_tail_contract', lambda: JointLaw(one, ((1.0, 1e-250),))),
        ('below_registered_mass_floor', lambda: JointLaw(one, ((tiny, 1-tiny),))),
        ('duplicate_target_ids', lambda: JointLaw(('a', 'a'), ((Fraction(1, 2), 0), (0, Fraction(1, 2))))),
        ('wrong_mass_layout', lambda: JointLaw(one, ((Fraction(1),),))),
        ('unknown_law_kind', lambda: JointLaw(one, ((Fraction(1), 0),), 'hidden_target')),
        ('empty_support_mask', lambda: from_logits(one, ((0.0, 0.0),), ((False, False),))),
        ('nonboolean_mask', lambda: from_logits(one, ((0.0, 0.0),), ((1, True),))),
        ('nonfinite_joint_logit', lambda: from_logits(one, ((float('nan'), 0.0),))),
        ('out_of_range_joint_logit', lambda: from_logits(one, ((601.0, 0.0),))),
        ('private_event_label', lambda: replace(children[0], event_id='private_noise')),
        ('duplicate_output_ids', lambda: replace(children[0], output_ids=('a', 'a', 'b'))),
        ('nonfinite_reward', lambda: replace(children[0], rewards=((float('nan'), .2, .3),)*3)),
        ('out_of_range_reward', lambda: replace(children[0], rewards=((1.1, .2, .3),)*3)),
        ('out_of_range_output_logit', lambda: replace(children[0], logits=(5.0, .2, .3))),
        ('out_of_range_future_fee', lambda: replace(children[0], future_fee=.2)),
        ('nonfinite_preference', lambda: joint_forward.evaluate(base.law, children, (float('nan'),)*8)),
        ('wrong_preference_extent', lambda: joint_forward.evaluate(base.law, children, (0.0,)*7)),
        ('negative_current_fee', lambda: joint_forward.evaluate(base.law, children, feature, -.1)),
        ('child_target_order', lambda: joint_forward.evaluate(base.law,
             (replace(children[0], target_ids=tuple(reversed(base.law.target_ids))), children[1]), feature)),
        ('swapped_event_labels', lambda: joint_forward.evaluate(base.law, tuple(reversed(children)), feature)),
        ('missing_positive_child', lambda: joint_forward.evaluate(base.law, (children[0], None), feature)),
        ('ghost_zero_event_child', lambda: joint_forward.evaluate(endpoint, children, feature)),
        ('realized_hidden_target_argument', lambda: joint_forward.evaluate(base.law, children, feature, realized_target=0))]
    rejected = []

    def reject(name, function):
        try:
            function()
        except (ValueError, TypeError, FloatingPointError):
            rejected.append(name)
        else:
            raise AssertionError('An invalid fixed contract was accepted: '+name)

    with patch.object(joint_forward, 'terminal_tape', side_effect=AssertionError('Terminal evaluated before refusal')):
        for name, function in invalid:
            reject(name, function)
    preterminal = len(rejected)
    other = joint_forward.evaluate(base.law, children, feature, .04)
    bad_direction = ((Fraction(1), Fraction(0)),)*3
    missing_direction = ((Fraction(-1), Fraction(1)), (Fraction(0), Fraction(0)), (Fraction(0), Fraction(0)))
    later = [
        ('different_tape_same_law', lambda: softmax_pullback(other, pullback(base))),
        ('nonnormalized_tangent', lambda: mass_tangent(base, pullback(base), bad_direction)),
        ('missing_event_tangent', lambda: mass_tangent(endpoint_value, endpoint_bars, missing_direction)),
        ('logit_gradient_without_logits', lambda: softmax_pullback(fixed_value, pullback(fixed_value))),
        ('nonfinite_upstream_cotangent', lambda: pullback(base, float('inf'))),
        ('explicit_product_underflow', lambda: product(1e-250, 1e-250)),
        ('mismatched_cached_logit_law', lambda: replace(base.law, logits=changed(base.law.logits, (0, 0), .001)))]
    for name, function in later:
        reject(name, function)
    if len(rejected) != 32 or preterminal != 25:
        raise AssertionError('The frozen refusal inventory changed')
    return {'rejected': rejected, 'preterminal_refusals': preterminal,
            'no_realized_target_argument_exists': True, 'endpoint_probability_vjp': endpoint_value.step.probability_derivative}


def omitted_chains(emit=lambda row: None):
    case, evaluation = fixture(), call(fixture())
    bars = pullback(evaluation)
    same_event = mass_direction(0, 2)
    probability = tuple((-evaluation.law.posterior(0)[y], evaluation.law.posterior(1)[y]) for y in range(3))
    rows = []
    with localcontext() as context:
        context.prec = 130
        base, h = decimal_case(mass_case(case, evaluation.law)), Decimal('1e-8')
        for name, direction in [('omit_belief', same_event), ('omit_probability', probability)]:
            positive, negative = base, base
            for y in range(3):
                for e in range(2):
                    d = direction[y][e]
                    amount = Decimal(d.numerator)/Decimal(d.denominator)*h
                    positive = changed(positive, ('masses', y, e), amount)
                    negative = changed(negative, ('masses', y, e), -amount)
            ref = float((reference(positive)['value']-reference(negative)['value'])/(2*h))
            complete = mass_tangent(evaluation, bars, direction)
            omitted = (total(float(sum(row[e] for row in direction))*bars.event[e] for e in range(2))
                       if name == 'omit_belief' else total(float(direction[y][e])*bars.belief[y][e]
                         for y in range(3) for e in range(2)))
            row = {'omission': name, 'reference': ref, 'complete': complete, 'omitted': omitted}
            rows.append(row)
            emit(row)
            if abs(ref-complete) > 5e-8 or abs(ref-omitted) < 1e-3:
                raise AssertionError('A required complete-chain omission was not exposed')
    return rows


def semantic_checks():
    case = fixture()
    original = call(case)
    cotangent = pullback(original)
    gradient = softmax_pullback(original, cotangent)
    signed = pullback(original, -.75)
    def flat(values):
        for value in values:
            if isinstance(value, tuple):
                yield from flat(value)
            elif value is not None:
                yield value
    positive_words = tuple(flat((cotangent.event, cotangent.belief, cotangent.output_logits,
                                 cotangent.rewards, cotangent.future_fees, cotangent.preference_features,
                                 (cotangent.current_fee,), gradient)))
    negative_words = tuple(flat((signed.event, signed.belief, signed.output_logits, signed.rewards,
                                 signed.future_fees, signed.preference_features,
                                 (signed.current_fee,), softmax_pullback(original, signed))))
    if len(positive_words) != len(negative_words) or max(abs(n+.75*p) for p, n in zip(positive_words, negative_words)) > 4e-14:
        raise AssertionError('Signed upstream credit is not linear across every returned pathway')
    swapped = copy.deepcopy(case)
    swapped['joint_logits'] = tuple(tuple(reversed(row)) for row in case['joint_logits'])
    swapped['children'] = tuple({**case['children'][1-e], 'event_id': label}
                                for e, label in enumerate(('minus', 'plus')))
    other = call(swapped)
    swapped_bar = pullback(other)
    if (abs(other.value-original.value) > 4e-14
            or max(abs(softmax_pullback(other, swapped_bar)[y][e]-gradient[y][1-e])
                   for y in range(3) for e in range(2)) > 4e-14):
        raise AssertionError('Consistent event relabelling changed the complete value or logit VJP')
    correlated = {'target_ids': ('zero', 'one'), 'mode': 'probabilities',
        'masses': ((Fraction(2, 5), Fraction(1, 10)), (Fraction(1, 10), Fraction(2, 5))),
        'preference_features': (0.0,)*8, 'current_fee': .02,
        'children': tuple({'event_id': label, 'target_ids': ('zero', 'one'),
            'output_ids': ('emit0', 'emit1'), 'logits': (0.0, 0.0),
            'rewards': rewards, 'future_fee': .01} for label, rewards in
            [('minus', ((.9, .9), (.1, .1))), ('plus', ((.1, .1), (.9, .9)))])}
    independent = {**correlated, 'masses': ((Fraction(1, 4), Fraction(1, 4)),)*2}
    c, i = call(correlated), call(independent)
    if c.value-i.value < .05:
        raise AssertionError('The joint target/signal correlation counterexample vanished')
    endpoints = []
    for absent in (0, 1):
        edge = copy.deepcopy(case)
        edge['mask'] = tuple(tuple(e != absent for e in range(2)) for _ in range(3))
        edge['children'] = tuple(None if e == absent else child for e, child in enumerate(case['children']))
        calls = []
        actual_terminal = joint_forward.terminal_tape
        def counted(child, belief):
            calls.append(child.event_id)
            return actual_terminal(child, belief)
        with patch.object(joint_forward, 'terminal_tape', counted):
            value = call(edge)
        bars = pullback(value)
        logit_bar = softmax_pullback(value, bars)
        if (calls != [case['children'][1-absent]['event_id']]
                or value.step.probability_derivative is not None
                or bars.output_logits[absent] is not None
                or any(row[absent] != 0 for row in logit_bar)):
            raise AssertionError('A missing event was evaluated or assigned a ghost derivative')
        endpoints.append({'absent': absent, 'terminal_calls': calls, 'joint_gradient': logit_bar})
    constants = []
    for reward in (0.0, 1.0):
        constant = copy.deepcopy(case)
        constant['children'] = tuple({**child, 'rewards': ((reward,)*3,)*3, 'future_fee': 0.0}
                                      for child in constant['children'])
        value = call(constant)
        if any(t.value != reward for t in value.terminals):
            raise AssertionError('A constant supported terminal reward was numerically moved outside its domain')
        constants.append({'reward': reward, 'value': value.value})
    return {'event_relabelling_invariant': True, 'signed_upstream_credit_linearity': True,
            'unknown_target_joint_correlation_values': [c.value, i.value],
            'fixed_support_endpoints': endpoints, 'constant_supported_rewards': constants,
            'same_marginals_do_not_replace_a_joint_law': True}
