"""Exact arithmetic for a conditional deterministic adjacent-action exchange."""
from fractions import Fraction
import math


LEGITIMACY = (
    'both_orders_legal', 'same_payoff_state', 'same_continuation',
    'same_kernel_on_pair_and_prefix', 'no_new_information',
    'conditional_success', 'holding_charged_before_action',
)


def rational(value):
    if type(value) is int or type(value) is Fraction:
        return Fraction(value)
    if type(value) is float and math.isfinite(value):
        return Fraction.from_float(value)
    raise ValueError('a finite int, Fraction or binary64 value is required')


def nonnegative(value, name):
    value = rational(value)
    if value < 0:
        raise ValueError(name + ' must be nonnegative')
    return value


def integer(value, minimum, maximum, name):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError('invalid ' + name)
    return value


def require_legitimacy(conditions):
    if type(conditions) is not dict or set(conditions) != set(LEGITIMACY):
        raise ValueError('the complete exchange conditions are required')
    if any(conditions[key] is not True for key in LEGITIMACY):
        raise ValueError('the exchange has an unestablished premise')


def transfer_lower(difference_lower, a, a_minus):
    return difference_lower / (a if difference_lower >= 0 else a_minus)


def exchange_lower_bound(delta, rho, lambda_, action_fee, dispatch_fee,
                         holding_before, holding_after, continuation_upper,
                         prefix_steps, conditions):
    require_legitimacy(conditions)
    delta, rho, lambda_ = map(rational, (delta, rho, lambda_))
    if delta <= 0 or not rho > lambda_ >= 0:
        raise ValueError('require delta>0 and rho>lambda>=0')
    c = nonnegative(action_fee, 'action fee')
    nonnegative(dispatch_fee, 'dispatch fee')
    before = nonnegative(holding_before, 'holding before')
    after = nonnegative(holding_after, 'holding after')
    if rational(continuation_upper) > 0:
        raise ValueError('the continuation must stay in the nonpositive domain')
    prefix_steps = integer(prefix_steps, 0, 40, 'common prefix length')
    a, a_minus = 1 + delta * rho, 1 + delta * (rho - lambda_)
    drop = before - after
    inner_lower = transfer_lower(c + drop, a, a_minus) - c
    local_lower = transfer_lower(inner_lower, a, a_minus)
    root_lower = local_lower
    for _ in range(prefix_steps):
        root_lower = transfer_lower(root_lower, a, a_minus)
    return {
        'a': a, 'a_minus': a_minus, 'holding_drop': drop,
        'sufficient_margin': drop - delta * rho * c,
        'inner_difference_lower': inner_lower, 'local_gain_lower': local_lower,
        'root_gain_lower': root_lower, 'nondecrease_guaranteed': root_lower >= 0,
        'strict_increase_guaranteed': root_lower > 0,
        'prefix_steps': prefix_steps,
    }


def holding_ticks(remaining_before, remaining_after, action_ticks,
                  alpha=Fraction(1, 32)):
    values = [integer(value, 0, 40_000_000_000, 'cost ticks')
              for value in (remaining_before, remaining_after, action_ticks)]
    before, after, action = values
    if before - after != action:
        raise ValueError('the declared remaining-cost drop must equal this action cost')
    alpha = nonnegative(alpha, 'holding coefficient')
    first, second = alpha * before, alpha * after
    return first.numerator // first.denominator, second.numerator // second.denominator


def residual_excludes_inversion(loss_upper, gain_lower):
    loss_upper = nonnegative(loss_upper, 'control loss upper bound')
    gain_lower = rational(gain_lower)
    return gain_lower > 0 and loss_upper < gain_lower


def encode(value):
    if isinstance(value, Fraction):
        return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value
