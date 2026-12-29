"""Exact rational finite-DAG error budgets; conditions are caller obligations."""
from fractions import Fraction
from . import contract as C


def checked(value, nonnegative=True):
    C.frac(value)
    if nonnegative and value < 0: raise ValueError('Nonnegative exact bound')
    return value


def ce_eta4_law_error(tv, width):
    """Common payoff width R; normalized laws, fixed eta=4, and e<3."""
    tv, width = checked(tv), checked(width)
    if tv > 1 or width > 4: raise ValueError('Fixed TV and common CE width domain')
    k = -((-4*width.numerator)//width.denominator)
    return min(width, Fraction(3**k-1, 4)*tv)


def c0_common_constants(a, kappa, amplitude, width, span, min_probability):
    """Fixed a,k,A,d; both laws and every child line segment stay in the box."""
    a = checked(a); kappa = checked(kappa); amplitude = checked(amplitude)
    width = checked(width); span = checked(span); min_probability = checked(min_probability)
    if a <= 0 or span <= 0 or not 0 < min_probability <= Fraction(1, 2):
        raise ValueError('Positive inverse slope/span and genuine two-atom masses')
    q_safe = min(2*amplitude*width/(span*span), 4*amplitude/(5*span))
    lip = (1+2*max(Fraction(), q_safe-min_probability))/a
    return {'q_safe': q_safe, 'child_sup_lipschitz': lip,
            'strict_child_monotone_sufficient': q_safe < min_probability,
            'same_child_derivative_sum_upper': 1/a}


def c0_error(child_error, probability_tv, *, a, kappa, amplitude, width, span, min_probability):
    child_error, probability_tv = checked(child_error), checked(probability_tv)
    if probability_tv > 1: raise ValueError('TV in [0,1]')
    constants = c0_common_constants(a, kappa, amplitude, width, span, min_probability)
    # Two-atom z=delta_u/d is independent of normalized positive masses.
    # At fixed children the risk is unchanged and mean error is <=R*TV.
    return constants['child_sup_lipschitz']*child_error + width*probability_tv/a


def n2_row_error(terminal_errors, event_errors, action_error, *, event_parameters,
                 child_width, action_width, action_mass_offset_error=Fraction()):
    """One nine-node row; all actual non-law sources and fee positions fixed."""
    if len(terminal_errors) != 9 or len(event_errors) != 4 or len(event_parameters) != 4:
        raise ValueError('Stop plus four ordered pairs')
    terminal_errors = tuple(checked(x) for x in terminal_errors)
    event_errors = tuple(checked(x) for x in event_errors)
    errors = [terminal_errors[0]]
    keys = {'a', 'kappa', 'amplitude', 'span', 'min_probability'}
    for m in range(4):
        if type(event_parameters[m]) is not dict or set(event_parameters[m]) != keys:
            raise ValueError('Explicit fixed event parameters, not a point Jacobian or result record')
        errors.append(c0_error(max(terminal_errors[1+2*m], terminal_errors[2+2*m]),
            event_errors[m], width=child_width, **event_parameters[m]))
    return max(errors) + ce_eta4_law_error(action_error, action_width) + checked(action_mass_offset_error)


def context_error(row_errors, context_tv, width, *, raw_mass_offset_error=Fraction()):
    if type(row_errors) is not tuple or len(row_errors) != 2:
        raise ValueError('The two declared contexts, not a new population law')
    return max(checked(x) for x in row_errors) + ce_eta4_law_error(context_tv, width) + checked(raw_mass_offset_error)


def preserved_improvement(trial_lower, baseline_upper, trial_execution_error, baseline_execution_error):
    for x in (trial_lower, baseline_upper): checked(x, nonnegative=False)
    a, b = checked(trial_execution_error), checked(baseline_execution_error)
    gap_lower = trial_lower-baseline_upper-a-b
    return {'gap_lower': gap_lower, 'strict_improvement_proved_under_bound_premises': gap_lower > 0,
            'optional_quality_floor_implied': False, 'global_policy_optimality_implied': False}


def machine_to_enclosed_reference_TV(machine_law, reference_law):
    """Optional H-event bridge: actual q/p sampling versus saved event-log CE.

Preparation receipts/source binding remain required. Marginal interval boxes
can be loose but are sound; the function never assumes exp(log(w)) == w.
"""
    from .law import validate
    counts, _ = validate(machine_law)
    validate(reference_law)
    if machine_law['labels'] != reference_law['labels'] or machine_law['context'] != reference_law['context']:
        raise ValueError('Same actual event support and visible point')
    bounds = reference_law['definition'].get('strict_ideal_probability_bounds')
    if type(bounds) is not list or len(bounds) != len(counts):
        raise ValueError('Strict original-reference probability enclosure')
    total = Fraction()
    for count, pair in zip(counts, bounds):
        if type(pair) is not list or len(pair) != 2: raise ValueError('Complete two-sided probability bound')
        lo, hi = map(C.unfrac, pair)
        if not 0 <= lo <= hi <= 1: raise ValueError('Probability interval domain')
        q = Fraction(count, C.M)
        total += max(abs(q-lo), abs(q-hi))
    return min(Fraction(1), total/2)
