"""Anchored raw/normalized log-law CE and explicit point-coefficient C0."""
from fractions import Fraction
from .dyadic import I, S
from .de_math import point, signed_inverse, tanh_squared
from .words import binary64


def intersect(value, lo, hi, reason, trace):
    """Only intersections proved in PROOF_ZH.md; integer grid endpoints."""
    result = I(max(value.lo, lo), min(value.hi, hi))
    trace.emit('proved-real-range', [reason, value.saved(), [format(lo, 'x'), format(hi, 'x')], result.saved()], 1024)
    return result


def exp_nonpositive(math, value, trace):
    """exp(x), x in [-1024,0]: exp(x/64) followed by six outward squares."""
    if not -1024 * S <= value.lo <= value.hi <= 0:
        raise ValueError('Fixed anchored exponential domain')
    reduced = math.divide_int(value, 64)
    out = math.exp(reduced, trace)
    if out.lo < 0:
        raise ArithmeticError('Inherited exp returned a negative lower endpoint')
    squares = []
    trace.begin('exp-nonpositive-wide', [value.saved(), reduced.saved(), out.saved()])
    for index in range(6):
        trace.progress([index, squares, out.saved()])
        out = math.mul(out, out)
        squares.append(out.saved())
        trace.progress([index + 1, squares, out.saved()])
    # Exact exp(x) is positive and <=1 on the entire admitted argument interval.
    bounded = I(max(0, out.lo), min(S, out.hi))
    trace.emit('exp-nonpositive-wide', [value.saved(), reduced.saved(), squares, out.saved(), bounded.saved()], 2048)
    return bounded


def lse(math, arguments, trace):
    if not 1 <= len(arguments) <= 94 or any(x.hi - x.lo > S for x in arguments):
        raise ValueError('Bounded finite logsumexp and enclosure width')
    anchor = max(x.hi for x in arguments)
    shifted = tuple(math.sub(x, I(anchor, anchor)) for x in arguments)
    exponentials = tuple(exp_nonpositive(math, x, trace) for x in shifted)
    mass = math.total(exponentials)
    log_mass = math.log(mass, trace)  # Explicit positive/domain gate in the inherited core.
    value = math.add(I(anchor, anchor), log_mass)
    trace.emit('logsumexp', {'arguments': [x.saved() for x in arguments],
        'anchor': format(anchor, 'x'), 'shifted': [x.saved() for x in shifted],
        'exp': [x.saved() for x in exponentials], 'mass': mass.saved(),
        'log_mass': log_mass.saved(), 'value': value.saved()}, 65536)
    return value


def ce_pair(math, logs, values, trace):
    """Both values use the same eta=4 numerator; the raw mass offset is retained."""
    math.bump('ce_cells')
    if len(logs) != len(values) or not values or len(values) > 94:
        raise ValueError('Exact complete CE support')
    if any(x.lo < -4 * S or x.hi > 4 * S for x in values):
        raise ValueError('Declared recursive CE value box [-4,4]')
    arguments = tuple(math.sub(ell, math.scale(v, 4)) for ell, v in zip(logs, values))
    numerator = lse(math, arguments, trace)
    denominator = lse(math, logs, trace)
    raw = math.neg(math.divide_int(numerator, 4))
    normalized = math.neg(math.divide_int(math.sub(numerator, denominator), 4))
    normalized = intersect(normalized, min(v.lo for v in values), max(v.hi for v in values),
                           'normalized CE lies between its exact input values', trace)
    mass_offset = math.neg(math.divide_int(denominator, 4))
    result = {'raw': raw, 'normalized': normalized, 'raw_mass_offset': mass_offset}
    trace.emit('raw-normalized-ce', {'logs': [x.saved() for x in logs],
        'values': [x.saved() for x in values], 'numerator_lse': numerator.saved(),
        'denominator_lse': denominator.saved(),
        'raw': raw.saved(), 'normalized': normalized.saved(), 'mass_offset': mass_offset.saved()}, 65536)
    return result


def c0(math, children, event, a_definition, trace):
    """Saved raw weights, increment words, frozen psi outputs, and one common fee."""
    math.bump('endpoint_C0')
    if len(children) != 2 or any(x.lo < -S // 4 or x.hi > S for x in children):
        raise ValueError('Terminal after the common fee in [-1/4,1]')
    weights = tuple(point(math, x) for x in event['raw_weights'])
    mass = math.total(weights)
    probabilities = tuple(math.div(x, mass) for x in weights)
    mean = math.total(math.mul(p, v) for p, v in zip(probabilities, children))
    mean = intersect(mean, min(x.lo for x in children), max(x.hi for x in children),
                     'exact normalization makes the two-atom mean convex', trace)
    xm, xp = (point(math, x) for x in event['increments'])
    span = math.sub(xp, xm)
    z = math.div(math.sub(children[1], children[0]), span)
    rho = Fraction(*event['rho'].ratio())
    a_exact = 1 + rho
    derived_a_word = None
    if a_definition == 'rn64_one_plus_rho':
        derived_a_word = binary64(a_exact.numerator, a_exact.denominator)
        a = point(math, derived_a_word)
    elif a_definition == 'exact_one_plus_rho':
        a = point(math, a_exact)
    else:
        raise ValueError('Explicit coefficient rule')
    kappa, amplitude = (point(math, event[x]) for x in ('kappa', 'amplitude'))
    risk = intersect(tanh_squared(math, z, trace), 0, S, '0 <= tanh^2(z) <= 1', trace)
    rhs = math.sub(mean, math.mul(amplitude, risk))
    value = signed_inverse(math, rhs, a, kappa, trace)
    value = intersect(value, -S // 2, S, 'a>=1,k>=0 and rhs in [-1/2,1]', trace)
    trace.emit('finite-n2-C0', {'children': [x.saved() for x in children],
        'raw_weights': [x.saved() for x in weights], 'mass': mass.saved(),
        'probabilities': [x.saved() for x in probabilities], 'increments': [xm.saved(), xp.saved()],
        'span': span.saved(), 'mean': mean.saved(), 'z': z.saved(),
        'a_definition': a_definition, 'a': a.saved(),
        'derived_a_f64_le_not_claimed_captured': None if derived_a_word is None else derived_a_word.le,
        'rho_f64_le': event['rho'].le, 'kappa': kappa.saved(), 'amplitude': amplitude.saved(),
        'risk': risk.saved(), 'rhs': rhs.saved(), 'value': value.saved(),
        'scope': 'two-atom Cov(x,u)/Var(x)=delta_u/delta_x; no native return reused as a real oracle'}, 65536)
    return value
