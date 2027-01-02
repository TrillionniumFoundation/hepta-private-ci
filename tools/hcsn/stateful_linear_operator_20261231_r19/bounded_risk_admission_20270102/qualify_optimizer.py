"""Frozen optimizer qualification and independent exact record checks.

The checker never calls the optimizer's box bound. Previously qualified
point enclosures are an explicit trust boundary; density references cover
only the protocol's selected / upper / lower points, not every search point.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from fractions import Fraction
import hashlib
import heapq
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
OLD_SOURCES=['outward_decimal.py','bounded_risk_floor.py','risk_projection.py',
 'hold_budget.py','constant_policy_cost.py','constant_cost_reference.py',
 'qualify_constant_cost.py','CONSTANT_COST_PROTOCOL.json','../count_potential.py']
SOURCES=OLD_SOURCES+['constant_policy_optimizer.py','qualify_optimizer.py',
                   'OPTIMIZER_PROTOCOL.json']


def identities():
    return {n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in SOURCES}


def dump(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n')


def q(value):
    return Fraction(value)


def interval(values):
    return tuple(q(x) for x in values)


def iadd(a,b):
    return a[0]+b[0],a[1]+b[1]


def imul(a,b):
    values=[x*y for x in a for y in b]
    return min(values),max(values)


def fee_data(fees):
    linear=[q(float(x)) for x in fees['hit_costs']]
    pairs=[(i,j,q(float(c))) for i,j,c in fees['pair_costs']]
    shifted=linear.copy()
    for i,j,c in pairs:
        shifted[i]+=c*fees['prior_counts'][j]
        shifted[j]+=c*fees['prior_counts'][i]
    return linear,pairs,shifted,q(float(fees['temperature']))


def complete_support(problem):
    result=[]
    for c in problem['cells']:
        r=q(c['refractory']);t=q(problem['duration'])
        available=t if c['kind']=='active' else max(Fraction(0),t-r+q(c['coordinate']))
        ratio=available/r
        result.append(0 if available==0 else -(-ratio.numerator//ratio.denominator))
    return result


def expected_contract(problem,caps,fees,epsilon,gap,max_boxes,max_depth,precision):
    linear,pairs,_,temperature=fee_data(fees)
    return dict(cells=[dict(kind=c['kind'],**{k:str(q(c[k])) for k in
        ('beta','diffusion','reset','refractory','coordinate')}) for c in problem['cells']],
        duration_exact=str(q(problem['duration'])),caps_exact=[str(q(u)) for u in caps],
        resource_weights=deepcopy(problem['resource_weights']),
        resource_initial=problem['resource_initial'],resource_budget=problem['resource_budget'],
        prior_counts=deepcopy(fees['prior_counts']),hit_costs_exact=[str(c) for c in linear],
        pair_costs_exact=[[i,j,str(c)] for i,j,c in pairs],temperature_exact=str(temperature),
        epsilon_exact=str(q(epsilon)),objective_gap_exact=str(q(gap)),
        precision=precision,max_boxes=max_boxes,max_depth=max_depth)


def original_point_intervals(point,problem,fees):
    _,pairs,shifted,temperature=fee_data(fees)
    means=[interval(c['mean']) for c in point['cells']]
    count=(Fraction(0),Fraction(0))
    for c,m in zip(shifted,means):
        count=iadd(count,imul((c,c),m))
    for i,j,c in pairs:
        count=iadd(count,imul((c,c),imul(means[i],means[j])))
    energy=(Fraction(0),Fraction(0))
    for u,c,physical in zip(map(q,point['actions_exact']),point['cells'],problem['cells']):
        factor=temperature*u*u/(4*q(physical['diffusion']))
        energy=iadd(energy,imul((factor,factor),interval(c['active_time'])))
    return count,energy,iadd(count,energy)


def independent_box_bound(node,points,problem,fees):
    """Signed endpoint products; no call to candidate bound."""
    _,pairs,shifted,temperature=fee_data(fees)
    low,high=points[node['lower_point']],points[node['upper_point']]
    means=[(q(h['mean'][0]),q(l['mean'][1])) for l,h in zip(low['cells'],high['cells'])]
    clocks=[(q(l['active_time'][0]),q(h['active_time'][1])) for l,h in zip(low['cells'],high['cells'])]
    count=sum((min(c*x for x in m) for c,m in zip(shifted,means)),Fraction(0))
    for i,j,c in pairs:
        count+=min(c*x*y for x in means[i] for y in means[j])
    energy=Fraction(0)
    for l,h,a,c in zip(map(q,node['lower_exact']),map(q,node['upper_exact']),clocks,problem['cells']):
        square=Fraction(0) if l<=0<=h else min(l*l,h*h)
        energy+=temperature*square*a[0]/(4*q(c['diffusion']))
    components=dict(count_lower_exact=str(count),energy_lower_exact=str(energy),
        means_exact=[[str(x) for x in m] for m in means],
        active_times_exact=[[str(x) for x in a] for a in clocks])
    return count+energy,components


def audit_saved_result(result,problem,caps,fees,epsilon,gap,max_boxes,max_depth,precision,check,prefix):
    """Exact saved-record checks; numerical point enclosures are a trust boundary."""
    def ck(name,value,**detail):
        check(prefix+'.'+name,value,**detail)
    n=len(caps);limits=tuple(q(x) for x in caps);eps=q(epsilon);target=q(gap)
    ck('full_input_contract',result['input_contract']==expected_contract(
        problem,caps,fees,epsilon,gap,max_boxes,max_depth,precision))
    ck('epsilon_identity',q(result['epsilon_exact'])==eps)
    points=result['points'];support=complete_support(problem)
    ck('nonempty_points',bool(points))
    keys=[]
    for j,p in enumerate(points):
        ck(f'point{j}.index',type(p['index']) is int and p['index']==j)
        action=tuple(q(x) for x in p['actions_exact']);keys.append(action)
        ck(f'point{j}.root_box',len(action)==n and all(-u<=v<=u for v,u in zip(action,limits)))
        ck(f'point{j}.cells',len(p['cells'])==n)
        for field in ('risk','original_count_cost','original_active_energy','original_total_cost'):
            lo,hi=interval(p[field]);ck(f'point{j}.{field}.ordered',lo<=hi)
        risk=interval(p['risk']);ck(f'point{j}.risk_range',0<=risk[0]<=risk[1]<=1)
        for i,c in enumerate(p['cells']):
            ck(f'point{j}.cell{i}.support',c['support']==support[i])
            for field in ('mean','second_moment','active_time'):
                lo,hi=interval(c[field]);ck(f'point{j}.cell{i}.{field}.ordered',0<=lo<=hi)
        for field,bound in zip(('original_count_cost','original_active_energy','original_total_cost'),
                               original_point_intervals(p,problem,fees)):
            stated=interval(p[field])
            ck(f'point{j}.{field}.exact_arithmetic',stated[0]<=bound[0]<=bound[1]<=stated[1])
    ck('unique_point_actions',len(set(keys))==len(keys))
    ck('root_upper_point',keys[0]==limits)
    root=points[0];root_risk=interval(root['risk'])
    if result['status'] in ('infeasible','minimum_risk_unresolved'):
        ck('early.minimum_risk',result['minimum_risk']==root['risk'])
        ck('early.only_root',len(points)==1)
        ck('early.not_qualified',result['global_optimality_gap_qualified'] is False)
        ck('early.no_owner',result['scientific_owner_writes']==0)
        ck('early.risk_decision',root_risk[0]>eps if result['status']=='infeasible'
           else root_risk[0]<=eps<root_risk[1])
        return dict(status=result['status'],points_checked=len(points),boxes_checked=0,
                    point_primitive_trust_boundary=True)
    ck('root_verified_feasible',root_risk[1]<=eps)
    selected=result['selected'];selected_id=selected['index']
    ck('selected_link',0<=selected_id<len(points) and selected==points[selected_id])
    ck('baseline_link',result['baseline_upper_action']==root)
    ck('selected_binary64',all(math.isfinite(float(v)) and q(float(v))==v for v in keys[selected_id]))
    ck('selected_original_risk',q(selected['risk'][1])<=eps)
    previous=0;accepted={0}
    for j,update in enumerate(result['incumbent_updates']):
        cur=update['selected']
        ck(f'update{j}.chain',update['previous']==previous and cur!=previous and 0<=cur<len(points))
        ck(f'update{j}.risk',q(points[cur]['risk'][1])<=eps)
        ck(f'update{j}.original_J',q(points[cur]['original_total_cost'][1])<=q(points[previous]['original_total_cost'][0]))
        accepted.add(cur);previous=cur
    ck('selected_final_update',selected_id==previous)
    _,pairs,shifted,_=fee_data(fees)
    coarse=sum((min(Fraction(0),c*k) for c,k in zip(shifted,support)),Fraction(0))
    coarse+=sum((min(Fraction(0),c*support[i]*support[j]) for i,j,c in pairs),Fraction(0))
    ck('complete_support_identity',result['initial_count_support']==support)
    ck('coarse_bound_exact',q(result['coarse_original_J_lower_exact'])==coarse)
    nodes=result['boxes'];by_id={row['id']:row for row in nodes}
    ck('node_ids',bool(nodes) and len(by_id)==len(nodes) and set(by_id)==set(range(len(nodes))))
    ck('root_box_cover',by_id[0]['parent_id'] is None and by_id[0]['depth']==0
       and tuple(map(q,by_id[0]['lower_exact']))==tuple(-u for u in limits)
       and tuple(map(q,by_id[0]['upper_exact']))==limits)
    parents={};leaf_bounds=[];frontier=[];blocked=[];visited=[];domain_failures=0
    inc_hi=q(selected['original_total_cost'][1])

    for identity in range(len(nodes)):
        row=by_id[identity];label=f'box{identity}'
        lo=tuple(map(q,row['lower_exact']));hi=tuple(map(q,row['upper_exact']))
        ck(label+'.domain',len(lo)==len(hi)==n and all(-u<=l<=h<=u for l,h,u in zip(lo,hi,limits)))
        ck(label+'.depth',type(row['depth']) is int and 0<=row['depth']<=max_depth)
        ck(label+'.incumbent_record',row['incumbent_index'] in accepted)
        decision_inc=points[row['incumbent_index']]
        ck(label+'.decision_feasible',q(decision_inc['risk'][1])<=eps)
        disposition=row['disposition']
        if 'visited_order' in row:
            visited.append((row['visited_order'],identity))
        if disposition=='evaluation_domain_unresolved':
            domain_failures+=1;parent=row['parent_id']
            inherited=coarse if parent is None else q(by_id[parent]['original_J_lower_exact'])
            ck(label+'.inherited_bound',row['parent_bound_inherited'] is True and q(row['original_J_lower_exact'])==inherited)
            ck(label+'.domain_error',row['evaluation_error']['type'] in ('ValueError','ArithmeticError') and bool(row['evaluation_error']['message']))
            ck(label+'.domain_not_popped','visited_order' not in row)
            blocked.append(identity);leaf_bounds.append(inherited)
            continue
        lp,hp=row['lower_point'],row['upper_point']
        ck(label+'.point_links',0<=lp<len(points) and 0<=hp<len(points) and keys[lp]==lo and keys[hp]==hi)
        if disposition=='risk_infeasible':
            ck(label+'.strict_risk_prune',q(points[hp]['risk'][0])>eps and row['minimum_risk_lower']==points[hp]['risk'][0])
            ck(label+'.risk_not_popped','visited_order' not in row)
            continue
        bound,components=independent_box_bound(row,points,problem,fees)
        ck(label+'.original_J_lower',q(row['original_J_lower_exact'])==bound)
        ck(label+'.bound_components',row['bound_components']==components)
        if disposition=='split':
            axis=row['axis'];middle=q(row['midpoint_exact']);children=row['children']
            widths=[(h-l)/(2*u) if u else Fraction(0) for l,h,u in zip(lo,hi,limits)]
            expected_axis=max(range(n),key=lambda i:widths[i])
            ck(label+'.split_rule',axis==expected_axis and widths[axis]>0 and row['depth']<max_depth
               and middle==(lo[axis]+hi[axis])/2 and len(children)==2 and children[0]!=children[1])
            ck(label+'.split_popped','visited_order' in row)
            for child in children:
                ck(label+f'.child{child}.exists',child in by_id and child not in parents)
                parents[child]=identity
            left,right=(by_id[x] for x in children)
            left_hi=list(hi);left_hi[axis]=middle
            right_lo=list(lo);right_lo[axis]=middle
            ck(label+'.complete_children',tuple(map(q,left['lower_exact']))==lo
               and tuple(map(q,left['upper_exact']))==tuple(left_hi)
               and tuple(map(q,right['lower_exact']))==tuple(right_lo)
               and tuple(map(q,right['upper_exact']))==hi
               and left['depth']==right['depth']==row['depth']+1)
        elif disposition=='objective_pruned':
            ck(label+'.exact_objective_prune',bound>=q(decision_inc['original_total_cost'][1]) and bound>=inc_hi)
            leaf_bounds.append(bound)
        elif disposition=='frontier':
            ck(label+'.frontier_not_popped','visited_order' not in row)
            frontier.append(identity);leaf_bounds.append(bound)
        elif disposition=='depth_or_point_unresolved':
            ck(label+'.depth_or_point',row['depth']>=max_depth or max(h-l for l,h in zip(lo,hi))==0)
            ck(label+'.blocked_popped','visited_order' in row)
            blocked.append(identity);leaf_bounds.append(bound)
        else:
            ck(label+'.known_disposition',False)
    ck('all_nodes_connected',set(parents)==set(range(1,len(nodes))))
    ck('all_parent_identities',all(by_id[j]['parent_id']==p for j,p in parents.items()))
    ck('frontier_complete',len(result['frontier_ids'])==len(set(result['frontier_ids']))
       and set(result['frontier_ids'])==set(frontier))
    ck('blocked_complete',len(result['blocked_ids'])==len(set(result['blocked_ids']))
       and set(result['blocked_ids'])==set(blocked))
    ck('disjoint_pending',not(set(frontier)&set(blocked)))

    visited.sort()
    ck('visited_order_complete',[v for v,_ in visited]==list(range(1,len(visited)+1))
       and all(type(v) is int for v,_ in visited))
    replay=[];created=set();peak=0
    def admit(identity):
        nonlocal peak
        ck(f'replay.create{identity}',identity not in created)
        created.add(identity);row=by_id[identity]
        if 'visited_order' in row or row['disposition']=='frontier':
            heapq.heappush(replay,(q(row['original_J_lower_exact']),identity))
            peak=max(peak,len(replay))
    admit(0)
    for order,identity in visited:
        ck(f'replay.visit{order}.nonempty',bool(replay))
        entry=heapq.heappop(replay)
        ck(f'replay.visit{order}.priority',entry[1]==identity)
        row=by_id[identity]
        if row['disposition']=='split':
            for child in row['children']:
                admit(child)
    ck('replay.all_created',created==set(by_id))
    ck('replay.final_frontier',{identity for _,identity in replay}==set(frontier))
    lower=min([q(selected['original_total_cost'][0])]+leaf_bounds)
    upper=q(selected['original_total_cost'][1])
    ck('global_lower',q(result['global_original_J_lower_exact'])==lower)
    ck('incumbent_upper',q(result['incumbent_original_J_upper_exact'])==upper)
    ck('global_order',lower<=q(selected['original_total_cost'][0])<=upper)
    actual_gap=upper-lower
    ck('gap_exact',q(result['global_optimality_gap_upper_exact'])==actual_gap)
    ck('target_identity',q(result['objective_gap_requested_exact'])==target)
    qualified=actual_gap<=target
    ck('qualification_exact',result['global_optimality_gap_qualified'] is qualified)
    expected_status=('gap_qualified' if qualified else
        ('work_budget_exhausted' if frontier else
         ('evaluation_domain_unresolved' if domain_failures else 'depth_or_arithmetic_unresolved')))
    ck('status_exact',result['status']==expected_status)
    errors=result['candidate_evaluation_errors']
    for j,error in enumerate(errors):
        action=tuple(map(q,error['actions_exact']))
        ck(f'candidate_error{j}.action',len(action)==n and all(-u<=v<=u and q(float(v))==v for v,u in zip(action,limits)))
        ck(f'candidate_error{j}.record',error['type'] in ('ValueError','ArithmeticError') and bool(error['message']))
    counts=result['counters']
    ck('counter.point_evaluations',counts['point_evaluations']==len(points))
    ck('counter.failures',counts['failed_point_attempts']==domain_failures+len(errors))
    ck('counter.attempts',counts['point_attempts']==len(points)+domain_failures+len(errors))
    ck('counter.boxes_created',counts['boxes_created']==len(nodes))
    ck('counter.boxes_visited',counts['boxes_visited']==len(visited)<=max_boxes)
    ck('counter.peak',counts['peak_frontier']==peak)
    ck('counter.budgets',counts['max_boxes']==max_boxes and counts['max_depth']==max_depth)
    ck('counter.no_external_science',all(counts[k]==0 for k in
        ('time_steps','sampled_paths','owner_writes','training_updates','task_episodes')))
    if result['status']=='work_budget_exhausted':
        ck('budget_retains_frontier',len(visited)==max_boxes and bool(frontier) and actual_gap>target)
    ck('limited_policy_claims',result['all_adapted_policy_optimality'] is False
       and result['full_hcsn_adoption'] is False)
    return dict(status=result['status'],points_checked=len(points),boxes_checked=len(nodes),
        leaves_checked=sum(r['disposition']!='split' for r in nodes),
        objective_gap_qualified=qualified,point_primitive_trust_boundary=True,
        independent_optimizer_or_bound_calls=0)


def freeze_sources():
    protocol=json.loads((HERE/'OPTIMIZER_PROTOCOL.json').read_text())
    baseline_path=HERE/'CONSTANT_COST_SOURCE_FREEZE.json'
    baseline_bytes=baseline_path.read_bytes()
    if hashlib.sha256(baseline_bytes).hexdigest()!=protocol['baseline_science_freeze_sha256']:
        raise ValueError('baseline scientific freeze identity differs')
    current=identities();baseline=json.loads(baseline_bytes)
    if {n:current[n] for n in OLD_SOURCES}!=baseline['sha256']:
        raise ValueError('one of the original nine dependencies changed')
    target=HERE/'OPTIMIZER_SOURCE_FREEZE.json'
    with target.open('x') as f:
        json.dump(dict(schema='hcsn_optimizer_source_v1',
            baseline_science_freeze_sha256=protocol['baseline_science_freeze_sha256'],
            sha256=current),f,indent=2)
        f.write('\n')
    print(target.name,flush=True)


def qualify(output):
    output.mkdir(parents=True,exist_ok=False)
    checks=[];cases=[];structural=[];rejections=[];references=[]
    protocol={};before={};after={};error=None;status='running'
    calls=0;boundary_probes=0;science_wall=None;science_cpu=None
    started=datetime.now(timezone.utc).isoformat()
    wall=time.perf_counter();cpu=time.process_time()
    def check(name,condition,**detail):
        row=dict(name=name,passed=bool(condition))
        if not condition:
            row['details']=detail
        checks.append(row)
        if not condition:
            raise AssertionError(name)
    def snapshot(problem,caps,fees,epsilon,gap,boxes,depth):
        return json.dumps([problem,caps,fees,epsilon,gap,boxes,depth],
                          sort_keys=True,default=str)
    try:
        protocol=json.loads((HERE/'OPTIMIZER_PROTOCOL.json').read_text())
        frozen=json.loads((HERE/'OPTIMIZER_SOURCE_FREEZE.json').read_text())
        before=identities();dump(output/'SOURCE_BEFORE.json',before)
        check('source_identity_before',before==frozen['sha256'])
        baseline_bytes=(HERE/'CONSTANT_COST_SOURCE_FREEZE.json').read_bytes()
        check('baseline_freeze_identity',hashlib.sha256(baseline_bytes).hexdigest()==
              protocol['baseline_science_freeze_sha256']==frozen['baseline_science_freeze_sha256'])
        check('original_nine_unchanged',{n:before[n] for n in OLD_SOURCES}==json.loads(baseline_bytes)['sha256'])
        from constant_policy_optimizer import optimize_constant_policy
        from constant_policy_cost import evaluate_constant_policy
        import constant_cost_reference as reference
        import mpmath as mp
        mp.mp.dps=protocol['reference_digits']
        science_wall=time.perf_counter();science_cpu=time.process_time()
        def run_record(case,collection):
            nonlocal calls
            problem=deepcopy(case['problem']);caps=deepcopy(case['caps']);fees=deepcopy(case['fees'])
            eps=case['epsilon'];gap=q(case['objective_gap_exact'])
            boxes,depth=case['max_boxes'],case['max_depth']
            saved=snapshot(problem,caps,fees,eps,gap,boxes,depth)
            expected=expected_contract(problem,caps,fees,eps,gap,boxes,depth,protocol['precision'])
            record=dict(id=case['id'],expected_input_contract=expected)
            collection.append(record)
            print(json.dumps(dict(stage='optimizer_start',id=case['id'],
                                  max_boxes=boxes,gap_exact=str(gap))),flush=True)
            calls+=1
            result=optimize_constant_policy(problem,caps,fees,eps,gap,
                max_boxes=boxes,max_depth=depth,precision=protocol['precision'])
            record['candidate']=result
            dump(output/(case['id']+'_OPTIMIZER.json'),record)
            check(case['id']+'.input_unchanged',saved==snapshot(problem,caps,fees,eps,gap,boxes,depth))
            record['independent_record_audit']=audit_saved_result(
                result,problem,caps,fees,eps,gap,boxes,depth,protocol['precision'],check,case['id'])
            print(json.dumps(dict(stage='optimizer_checked',id=case['id'],status=result['status'],
                gap_exact=result.get('global_optimality_gap_upper_exact'))),flush=True)
            return result
        def enclosed(name,values,truth):
            lo,hi=map(mp.mpf,values)
            check(name+'.contains_density_reference',lo<=truth<=hi,
                  interval=values,reference=mp.nstr(truth,mp.mp.dps))
            width=(hi-lo)/(1+abs(truth))
            check(name+'.scaled_width',0<=width<=mp.mpf(protocol['maximum_scaled_interval_width']),
                  scaled_width=mp.nstr(width,40))
        for case in protocol['cases']:
            result=run_record(case,cases)
            check(case['id']+'.incumbent_exists','selected' in result)
            mapping={tuple(map(q,p['actions_exact'])):p for p in result['points']}
            chosen=[('selected',result['selected']),
                    ('upper',mapping[tuple(map(q,case['caps']))]),
                    ('lower',mapping[tuple(-q(u) for u in case['caps'])])]
            for role,p in chosen:
                actions=[q(u) for u in p['actions_exact']]
                truth=reference.evaluate(case['problem'],actions,case['fees'])
                saved=dict(id=case['id'],role=role,actions_exact=[str(u) for u in actions],
                    values={k:mp.nstr(truth[k],mp.mp.dps) for k in
                            ('risk','original_count_cost','original_active_energy','original_total_cost')},
                    cells=[{k:mp.nstr(c[k],mp.mp.dps) for k in
                            ('mean','second_moment','active_time')} for c in truth['cells']])
                references.append(saved)
                for field in ('risk','original_count_cost','original_active_energy','original_total_cost'):
                    enclosed(case['id']+'.'+role+'.'+field,p[field],truth[field])
                for i,(row,ref) in enumerate(zip(p['cells'],truth['cells'])):
                    for field in ('mean','second_moment','active_time'):
                        enclosed(f"{case['id']}.{role}.cell{i}.{field}",row[field],ref[field])
            dump(output/(case['id']+'_OPTIMIZER.json'),cases[-1])

        originals={c['id']:c for c in protocol['cases']}
        for name in protocol['structural_checks']:
            base='pair_shared_event' if name in (
                'one_box_budget_retains_frontier','known_two_cell_infeasible',
                'minimum_risk_interval_midpoint_unresolved') else 'single_moderate_fee'
            case=deepcopy(originals[base]);case['id']='guard_'+name
            probe=None
            if name=='one_box_budget_retains_frontier':
                case.update(max_boxes=1,objective_gap_exact='1/1000000000000')
            elif name=='known_two_cell_infeasible':
                case['epsilon']=.07
            elif name=='minimum_risk_interval_midpoint_unresolved':
                boundary_probes+=1
                probe=evaluate_constant_policy(case['problem'],case['caps'],case['caps'],
                                               case['fees'],precision=protocol['precision'])
                lo,hi=interval(probe['risk'])
                check(name+'.positive_interval_width',lo<hi)
                case['epsilon']=(lo+hi)/2
            elif name=='zero_caps':
                case['caps']=[0.0]*len(case['caps']);case['epsilon']=1.0
            elif name=='zero_horizon':
                case['problem']['duration']=0
            elif name=='lower_endpoint_domain_unresolved':
                guard=protocol['domain_guard'];cell=case['problem']['cells'][0]
                for field in ('beta','diffusion','coordinate','refractory'):
                    cell[field]=guard[field]
                case['problem']['duration']=guard['duration']
                case['caps']=[guard['cap']];case['epsilon']=guard['epsilon']
            else:
                raise ValueError('unknown structural check '+name)
            result=run_record(case,structural)
            if probe is not None:
                structural[-1]['boundary_probe']=probe
            if name=='one_box_budget_retains_frontier':
                check(name+'.retained',result['status']=='work_budget_exhausted'
                      and result['global_optimality_gap_qualified'] is False
                      and len(result['frontier_ids'])>0 and result['counters']['boxes_visited']==1)
            elif name=='known_two_cell_infeasible':
                check(name+'.strict',result['status']=='infeasible'
                      and q(result['minimum_risk'][0])>q(case['epsilon']))
            elif name=='minimum_risk_interval_midpoint_unresolved':
                check(name+'.unresolved',result['status']=='minimum_risk_unresolved'
                      and result['global_optimality_gap_qualified'] is False)
            elif name=='zero_caps':
                check(name+'.only_zero',all(q(x)==0 for x in result['selected']['actions_exact'])
                      and result['global_optimality_gap_qualified'] is True)
            elif name=='zero_horizon':
                check(name+'.exact_zero',interval(result['selected']['original_total_cost'])==(0,0)
                      and q(result['global_optimality_gap_upper_exact'])==0)
            elif name=='lower_endpoint_domain_unresolved':
                check(name+'.retained',result['status']=='evaluation_domain_unresolved'
                      and result['global_optimality_gap_qualified'] is False
                      and result['blocked_ids']==[0] and result['frontier_ids']==[]
                      and result['counters']['failed_point_attempts']==1)
            dump(output/(case['id']+'_OPTIMIZER.json'),structural[-1])
        for name in protocol['parameter_rejections']:
            case=deepcopy(protocol['cases'][0])
            problem,caps,fees=case['problem'],case['caps'],case['fees']
            eps=case['epsilon'];gap=q(case['objective_gap_exact'])
            boxes,depth=case['max_boxes'],case['max_depth']
            if name=='negative_epsilon':eps=-.1
            elif name=='epsilon_above_one':eps=1.1
            elif name=='zero_objective_gap':gap=0
            elif name=='negative_objective_gap':gap=-1
            elif name=='zero_box_budget':boxes=0
            elif name=='excess_box_budget':boxes=4097
            elif name=='boolean_box_budget':boxes=True
            elif name=='zero_depth':depth=0
            elif name=='excess_depth':depth=81
            elif name=='boolean_depth':depth=True
            elif name=='negative_cap':caps=[-1.0]
            elif name=='nonrepresentable_cap':caps=[Fraction(1,10)]
            elif name=='nonfinite_cap':caps=[float('inf')]
            elif name=='wrong_cap_dimension':caps=[]
            elif name=='invalid_prior':fees['prior_counts']=[65]
            elif name=='zero_temperature':fees['temperature']=0
            elif name=='changed_problem_field':problem['undeclared']=1
            else:raise ValueError('unknown rejection '+name)
            saved=snapshot(problem,caps,fees,eps,gap,boxes,depth)
            calls+=1
            try:
                optimize_constant_policy(problem,caps,fees,eps,gap,
                    max_boxes=boxes,max_depth=depth,precision=protocol['precision'])
            except (ValueError,ArithmeticError) as exc:
                rejections.append(dict(id=name,type=type(exc).__name__,message=str(exc)))
                check(name+'.rejected',True)
            else:
                check(name+'.rejected',False)
            check(name+'.input_unchanged',saved==snapshot(problem,caps,fees,eps,gap,boxes,depth))
        after=identities()
        check('source_identity_after',after==before)
        status='passed'

    except Exception as exc:
        status='failed'
        error=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    finally:
        finished=datetime.now(timezone.utc).isoformat()
        if not after:
            try:
                after=identities()
            except Exception as exc:
                after={'readback_error':type(exc).__name__+': '+str(exc)}
        main_done=[r for r in cases if 'independent_record_audit' in r]
        outcomes=[]
        for record in main_done:
            value=record['candidate'];selected=value.get('selected')
            row=dict(id=record['id'],status=value['status'],
                     gap_qualified=value['global_optimality_gap_qualified'])
            if selected is not None:
                base=value['baseline_upper_action']
                difference=(q(selected['original_total_cost'][0])-q(base['original_total_cost'][1]),
                            q(selected['original_total_cost'][1])-q(base['original_total_cost'][0]))
                relation=('same_policy' if selected['index']==base['index'] else
                          ('strictly_lower' if difference[1]<0 else
                           ('nonincreasing' if difference[1]==0 else 'unresolved')))
                row.update(actions_exact=selected['actions_exact'],
                    original_J_selected_minus_upper=[str(x) for x in difference],
                    cost_relation=relation,
                    global_gap_upper_exact=value['global_optimality_gap_upper_exact'])
            outcomes.append(row)
        summary=dict(schema=protocol.get('schema','hcsn_constant_policy_optimizer_v1'),
            status=status,error=error,started_utc=started,finished_utc=finished,
            total_wall_seconds=time.perf_counter()-wall,total_cpu_seconds=time.process_time()-cpu,
            scientific_wall_seconds=None if science_wall is None else time.perf_counter()-science_wall,
            scientific_cpu_seconds=None if science_cpu is None else time.process_time()-science_cpu,
            assertions=len(checks),optimizer_invocations=calls,boundary_probe_evaluations=boundary_probes,
            independent_density_reference_points=len(references),
            completed=dict(main_cases=len(main_done),
                           structural_checks=sum('independent_record_audit' in r for r in structural),
                           parameter_rejections=len(rejections)),
            optimization_outcomes=outcomes,
            qualified_main_gaps=sum(r['gap_qualified'] for r in outcomes),
            unresolved_main_gaps=sum(not r['gap_qualified'] for r in outcomes),
            all_requested_main_gaps_qualified=bool(protocol.get('cases')) and
                len(main_done)==len(protocol.get('cases',[])) and all(r['gap_qualified'] for r in outcomes),
            independent_checker=dict(optimizer_bound_calls=0,optimizer_replay_calls=0,
                exact_saved_record_arithmetic=True,all_leaf_coverage=True,
                point_primitive_trust_boundary=True,
                jointly_forged_all_point_primitives_detection_claim=False),
            source_sha256=before,environment=dict(python=sys.version,platform=platform.platform(),
                mpmath=getattr(sys.modules.get('mpmath'),'__version__',None)),
            time_steps=0,sampled_paths=0,owner_writes=0,training_updates=0,task_episodes=0,
            all_adapted_policy_optimality=False,all_hcsn_blockers_closed=False)
        main_index=[];guard_index=[]
        for collection,index in ((cases,main_index),(structural,guard_index)):
            for record in collection:
                name=record['id']+'_OPTIMIZER.json'
                dump(output/name,record)
                index.append(dict(id=record['id'],file=name,
                    status=record.get('candidate',{}).get('status','incomplete'),
                    independent_record_audit=record.get('independent_record_audit')))
        for name,data in [('SUMMARY',summary),('CHECKS',checks),('CASES_INDEX',main_index),
                          ('STRUCTURAL_INDEX',guard_index),('PARAMETER_REJECTIONS',rejections),
                          ('DENSITY_REFERENCES',references),('SOURCE_AFTER',after)]:
            dump(output/(name+'.json'),data)
        print(json.dumps(summary,ensure_ascii=False,allow_nan=False),flush=True)
    if status!='passed':
        raise SystemExit(1)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--freeze',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.freeze:
        freeze_sources()
    elif args.output:
        qualify(args.output.resolve())
    else:
        parser.error('--freeze or --output required')
