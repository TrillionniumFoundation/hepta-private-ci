"""Strict common first-order direction and finite saved-word acceptance."""
import math
import struct
from fractions import Fraction
import contract as C
import protocol as P
from hard_gradient import finite
from records import Vector

def words(values):
    return b''.join(struct.pack('<d',x) for x in values)

def direction(theta, ndu_gradient, hard_gradient):
    theta = finite(theta,115)
    g = finite(ndu_gradient,115)
    h = finite(hard_gradient,115)
    if any(abs(x)>P.BOX for x in theta):
        raise ValueError('Current owner outside the original box')
    base = {'before':Vector(theta),'ndu_gradient':Vector(g),'hard_gradient':Vector(h),
            'rule':'normalized-gradient sum, common positive block scale',
            'hold_does_not_prove_global_infeasibility':True}
    ng, nh = math.hypot(*g), math.hypot(*h)
    base['gradient_norms'] = Vector((ng,nh))
    if not all(math.isfinite(x) for x in (ng,nh)):
        return {**base,'status':'HOLD_NONFINITE_NORM'}
    if ng == 0.0:
        return {**base,'status':'HOLD_ZERO_OR_UNDERFLOW_NDU_GRADIENT'}
    if nh == 0.0 and any(x != 0.0 for x in h):
        return {**base,'status':'HOLD_HARD_NORM_UNDERFLOW'}
    if nh > 0.0:
        pivot=next(i for i,x in enumerate(g) if x!=0.0)
        gp,hp=Fraction.from_float(g[pivot]),Fraction.from_float(h[pivot])
        opposed=(gp*hp<0 and all(Fraction.from_float(x)*hp==Fraction.from_float(y)*gp
                                for x,y in zip(g,h)))
        base['exact_saved_gradient_antiparallel']=opposed
        if opposed:
            return {**base,'status':'HOLD_EXACT_OPPOSED_SAVED_GRADIENTS'}
        ug, uh = tuple(x/ng for x in g), tuple(x/nh for x in h)
        d0 = finite((a+b for a,b in zip(ug,uh)),115)
        base['unit_gradient_inner_product'] = math.fsum(a*b for a,b in zip(ug,uh))
    else:
        d0 = g
        base['unit_gradient_inner_product'] = None
        base['exact_saved_gradient_antiparallel'] = False
    norms = (math.hypot(*d0[:110]),math.hypot(*d0[110:]))
    scale = max(1.0,*norms)
    if not math.isfinite(scale):
        return {**base,'status':'HOLD_NONFINITE_COMMON_SCALE'}
    d = finite((x/scale for x in d0),115)
    gd = math.fsum(x*y for x,y in zip(g,d))
    hd = math.fsum(x*y for x,y in zip(h,d))
    base.update({'unscaled_direction':Vector(d0),'block_norms':Vector(norms),
                 'common_scale':scale,'direction':Vector(d),
                 'ndu_dot':gd,'hard_dot':hd,'hard_gradient_zero':nh==0.0})
    if not math.isfinite(gd) or not math.isfinite(hd) or gd <= 0.0 or (nh>0.0 and hd<=0.0):
        return {**base,'status':'HOLD_NO_CONFIRMED_STRICT_COMMON_ASCENT'}
    if nh == 0.0 and hd != 0.0:
        return {**base,'status':'HOLD_ZERO_HARD_GRADIENT_INCONSISTENCY'}
    distances = [(P.BOX-x)/v if v>0.0 else (-P.BOX-x)/v
                 for x,v in zip(theta,d) if v!=0.0]
    if not distances:
        return {**base,'status':'HOLD_ZERO_DIRECTION'}
    alpha = min(C.MAX_STEP,min(distances)/2.0)
    if not math.isfinite(alpha) or alpha<=0.0 or alpha/2.0==0.0:
        return {**base,'status':'HOLD_NO_POSITIVE_BOX_STEP'}
    d2 = math.fsum(x*x for x in d)
    if not math.isfinite(d2) or d2<=0.0:
        return {**base,'status':'HOLD_DIRECTION_SQUARED_NORM_UNCONFIRMED'}
    second = (min(alpha/2.0,(1.0-C.ARMIJO)*gd/(C.REFERENCE_LJ*d2),
                  hd/(C.REFERENCE_LH*d2)) if nh>0.0 else alpha/2.0)
    if not math.isfinite(second) or second<0.0:
        return {**base,'status':'HOLD_SECOND_STEP_NOT_FINITE'}
    steps = (alpha,second)
    candidates = tuple(tuple(x+a*v for x,v in zip(theta,d)) for a in steps)
    eligible = tuple(a>0.0 and all(math.isfinite(x) and abs(x)<=P.BOX for x in o)
                     and words(o)!=words(theta) for a,o in zip(steps,candidates))
    if not eligible[0]:
        return {**base,'status':'HOLD_ROUNDING_OR_OWNER_WORD_COLLISION'}
    eligible = (eligible[0],eligible[1] and words(candidates[1])!=words(candidates[0]))
    return {**base,'status':'DIRECTION_PROPOSED','steps':Vector(steps),
            'owners':tuple(Vector(o) for o in candidates),'candidate_eligible':eligible,
            'candidate_skip_reasons':(None,None if eligible[1] else 'ROUNDING_LIMITED_SECOND_CANDIDATE'),
            'direction_squared_norm':d2,'reference_Hessian_bounds':Vector((C.REFERENCE_LJ,C.REFERENCE_LH)),
            'reference_is_not_a_machine_error_bound':True,'coordinate_clipping':False}

