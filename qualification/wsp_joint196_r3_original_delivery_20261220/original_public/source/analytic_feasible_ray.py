"""One conservative rational ray construction; no optimization or line search."""
from fractions import Fraction as F
import math

import numpy as np

from joint_curvature_compiler import dot, frac
from rigorous_tanh import CURVATURE_REMAINDER, decode_interval

SQRT_OUTWARD_BITS = 128
FINAL_STEP_FRACTION = F(1, 2)


def sqrt_upper(value):
    """Exact dyadic upper enclosure of sqrt(value), not a float approximation."""
    value = F(value)
    if value < 0:
        raise ValueError('negative square-root argument')
    scale = 1 << SQRT_OUTWARD_BITS
    numerator = value.numerator * scale * scale
    ceiling = (numerator + value.denominator - 1) // value.denominator
    word = math.isqrt(ceiling)
    if word * word < ceiling:
        word += 1
    upper = F(word, scale)
    if upper * upper < value:
        raise ValueError('outward square-root proof failed')
    return upper


def half_slack_bound(a, b, c):
    """For 0<=alpha<=returned bound, a+b*alpha-c*alpha^2 >= a/2.

    None means this particular slack does not restrict positive alpha.
    All coefficients and the upper square-root bound are exact rationals.
    """
    if a <= 0 or c < 0:
        raise ValueError('strict positive reference slack / concavity required')
    if c == 0:
        return a / (-2*b) if b < 0 else None
    upper = sqrt_upper(b*b + 2*a*c)
    denominator = upper-b
    if denominator <= 0:
        raise ValueError('invalid rationalized positive-root denominator')
    bound = a / denominator
    if a+b*bound-c*bound*bound < a/2:
        raise ValueError('constructed root lower bound failed exact check')
    return bound


def construct(problem, saved_direction):
    """Use all original 36,348 constraints to construct exactly one candidate."""
    p = problem
    direction = np.asarray(saved_direction, dtype=np.float64)
    if direction.shape != (196,) or not np.isfinite(direction).all():
        raise ValueError('direction is not 196 finite binary64 words')
    d = list(map(frac, direction))
    reference = list(map(frac, p['reference']))
    parent = list(map(frac, p['parent']))
    displacement = [a-b for a,b in zip(reference,parent)]
    directional_derivative = dot(displacement,d)
    direction_squared = dot(d,d)
    reference_squared = dot(displacement,displacement)
    if direction_squared <= 0 or directional_derivative >= 0:
        raise ValueError('saved direction does not strictly descend from reference')
    if len(p['centers']) != 8202 or len(p['rows']) != 19943:
        raise ValueError('wrong frozen constraint scope')

    group_direction = []
    for gi, center in enumerate(p['centers']):
        h = list(map(frac,p['H'][gi]))
        belief = dot(h,d[147:])
        q = [dot(h,d[49*j:49*(j+1)]) for j in range(3)]
        group_direction.append((belief,q,decode_interval(center['interval'])))

    coefficients = []
    for row in p['rows']:
        belief,q,interval = group_direction[row['group_index']]
        witness,unsafe,beta = row['witness'],row['unsafe'],row['beta']
        q_direction = q[witness-1] if witness in (1,2,3) else F(0)
        q_direction -= q[unsafe-1] if unsafe in (1,2,3) else F(0)
        a = F(row['k_exact'])
        b = q_direction+beta*interval['g_mid']*belief
        c = abs(beta)*CURVATURE_REMAINDER*belief*belief
        coefficients.append((a,b,c))
    for belief,_,_ in group_direction:
        coefficients.extend([(F(1),-belief,F(0)),(F(1),belief,F(0))])
    coefficients.append((F(16)-reference_squared,-2*directional_derivative,direction_squared))
    if len(coefficients) != 36348:
        raise ValueError('not all original constraints represented')

    # alpha <= -<reference-parent,d>/||d||^2 makes the norm-squared change
    # at most alpha*<reference-parent,d> < 0 for every positive alpha.
    norm_cap = -directional_derivative/direction_squared
    cap = min(F(1),norm_cap)
    limiting = {'kind':'unit_interval' if F(1)<=norm_cap else 'strict_norm_descent'}
    finite_bounds = 0
    for index,(a,b,c) in enumerate(coefficients):
        bound = half_slack_bound(a,b,c)
        if bound is not None:
            finite_bounds += 1
            if bound < cap:
                cap = bound
                limiting = {'kind':'original_constraint_half_slack','constraint_index':index}
    alpha_rational = FINAL_STEP_FRACTION*cap
    alpha_float = float(alpha_rational)
    if not math.isfinite(alpha_float) or alpha_float <= 0:
        raise ValueError('positive finite binary64 step unavailable')
    if frac(alpha_float) > alpha_rational:
        alpha_float = math.nextafter(alpha_float,0.0)
    alpha = frac(alpha_float)
    if alpha <= 0 or alpha > alpha_rational or alpha > norm_cap or alpha > 1:
        raise ValueError('downward binary64 step conversion failed')

    slacks = [a+b*alpha-c*alpha*alpha for a,b,c in coefficients]
    if any(s < 3*a/4 for s,(a,_,_) in zip(slacks,coefficients)):
        raise ValueError('ideal ray lost its proven three-quarter reference slack')
    ideal_norm_change = 2*alpha*directional_derivative+alpha*alpha*direction_squared
    if ideal_norm_change >= 0:
        raise ValueError('ideal ray is not a strict norm improvement')
    # This rounded computation is checked independently after save and reload.
    theta = p['reference']+alpha_float*direction
    if theta.shape != (196,) or not np.isfinite(theta).all():
        raise ValueError('nonfinite binary64 parameter construction')
    proof = {
        'method':'post-failure single analytic conservative ray; no solver or line search',
        'direction_words':196,'comparison_constraints':19943,'all_constraints':36348,
        'direction_squared_exact':str(direction_squared),
        'objective_directional_derivative_exact':str(directional_derivative),
        'norm_descent_cap_exact':str(norm_cap),'feasible_cap_exact':str(cap),
        'fixed_step_fraction_exact':str(FINAL_STEP_FRACTION),
        'sqrt_outward_bits':SQRT_OUTWARD_BITS,
        'alpha_before_binary64_exact':str(alpha_rational),
        'alpha_binary64_exact':str(alpha),'alpha_binary64':alpha_float,
        'limiting_bound':limiting,'finite_half_slack_bounds':finite_bounds,
        'ideal_all_slacks_at_least_three_quarters_of_reference':True,
        'ideal_minimum_comparison_slack_exact':str(min(slacks[:19943])),
        'ideal_minimum_trust_slack_exact':str(min(slacks[19943:-1])),
        'ideal_radius_slack_exact':str(slacks[-1]),
        'ideal_head_norm_squared_change_exact':str(ideal_norm_change),
        'ideal_objective_decrease_exact':str(-ideal_norm_change/2),
        'binary64_words_changed_from_reference':int(np.sum(theta.view(np.uint64)!=p['reference'].view(np.uint64))),
        'independent_binary64_exact_check_required':True,
        'candidate_count':1,'line_search_evaluations':0,'solver_calls':0,
        'global_or_fixed_problem_optimality_claimed':False,
    }
    return theta,proof
