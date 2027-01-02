"""Fixed-root HCSN forest feedback with a shared event-resource budget.

Reuse the original physical admission, count law, exact potential and CDF
partials. The external owner supplies the actual history and execution costs.
"""

from fractions import Fraction
from functools import reduce
import math
from mpmath import mp

import entropy_control as control
import fixed_budget_feedback as fixed
from count_potential import CountPotential, binary_fraction, output_real
from budget_messages import ForestPartition, NEG_INF, cost_extrema, forest_layout, log_sum


def initial_forest_state(problem):
    if type(problem) is not dict or set(problem) != fixed.PROBLEM_FIELDS:
        raise ValueError("exact root problem fields required")
    cells = problem['cells']
    if type(cells) is not list or not 1 <= len(cells) <= 128 or any(
            type(cell) is not dict or set(cell) != fixed.CELL_FIELDS for cell in cells):
        raise ValueError("one to 128 complete root cells required")
    return dict(elapsed=0.0,cells=[dict(kind=cell['kind'],coordinate=cell['coordinate'],added_count=0)
                                 for cell in cells])


def evaluate_forest_feedback(problem,state,dual,*,max_resource_slots=257,
                             max_work=10_000_000,max_coefficients=200_000):
    """Evaluate the original endpoint/dual; max_coefficients bounds cached messages."""
    initial_forest_state(problem)
    if type(state) is not dict or set(state) != fixed.STATE_FIELDS:
        raise ValueError("exact conditional state fields required")
    cells,current = problem['cells'],state['cells']
    size = len(cells)
    if type(current) is not list or len(current) != size:
        raise ValueError("one current state per root cell required")
    for name in ('hit_costs','resource_weights'):
        if type(problem[name]) is not list or len(problem[name]) != size:
            raise ValueError("one hit cost and resource weight per cell required")
    if type(problem['pair_costs']) is not list or any(
            type(row) is not list or len(row) != 3 for row in problem['pair_costs']):
        raise ValueError("ordered pair-cost rows required")
    for name,value,ceiling in [('resource slots',max_resource_slots,1025),
                               ('work',max_work,50_000_000),('cached coefficients',max_coefficients,1_000_000)]:
        if type(value) is not int or not 1 <= value <= ceiling:
            raise ValueError(f"bounded positive {name} budget required")
    weights = problem['resource_weights']
    if any(type(w) is not int or not 0 <= w <= 1_000_000 for w in weights):
        raise ValueError("bounded nonnegative integer resource weights required")
    prior = [cell['count'] for cell in cells]
    root_potential = CountPotential(problem['hit_costs'],problem['pair_costs'],prior,problem['temperature'])
    neighbors,components = forest_layout(size,root_potential.pairs)
    prepared = []
    for cell,now,weight in zip(cells,current,weights):
        one = dict(problem,cells=[cell],hit_costs=[0.0],pair_costs=[],resource_weights=[weight])
        prepared.append(fixed._prepare(one,dict(elapsed=state['elapsed'],cells=[now]),dual,9))
    first = prepared[0]
    dual,temperature = first['dual'],first['temperature']
    bounds = [row['root_bounds'][0] for row in prepared]
    lower,upper = cost_extrema(root_potential,bounds,neighbors,components)
    root_potential.admit_span(lower,upper+Fraction(dual))
    span = root_potential.ratio(upper-lower)
    dual_scale = root_potential.ratio(Fraction(dual))
    small = min((value for value in (span,dual_scale) if value>0),default=0.0)
    arithmetic,precision = math,0
    if 0 < small <= 2**-12:
        precision = max(80,40-math.floor(math.log10(small)))
        arithmetic = mp.clone()
        arithmetic.dps = precision
    increments = [row['increments'][0] for row in prepared]
    potential = CountPotential(problem['hit_costs'],problem['pair_costs'],prior,temperature,
                               history_increments=increments)
    laws = [row['laws'][0] for row in prepared]
    probabilities = [control.count_probabilities(law) for law in laws]
    if any(abs(math.fsum(row)-1)>2e-10 for row in probabilities):
        raise ArithmeticError("unmodified passive count mass failed its gate")
    used = problem['resource_initial']+sum(w*n for w,n in zip(weights,increments))
    remaining = problem['resource_budget']-used
    effective = [law.terms-int(bool(law.terms) and law._remaining_time(law.terms-1)<=0) for law in laws]
    gcd = reduce(math.gcd,weights,0) or 1
    units = [w//gcd for w in weights]
    total = sum(w*n for w,n in zip(weights,effective))
    mode = 'certain' if remaining<0 else ('impossible' if total<=remaining else 'mixed')
    cap = remaining//gcd+1 if mode=='mixed' else 0
    if cap+1>max_resource_slots:
        raise ValueError("complete resource coordinate exceeds its declared budget")
    engine = ForestPartition(probabilities,potential,units,cap,neighbors,components,
        max_work=max_work,max_coefficients=max_coefficients,arithmetic=arithmetic)
    def lsum(values):
        return log_sum(values,arithmetic)
    raw_base = lsum(engine.distribution.values())
    if span==0:
        log_base = 0.0
    elif precision:
        passive_mass = arithmetic.fprod(arithmetic.fsum(arithmetic.mpf(p) for p in row)
                                       for row in probabilities)
        # Exact unit-mass identity, without modifying the returned physical masses.
        log_base = arithmetic.log1p(arithmetic.exp(raw_base)-passive_mass)
    else:
        log_base = raw_base
    ratio = engine.ratio(Fraction(dual))
    def split(distribution):
        if mode=='certain': return NEG_INF,lsum(distribution.values())
        if mode=='impossible': return lsum(distribution.values()),NEG_INF
        return lsum(v for r,v in distribution.items() if r<cap),distribution.get(cap,NEG_INF)
    log_good,log_bad = split(engine.distribution)
    if log_good==NEG_INF:
        risk,feasible,tilt_log,extra = 1.0,0.0,-ratio,0.0
    elif log_bad==NEG_INF:
        risk,feasible,tilt_log,extra = 0.0,1.0,0.0,0.0
    else:
        def odds_pair(log_odds):
            odds = arithmetic.exp(-abs(log_odds))
            if odds<=0: raise ArithmeticError("positive probability tail underflowed")
            return ((1/(1+odds),odds/(1+odds)) if log_odds>=0 else (odds/(1+odds),1/(1+odds)))
        base_bad,base_good = odds_pair(log_bad-log_good)
        risk,feasible = odds_pair(log_bad-ratio-log_good)
        tilt_log = (arithmetic.log1p(base_bad*arithmetic.expm1(-ratio)) if ratio<=.25 else
                    lsum((arithmetic.log(base_good),arithmetic.log(base_bad)-ratio)))
        def entropy(value):
            if arithmetic is math: return control.entropy_kernel(value)
            if abs(value)<.01:
                term = value*value/2
                terms = [term]
                for n in range(2,18):
                    term *= value*n/((n+1)*(n-1))
                    terms.append(term)
                return arithmetic.fsum(terms)
            return arithmetic.exp(value)*value-arithmetic.expm1(value)
        extra = output_real(temperature*(base_good*entropy(-tilt_log)+base_bad*entropy(-ratio-tilt_log)))
        if extra<0 or (ratio>0 and extra==0):
            raise ArithmeticError("positive Bernoulli relative entropy is underresolved")
    log_h = log_base+tilt_log
    log_effective = log_base if mode=='certain' else log_h
    risk,feasible = output_real(risk),output_real(feasible)
    def difference(right,left):
        if arithmetic is math: return fixed._exp_difference(right,left)
        if right==left: return 0.0
        if right==NEG_INF: return output_real(-arithmetic.exp(left))
        if left==NEG_INF: return output_real(arithmetic.exp(right))
        if right>left: return output_real(-arithmetic.exp(right)*arithmetic.expm1(left-right))
        return output_real(arithmetic.exp(left)*arithmetic.expm1(right-left))
    rows,marginals,time_ratios,risk_times = [],[],[],[]
    for index,(now,law,physical) in enumerate(zip(current,laws,prepared)):
        cavity,tail = [],[]
        for distribution in engine.cavities(index):
            good,bad = split(distribution)
            all_log = lsum(distribution.values()) if mode=='certain' else lsum((good,bad-ratio))
            cavity.append(all_log-log_effective)
            rare = NEG_INF if mode=='certain' else (bad-ratio if risk<=feasible else good)
            tail.append(rare-log_effective)
        marginal = [output_real(p*arithmetic.exp(v)) if p else 0.0
                    for p,v in zip(probabilities[index],cavity)]
        if any(p>0 and q<=0 for p,q in zip(probabilities[index],marginal)):
            raise ArithmeticError("positive controlled marginal underflowed")
        if abs(math.fsum(marginal)-1)>2e-10:
            raise ArithmeticError("unmodified controlled marginal mass failed its gate")
        marginals.append(marginal)
        differences = [difference(cavity[k],cavity[k-1]) for k in range(1,len(cavity))]
        tails = [difference(tail[k],tail[k-1]) for k in range(1,len(tail))]
        partials = physical['derivatives'][0]
        rx,rxx,rt = [math.fsum(w*d[j] for w,d in zip(differences,partials)) for j in range(3)]
        bx,bxx,bt = [math.fsum(w*d[j] for w,d in zip(tails,partials)) for j in range(3)]
        small_tail,sign = (risk,1.) if risk<=feasible else (feasible,-1.)
        tx,tt = bx-small_tail*rx,bt-small_tail*rt
        qx,qt,qxx = sign*tx,sign*tt,sign*(bxx-small_tail*rxx-2*rx*tx)
        active,model = now['kind']=='active',physical['models'][0]
        vx,vxx,vz = -temperature*rx,-temperature*(rxx-rx*rx),-temperature*rt
        time_ratios.append(rt);risk_times.append(qt)
        rows.append(dict(kind=now['kind'],history_count=potential.prior[index],
            log_h_x=rx if active else None,h_xx_over_h=rxx if active else None,
            log_h_z=None if active else rt,V_x=vx if active else None,V_xx=vxx if active else None,
            V_z=None if active else vz,risk_x=qx if active else None,risk_xx=qxx if active else None,
            risk_z=None if active else qt,u_star=2*model.diffusion*rx if active else 0.0,
            Z=math.sqrt(2*model.diffusion)*vx if active else 0.0))
    rt,qt = math.fsum(time_ratios),math.fsum(risk_times)
    linear_terms,hjb_terms,risk_terms = [rt],[-temperature*rt],[-qt]
    for physical,row in zip(prepared,rows):
        model = physical['models'][0]
        if row['kind']=='active':
            linear_terms += [model.beta*row['log_h_x'],-model.diffusion*row['h_xx_over_h']]
            hjb_terms += [model.beta*row['V_x'],-model.diffusion*row['V_xx'],
                         temperature*model.diffusion*row['log_h_x']**2]
            risk_terms += [(-model.beta+row['u_star'])*row['risk_x'],model.diffusion*row['risk_xx']]
        else:
            linear_terms.append(-row['log_h_z'])
            hjb_terms.append(-row['V_z'])
            risk_terms.append(row['risk_z'])
    base_value = output_real(arithmetic.fsum((first['terminal'],-temperature*log_base)))
    penalized = output_real(arithmetic.fsum((first['terminal'],-temperature*log_base,-temperature*tilt_log)))
    original = math.fsum((base_value,extra))
    log_h,log_base = output_real(log_h),output_real(log_base)
    result = dict(id=problem['id'],dual=dual,temperature=temperature,
        clock=dict(origin_time=first['origin'],duration=first['duration'],elapsed=first['elapsed'],
            remaining=first['horizon'],absolute_endpoint_exact=str(Fraction(first['origin'])+Fraction(first['duration']))),
        root_event_bounds=bounds,complete_event_bounds=[law.terms for law in laws],
        resource_used=used,resource_budget=problem['resource_budget'],resource_gcd=gcd,
        resource_slots=cap+1,resource_mode=mode,h=fixed._positive(log_h),log_h=log_h,
        unpenalized_log_h=log_base,unpenalized_good_log=None if log_good==NEG_INF else output_real(log_good),
        unpenalized_bad_log=None if log_bad==NEG_INF else output_real(log_bad),
        structural_safe=log_bad==NEG_INF,structural_overflow=log_good==NEG_INF,
        conditional_risk=risk,conditional_feasible=feasible,penalized_value=penalized,
        original_policy_value=original,unpenalized_optimal_value=base_value,constraint_extra_cost=extra,
        h_horizon_over_h=rt,V_horizon=-temperature*rt,risk_horizon=qt,
        linear_residual_ratio=math.fsum(linear_terms),hjb_residual=math.fsum(hjb_terms),
        risk_martingale_residual=math.fsum(risk_terms),cells=rows,controlled_count_marginals=marginals,
        counters=dict(physical_cells=size,forest_components=len(components),
            declared_joint_states=math.prod(bound+1 for bound in bounds),joint_rows_materialized=0,
            directed_messages=len(engine.cache),log_coefficient_additions=engine.work,
            stored_message_coefficients=engine.stored,partition_precision_digits=precision,
            time_steps=0,sampled_paths=0,dual_reoptimizations=0,owner_writes=0))
    def finite(item):
        if isinstance(item,float): return math.isfinite(item)
        if isinstance(item,dict): return all(finite(value) for value in item.values())
        if isinstance(item,list): return all(finite(value) for value in item)
        return True
    if not finite(result):
        raise ArithmeticError("forest feedback output is not finite")
    return result


def solve_initial_forest_budget(problem,violation_limit,**budgets):
    """Fit one root dual and re-evaluate its actual binary64 representation."""
    epsilon = control.core.real(violation_limit,'violation_limit')
    if not 0 < epsilon < 1:
        raise ValueError("finite positive-tilt fitting requires 0 < violation_limit < 1")
    state = initial_forest_state(problem)
    base = evaluate_forest_feedback(problem,state,0.0,**budgets)
    if base['structural_overflow']:
        raise ValueError("root overflow is unavoidable in the equivalent path-law class")
    binding = not base['structural_safe'] and (
        base['unpenalized_bad_log']-base['unpenalized_log_h']>math.log(epsilon))
    if binding:
        ratio = math.fsum((base['unpenalized_bad_log'],-base['unpenalized_good_log'],
                          -math.log(epsilon),math.log1p(-epsilon)))
        dual = output_real(binary_fraction(problem['temperature'])*Fraction(ratio))
        result = evaluate_forest_feedback(problem,state,dual,**budgets)
        if abs(result['conditional_risk']-epsilon)>5e-12:
            raise ArithmeticError("saved root dual missed the numerical risk gate")
    else:
        dual,result = 0.0,base
    return dict(dual=dual,violation_limit=epsilon,binding=binding,base=base,result=result,
                probability_tolerance=5e-12)