def gate(initial, current, trial, proposal, candidate_index):
    # Full row/owner/fee/source validation is repeated by admission.admit_trial
    # before this function; the independently decoded reader checks it again.
    step = proposal['steps'].values[candidate_index]
    gd = proposal['ndu_dot']
    finite((initial['hard'],initial['ndu'],current['hard'],current['ndu'],
            trial['hard'],trial['ndu'],step,gd),8)
    if current['hard']<initial['hard'] or current['ndu']<initial['ndu']:
        raise ValueError('Current state is outside the accepted training sequence')
    if not 0.0<step<=C.MAX_STEP or gd<=0.0:
        raise ValueError('No admitted positive candidate step')
    increment = C.ARMIJO*step*gd
    threshold = current['ndu']+increment
    if not math.isfinite(threshold):
        raise ArithmeticError('Nonfinite Armijo threshold')
    predicates = {'initial_hard_floor':trial['hard']>=initial['hard'],
                  'saved_word_Armijo':trial['ndu']>=threshold,
                  'strict_NDU_word_progress':trial['ndu']>current['ndu']}
    accepted = all(predicates.values())
    reason = ('ACCEPT' if accepted else
              'HOLD_ROUNDING_LIMITED_TRIAL' if threshold==current['ndu'] and not predicates['strict_NDU_word_progress']
              else 'REJECT_FINITE_CANDIDATE')
    return {'accepted':accepted,'reason':reason,'predicates':predicates,
            'threshold':threshold,'increment':increment,
            'threshold_equals_current_word':words((threshold,))==words((current['ndu'],)),
            'original_words':{k:Vector((v['ndu'],v['hard']))
                              for k,v in (('initial',initial),('current',current),('trial',trial))},
            'comparison':'IEEE returned-word comparisons, not real-metric certification',
            'step':step,'ndu_dot':gd,'new_validation_used':False}

def fixed_direction(index):
    if index==0:
        return tuple(((j%7)-3)/64.0 for j in range(110))+(1.0,-0.25,-0.25,-0.25,-0.25)
    if index==1:
        return tuple(((j%11)-5)/128.0 for j in range(110))+(0.0,1.0,-1.0,0.0,0.0)
    raise ValueError('Exactly two predeclared directions')

def fd_report(gradient, fixed, plus, minus, metric):
    analytic = math.fsum(a*b for a,b in zip(gradient,fixed))
    difference = (plus-minus)/(2.0*P.FD_STEP)
    error = abs(analytic-difference)
    tolerance = P.FD_ATOL+P.FD_RTOL*max(abs(analytic),abs(difference))
    return {'metric':metric,'gradient':Vector(tuple(gradient)),
            'direction':Vector(tuple(fixed)),'plus':plus,'minus':minus,
            'h':P.FD_STEP,'analytic':analytic,'finite_difference':difference,
            'absolute_error':error,'tolerance':tolerance,'passed':error<=tolerance,
            'scope':'two fixed directions at the zero owner only; no universal gradient proof',
            'IEEE_bisection_and_rounding_not_enclosed':True}
