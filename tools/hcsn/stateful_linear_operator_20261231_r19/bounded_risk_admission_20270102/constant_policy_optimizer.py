"""Finite-work original-cost optimization over deterministic constant actions."""
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import heapq

from constant_policy_cost import evaluate_constant_policy,CountPotential
from hold_budget import _binary64_cap,_round_toward_upper
from outward_decimal import rational


def _fraction(value):
    return Fraction(Decimal(value))


def _scaled_min(coefficient,interval):
    return coefficient*(interval[0] if coefficient>=0 else interval[1])


def original_box_lower(lower,upper,low_point,high_point,potential,problem):
    """Exact rational lower bound from proved coordinatewise monotonicity."""
    means=[];active=[]
    for lo,hi in zip(low_point['cells'],high_point['cells']):
        m=(_fraction(hi['mean'][0]),_fraction(lo['mean'][1]))
        a=(_fraction(lo['active_time'][0]),_fraction(hi['active_time'][1]))
        if not 0<=m[0]<=m[1] or not 0<=a[0]<=a[1]:
            raise ArithmeticError('monotone endpoint enclosures are inconsistent')
        means.append(m);active.append(a)
    count=sum((_scaled_min(c,m) for c,m in zip(potential.shifted,means)),Fraction(0))
    for i,j,c in potential.pairs:
        product=means[i][0]*means[j][0],means[i][1]*means[j][1]
        count+=_scaled_min(c,product)
    energy=Fraction(0)
    for lo,hi,a,cell in zip(lower,upper,active,problem['cells']):
        square=Fraction(0) if lo<=0<=hi else min(lo*lo,hi*hi)
        energy+=potential.temperature*square*a[0]/(4*rational(cell['diffusion']))
    return count+energy,dict(count_lower_exact=str(count),energy_lower_exact=str(energy),
        means_exact=[[str(v) for v in x] for x in means],
        active_times_exact=[[str(v) for v in x] for x in active])


