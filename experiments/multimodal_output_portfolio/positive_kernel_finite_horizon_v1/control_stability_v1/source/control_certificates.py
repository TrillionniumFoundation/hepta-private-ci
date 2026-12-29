"""Conditional exact-rational certificates, not a physical-model evaluator.

No exp/log/C0 solver, model, native call, file IO, or automatic experiment.
Callers must independently establish the probabilities, common domain, and
uniform error premises. A failed sufficient gate is not a counterexample.
"""
from fractions import Fraction as F

MAX_BITS = 4096
MAX_ACTIONS = 32
MAX_DEPTH = 128


def rational(value, label):
    if type(value) is not F:
        raise TypeError(label + ': exact Fraction required')
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ValueError(label + ': rational bound')
    return value


def nonnegative(value, label):
    value = rational(value, label)
    if value < 0:
        raise ValueError(label + ': nonnegative required')
    return value


def positive(value, label):
    value = rational(value, label)
    if value <= 0:
        raise ValueError(label + ': positive required')
    return value


def probabilities(values, label):
    if type(values) is not tuple or not 1 <= len(values) <= MAX_ACTIONS:
        raise ValueError(label + ': fixed nonempty tuple support')
    values = tuple(positive(x, label) for x in values)
    if sum(values, F()) != 1:
        raise ValueError(label + ': exact normalized mass required')
    return values


def ce_partials(prior, tilted, eta):
    """Value/logit partials for CE(Q, softmax(z)); origin is a caller premise."""
    prior = probabilities(prior, 'prior')
    tilted = probabilities(tilted, 'tilted')
    eta = positive(eta, 'eta')
    if len(prior) != len(tilted):
        raise ValueError('Common fixed support')
    return {'values': tilted,
            'logits': tuple(rational((p-w)/eta, 'logit bar') for p, w in zip(prior, tilted)),
            'fixed_policy_value_lipschitz': F(1),
            'probability_origin_checked': False,
            'scope': 'exact real conditional identity, no exp or machine graph'}


def coupled_partials(prior, tilted, inverse_temperature, eta):
    """Both paths for z=b+a*Q with b independent of the same true Q."""
    prior = probabilities(prior, 'prior')
    tilted = probabilities(tilted, 'tilted')
    a = nonnegative(inverse_temperature, 'control inverse temperature')
    eta = positive(eta, 'eta')
    if len(prior) != len(tilted):
        raise ValueError('Common fixed support')
    r = rational(a/eta, 'temperature ratio')
    bars = tuple(rational(r*p+(1-r)*w, 'coupled bar') for p, w in zip(prior, tilted))
    return {'bars': bars, 'sum': sum(bars, F()),
            'local_linf_derivative_norm': rational(sum(map(abs, bars), F()), 'local norm'),
            'nonnegative_at_supplied_probabilities': all(x >= 0 for x in bars),
            'probability_origin_checked': False,
            'same_true_Q_and_fixed_bias_are_caller_premises': True}


def temperature_certificate(inverse_temperature, eta, spread=None):
    """Global a<=eta, or conservative bounded-spread a*R<=1 for a>eta.

    The second gate follows exp(x)<=1/(1-x), not an F64 exponential test.
    Common support and a convex comparison domain remain caller obligations.
    """
    a = nonnegative(inverse_temperature, 'control inverse temperature')
    eta = positive(eta, 'eta')
    if spread is not None:
        spread = nonnegative(spread, 'uniform Q oscillation bound')
    global_monotone = a <= eta
    finite_box = a > eta and spread is not None and a*spread <= 1
    certified = global_monotone or finite_box
    lip = F(1) if certified else rational(2*a/eta-1, 'coupled global bound')
    return {'global_all_Q_monotonicity_certified': global_monotone,
            'bounded_domain_monotonicity_certified': certified,
            'proof': 'convex_gradient_weights' if global_monotone else
                     ('rational_exponential_majorant' if finite_box else 'only_signed_gradient_norm_bound'),
            'lipschitz_upper': lip,
            'failure_to_certify_is_not_a_counterexample': True,
            'domain_origin_checked': False}


def general_logit_lipschitz(eta, jacobian_infinity_norm):
    eta = positive(eta, 'eta')
    k = nonnegative(jacobian_infinity_norm, 'uniform logit Jacobian norm')
    return {'lipschitz_upper': rational(1+2*k/eta, 'joint bound'),
            'monotonicity_certified': False, 'jacobian_bound_origin_checked': False}


def finite_horizon_bound(local_errors, level_lipschitz, terminal_error):
    """E[t]<=eps[t]+L[t]*E[t+1], from explicitly supplied uniform premises."""
    if (type(local_errors) is not tuple or type(level_lipschitz) is not tuple
            or len(local_errors) != len(level_lipschitz) or len(local_errors) > MAX_DEPTH):
        raise ValueError('Matching bounded finite horizon tuples')
    errors = tuple(nonnegative(x, 'local uniform error') for x in local_errors)
    lips = tuple(nonnegative(x, 'uniform level Lipschitz') for x in level_lipschitz)
    value = nonnegative(terminal_error, 'terminal error')
    levels = [value]
    for error, lip in zip(reversed(errors), reversed(lips)):
        value = rational(error+lip*value, 'composed bound')
        levels.append(value)
    return {'root_error_upper': value, 'bounds_by_level': tuple(reversed(levels)),
            'all_levels_strictly_contractive': all(x < 1 for x in lips),
            'physical_uniform_premises_verified': False,
            'gradient_error_bound_claimed': False}


def c0_coefficient_partials(root, risk_value, rho, kappa, seed=F(1)):
    """Given an actual real root and tanh^2(Z), differentiate coefficients.

    This function neither solves the equation nor certifies those inputs.
    The fee is outside the inverse; its bar is -seed, not -seed/D.
    """
    y = rational(root, 'root')
    risk = nonnegative(risk_value, 'risk')
    rho = nonnegative(rho, 'rho'); kappa = nonnegative(kappa, 'kappa')
    seed = rational(seed, 'seed')
    if risk > 1:
        raise ValueError('tanh squared range')
    d = positive(rational(1+rho+3*kappa*y*y, 'denominator'), 'denominator')
    return {'rho': rational(-seed*y/d, 'rho bar'),
            'kappa': rational(-seed*y*y*y/d, 'kappa bar'),
            'A': rational(-seed*risk/d, 'A bar'),
            'outside_current_fee': -seed, 'denominator': d,
            'root_and_risk_origin_checked': False}


def coefficient_change_bound(root_abs_bound, rho_lower, rho_change,
                             kappa_change, amplitude_change):
    y = nonnegative(root_abs_bound, 'common absolute root bound')
    lower = nonnegative(rho_lower, 'common rho lower bound')
    dr = nonnegative(rho_change, 'rho absolute error')
    dk = nonnegative(kappa_change, 'kappa absolute error')
    da = nonnegative(amplitude_change, 'amplitude absolute error')
    return {'root_error_upper': rational((y*dr+y*y*y*dk+da)/(1+lower), 'coefficient perturbation bound'),
            'same_mean_same_Z_required': True, 'both_kappa_nonnegative_required': True,
            'common_root_domain_origin_checked': False}


def _risk_words(probability, risk_words):
    p = probabilities(probability, 'probability')
    if type(risk_words) is not tuple or len(risk_words) != len(p):
        raise ValueError('One positive exp(-eta*Q) word per action')
    s = tuple(positive(x, 'risk exponential') for x in risk_words)
    total = positive(rational(sum((w*x for w, x in zip(p, s)), F()), 'risk expectation'), 'risk expectation')
    return p, s, total


def kl_stationarity_targets(probability, risk_words, eta, tau):
    """Required relative log(pi/pi0) differences at an interior stationary point.

    This does not calculate logarithms, construct pi0, solve for pi, or assert
    that the supplied probability is stationary or globally optimal.
    """
    p, s, total = _risk_words(probability, risk_words)
    eta = positive(eta, 'eta'); tau = positive(tau, 'KL multiplier')
    return {'reference_index': 0,
            'required_log_density_ratio_differences': tuple(
                rational((s[0]-x)/(eta*tau*total), 'KKT difference') for x in s),
            'risk_expectation': total, 'stationarity_or_optimality_verified': False,
            'risk_word_origin_checked': False}


def kl_curvature(probability, risk_words, eta, tau, tangent):
    """Exact tangent Hessian algebra for CE(pi,Q)-tau*KL(pi||pi0)."""
    p, s, total = _risk_words(probability, risk_words)
    eta = positive(eta, 'eta'); tau = positive(tau, 'KL multiplier')
    if type(tangent) is not tuple or len(tangent) != len(p):
        raise ValueError('Fixed support tangent')
    v = tuple(rational(x, 'tangent') for x in tangent)
    if sum(v, F()) != 0:
        raise ValueError('Simplex tangent must sum to zero')
    variance = rational(sum((w*(x-total)**2 for w, x in zip(p, s)), F()), 'risk variance')
    local_threshold = rational(variance/(eta*total*total), 'local curvature threshold')
    low, high = min(s), max(s)
    global_threshold = rational((high-low)**2/(4*eta*low*high), 'global curvature threshold')
    action_term = sum((x*t for x, t in zip(s, v)), F())
    q = rational(action_term*action_term/(eta*total*total)
                 -tau*sum((t*t/w for w, t in zip(p, v)), F()), 'Hessian quadratic')
    return {'hessian_quadratic': q, 'local_threshold': local_threshold,
            'local_strict_negative_definite_on_nonzero_tangents': tau > local_threshold,
            'global_sufficient_threshold': global_threshold,
            'global_strict_concavity_certified': tau > global_threshold,
            'equality_at_local_threshold_not_strict_negative_definite': True,
            'risk_word_origin_checked': False}