def optimize_constant_policy(problem,caps,fees,epsilon,objective_gap,
                             *,max_boxes=1024,max_depth=64,precision=100):
    """Qualify a global constant-policy gap or retain the unresolved frontier."""
    eps,tolerance=rational(epsilon),rational(objective_gap)
    if not 0<=eps<=1 or tolerance<=0:
        raise ValueError('original epsilon in [0,1] and positive gap required')
    if type(max_boxes)is not int or not 1<=max_boxes<=4096:
        raise ValueError('one to 4096 visited boxes required')
    if type(max_depth)is not int or not 1<=max_depth<=80:
        raise ValueError('one to 80 bisection levels required')
    if type(caps)is not list:
        raise ValueError('original binary64 cap list required')
    limits=tuple(_binary64_cap(x) for x in caps)
    physical,original_fees=deepcopy(problem),deepcopy(fees)
    cache={};points=[];trace=[];heap=[];closed=[];blocked=[];updates=[];candidate_errors=[]
    serial=0;visited=0;peak_frontier=0;point_attempts=0
    def point(action):
        nonlocal point_attempts
        key=tuple(action)
        if key not in cache:
            point_attempts+=1
            full=evaluate_constant_policy(physical,list(limits),list(key),original_fees,precision=precision)
            row={name:full[name] for name in ('risk','original_count_cost','original_active_energy','original_total_cost')}
            row['cells']=[{name:c[name] for name in ('mean','second_moment','active_time','support')} for c in full['cells']]
            row['actions_exact']=[str(x) for x in key]
            row['index']=len(points)
            cache[key]=row;points.append(row)
        return cache[key]
    root=point(limits)
    potential=CountPotential(original_fees['hit_costs'],original_fees['pair_costs'],
                             original_fees['prior_counts'],original_fees['temperature'])
    contract=dict(cells=[dict(kind=c['kind'],**{k:str(rational(c[k])) for k in
                       ('beta','diffusion','reset','refractory','coordinate')}) for c in physical['cells']],
        duration_exact=str(rational(physical['duration'])),caps_exact=[str(u) for u in limits],
        resource_weights=physical['resource_weights'].copy(),resource_initial=physical['resource_initial'],
        resource_budget=physical['resource_budget'],prior_counts=list(potential.prior),
        hit_costs_exact=[str(c) for c in potential.linear],
        pair_costs_exact=[[i,j,str(c)] for i,j,c in potential.pairs],
        temperature_exact=str(potential.temperature),epsilon_exact=str(eps),
        objective_gap_exact=str(tolerance),precision=precision,max_boxes=max_boxes,max_depth=max_depth)
    root_risk=tuple(_fraction(x) for x in root['risk'])
    if root_risk[1]>eps:
        return dict(status='infeasible' if root_risk[0]>eps else 'minimum_risk_unresolved',
                    epsilon_exact=str(eps),minimum_risk=root['risk'],points=points,
                    global_optimality_gap_qualified=False,scientific_owner_writes=0,input_contract=contract)
    incumbent=root
    support=[row['support'] for row in root['cells']]
    coarse_lower=sum((min(Fraction(0),c*k) for c,k in zip(potential.shifted,support)),Fraction(0))
    coarse_lower+=sum((min(Fraction(0),c*support[i]*support[j]) for i,j,c in potential.pairs),Fraction(0))
    def consider(action):
        nonlocal incumbent
        stored=tuple(_round_toward_upper(x,u)[1] for x,u in zip(action,limits))
        try:
            row=point(stored)
        except (ValueError,ArithmeticError) as exc:
            candidate_errors.append(dict(actions_exact=[str(x) for x in stored],
                                         type=type(exc).__name__,message=str(exc)))
            return
        if _fraction(row['risk'][1])<=eps and _fraction(row['original_total_cost'][1])<=_fraction(incumbent['original_total_cost'][0]):
            if row['index']!=incumbent['index']:
                updates.append(dict(previous=incumbent['index'],selected=row['index'],
                    rule='new original J upper <= previous original J lower; original risk upper <= epsilon'))
                incumbent=row
    def node(lower,upper,depth,inherited_bound,parent_id=None):
        nonlocal serial,peak_frontier
        identity=serial;serial+=1
        row=dict(id=identity,lower_exact=[str(x) for x in lower],upper_exact=[str(x) for x in upper],
                 depth=depth,parent_id=parent_id,incumbent_index=incumbent['index'])
        try:
            low,high=point(lower),point(upper)
        except (ValueError,ArithmeticError) as exc:
            row.update(disposition='evaluation_domain_unresolved',
                original_J_lower_exact=str(inherited_bound),parent_bound_inherited=True,
                evaluation_error=dict(type=type(exc).__name__,message=str(exc)))
            trace.append(row);blocked.append((inherited_bound,row));return
        row.update(lower_point=low['index'],upper_point=high['index'])
        if _fraction(high['risk'][0])>eps:
            row.update(disposition='risk_infeasible',minimum_risk_lower=high['risk'][0]);trace.append(row)
            return
        bound,components=original_box_lower(lower,upper,low,high,potential,physical)
        row.update(original_J_lower_exact=str(bound),bound_components=components)
        consider(lower);consider(upper)
        row['incumbent_index']=incumbent['index']
        if bound>=_fraction(incumbent['original_total_cost'][1]):
            row['disposition']='objective_pruned';closed.append(bound);trace.append(row)
            return
        row['disposition']='frontier';trace.append(row)
        heapq.heappush(heap,(bound,identity,lower,upper,depth,row))
        peak_frontier=max(peak_frontier,len(heap))
    lower=tuple(-u for u in limits)
    node(lower,limits,0,coarse_lower)
    def global_lower():
        values=[_fraction(incumbent['original_total_cost'][0])]
        if heap:values.append(heap[0][0])
        values.extend(closed);values.extend(v[0] for v in blocked)
        return min(values)
    while heap and visited<max_boxes:
        if _fraction(incumbent['original_total_cost'][1])-global_lower()<=tolerance:
            break
        bound,identity,lo,hi,depth,row=heapq.heappop(heap);visited+=1
        row.update(visited_order=visited,incumbent_index=incumbent['index'])
        if bound>=_fraction(incumbent['original_total_cost'][1]):
            row['disposition']='objective_pruned';closed.append(bound);continue
        widths=[(hi[i]-lo[i])/(2*u) if u else Fraction(0) for i,u in enumerate(limits)]
        axis=max(range(len(limits)),key=lambda i:widths[i])
        if depth>=max_depth or widths[axis]==0:
            row['disposition']='depth_or_point_unresolved';blocked.append((bound,row));continue
        middle=(lo[axis]+hi[axis])/2
        left_hi=list(hi);left_hi[axis]=middle
        right_lo=list(lo);right_lo[axis]=middle
        row.update(disposition='split',axis=axis,midpoint_exact=str(middle),children=[serial,serial+1])
        node(lo,tuple(left_hi),depth+1,bound,identity)
        node(tuple(right_lo),hi,depth+1,bound,identity)
    lower_bound=global_lower();upper_bound=_fraction(incumbent['original_total_cost'][1])
    gap=max(Fraction(0),upper_bound-lower_bound)
    qualified=gap<=tolerance
    numerical_blocked=any(row['disposition']=='evaluation_domain_unresolved' for _,row in blocked)
    status='gap_qualified' if qualified else ('work_budget_exhausted' if heap else
        ('evaluation_domain_unresolved' if numerical_blocked else 'depth_or_arithmetic_unresolved'))
    return dict(status=status,epsilon_exact=str(eps),objective_gap_requested_exact=str(tolerance),
        input_contract=contract,
        global_original_J_lower_exact=str(lower_bound),incumbent_original_J_upper_exact=str(upper_bound),
        global_optimality_gap_upper_exact=str(gap),global_optimality_gap_qualified=qualified,
        selected=incumbent,baseline_upper_action=root,incumbent_updates=updates,
        points=points,boxes=trace,frontier_ids=[x[1] for x in heap],blocked_ids=[x[1]['id'] for x in blocked],
        initial_count_support=support,coarse_original_J_lower_exact=str(coarse_lower),
        candidate_evaluation_errors=candidate_errors,
        counters=dict(point_evaluations=len(points),point_attempts=point_attempts,
                      failed_point_attempts=point_attempts-len(points),boxes_created=serial,boxes_visited=visited,
                      peak_frontier=peak_frontier,max_boxes=max_boxes,max_depth=max_depth,
                      time_steps=0,sampled_paths=0,owner_writes=0,training_updates=0,task_episodes=0),
        policy_scope='all real deterministic constant per-cell actions within the original cap; incumbent is binary64',
        all_adapted_policy_optimality=False,full_hcsn_adoption=False)
