"""Nine fixed future algebra groups. Author does not execute this module."""
from fractions import Fraction as F
from exact_policy_lp import Problem,Constraint,dot
from ratio_lp import solve_ratio,verify_solution,robust_ratio_bounds
from realization import problem_record,problem_from_record,collapse_identical_features,lift_policy

def redundant(rows,actions):
    return tuple(Constraint('quality_'+str(j),(F(1),)*(rows*actions),F(1)) for j in range(4))

def qualify(call):
    groups=[];checks=0;solves=[]
    def invoke(label,p,r):
        result=call(label,{'problem':problem_record(p),'ratios':r},lambda:solve_ratio(p,r))
        solves.append(result)
        return result
    def complete(name,inputs,returns,tests):
        nonlocal checks
        value={'name':name,'inputs':inputs,'returns':returns,'checks':tests}
        call(name+'.complete',{'name':name},lambda:value)
        checks+=len(tests)
        if not all(tests.values()):raise AssertionError(name)
        groups.append(value)

    p=Problem((F(1),),((F(1),F(2),F(3)),),redundant(1,3));r=(F(2),)
    a=invoke('B01.solve',p,r)
    v=call('B01.verify',{'problem':problem_record(p),'ratios':r,'result':a},lambda:verify_solution(p,r,a))
    complete('B01',{'problem':problem_record(p),'ratios':r},(a,v),{
        'bounded_vertex_value':a['value']==F(7,4),
        'bounded_positive_policy':a['policy']==((F(1,2),F(1,4),F(1,4)),),
        'independent_primal_dual_check':v['passed']})

    r=(F(1),);a=invoke('B02.solve',p,r)
    complete('B02',{'problem':problem_record(p),'ratios':r},a,{
        'uniform_point':a['policy']==((F(1,3),)*3,),
        'fixed_row_cost':a['value']==F(2) and a['dual']['kind']=='all_rows_fixed'})

    gates=(Constraint('first_mass',(F(1),F(1,2),F(1,2)),F(11,16)),)+redundant(1,3)[1:]
    p=Problem((F(1),),((F(1),F(2),F(3)),),gates);r=(F(2),);a=invoke('B03.solve',p,r)
    complete('B03',{'problem':problem_record(p),'ratios':r},a,{
        'quality_cut_creates_three_levels':a['policy']==((F(3,8),F(5,12),F(5,24)),),
        'exact_intersection_value':a['value']==F(11,6),
        'nonvertex_of_original_ratio_body':a['vertex_witness']['dimension']==1})

    gates=(Constraint('global_quality',(F(1),F(1,4),F(1),F(1,4)),F(9,16)),)+redundant(2,2)[1:]
    p=Problem((F(1,3),F(2,3)),((F(1,4),F(1,2)),(F(1,2),F(1,4))),gates)
    r=(F(2),F(2));a=invoke('B04.solve',p,r)
    complete('B04',{'problem':problem_record(p),'ratios':r},a,{
        'context_coupled_policy':a['policy']==((F(7,12),F(5,12)),(F(1,3),F(2,3))),
        'context_coupled_value':a['value']==F(49,144),
        'active_global_gate':dot(gates[0].coefficients,a['x'])==F(9,16)})

    p=Problem((F(1,2),F(1,2)),((F(1),F(2)),(F(2),F(1))),redundant(2,2));r=(F(2),F(2))
    a=invoke('B05.free_rows',p,r);features=((F(0),F(1)),(F(0),F(1)))
    c=call('B05.collapse',{'problem':problem_record(p),'ratios':r,'features':features},lambda:collapse_identical_features(p,r,features))
    cp=problem_from_record(c['problem']);b=invoke('B05.shared_observation',cp,c['ratios'])
    lifted=call('B05.lift',{'collapse':c,'policy':b['policy']},lambda:lift_policy(c,b['policy']))
    complete('B05',{'problem':problem_record(p),'ratios':r,'features':features},(a,c,b,lifted),{
        'row_oracle_value':a['value']==F(4,3),
        'shared_observation_value':b['value']==F(3,2),
        'strict_unrealizability_ratio':b['value']/a['value']==F(9,8),
        'same_visible_rows_same_policy':lifted['policy'][0]==lifted['policy'][1],
        'all_support_positive':all(x>0 for row in lifted['policy'] for x in row)})

    costs=(F(1,2),)+(F(3,4),)*4
    gates=tuple(Constraint('modality_'+str(m),tuple(F(1,2) if a==m else F(1) for i in range(2) for a in range(5)),F(15,16)) for m in range(1,5))
    p=Problem((F(1,2),F(1,2)),(costs,costs),gates);r=(F(2),F(2));a=invoke('B06.full_shape',p,r)
    v=call('B06.verify',{'problem':problem_record(p),'ratios':r,'result':a},lambda:verify_solution(p,r,a))
    complete('B06',{'problem':problem_record(p),'ratios':r},(a,v),{
        'full_shape_value':a['value']==F(2,3),
        'all_face_intersections':a['stats']['systems']==a['stats']['declared_systems']==113560,
        'exact_global_lower':a['dual']['lower_bound']==a['value'],
        'complete_witness_check':v['passed']})

    intervals=tuple(('quality_'+str(j),(F(1),F(1)),(F(1),F(1)),F(1),F(1)) for j in range(4))
    inputs={'weights':(F(1),),'cost_lower':((F(1),F(2)),),'cost_upper':((F(1),F(2)),),
        'ratio_lower':(F(2),),'ratio_upper':(F(3),),'constraint_intervals':intervals}
    a=call('B07.bounds',inputs,lambda:robust_ratio_bounds(**inputs))
    solves.extend((a['relaxed'],a['conservative']))
    complete('B07',inputs,a,{'bounded_feasible':a['status']=='BOUNDED_FEASIBLE',
        'outer_larger_ratio_lower':a['cost_lower']==F(5,4),
        'inner_smaller_ratio_upper':a['cost_upper']==F(4,3),
        'exact_gap_ratio':a['gap_exponential_ratio']==F(16,15)})

    inputs={'eta':F(4),'rho':F(1,20),'kappa':F(0),'risk_A':F(0),'fees':F(0),
        'child_terminal_moments':(F(1),F(1,16)),
        'old_child_policy':(F(1,3),F(2,3)),'new_child_policy':(F(2,3),F(1,3)),
        'stop_moment':F(9,16),'old_root_policy':(F(2,3),F(1,3)),
        'new_root_policy':(F(1,3),F(2,3)),'policy_ratio':F(2)}
    def counterexample():
        old=dot(inputs['old_child_policy'],inputs['child_terminal_moments'])
        new=dot(inputs['new_child_policy'],inputs['child_terminal_moments'])
        beta=F(1)/(F(1)+inputs['rho']);upper=F(1,2);lower=new
        po,pn=inputs['old_root_policy'],inputs['new_root_policy'];stop=inputs['stop_moment']
        old_root_upper=po[0]*stop+po[1]*upper
        new_root_lower=pn[0]*stop+pn[1]*lower
        return {'old_child_moment':old,'new_child_moment':new,'beta':beta,
            'old_power':old**20,'half_power':upper**21,
            'old_continuation_moment_upper':upper,'new_continuation_moment_lower':lower,
            'old_root_moment_upper':old_root_upper,'new_root_moment_lower':new_root_lower,
            'frozen_table_cost_improvement_lower':(po[0]-pn[0])*stop+(po[1]-pn[1])*upper,
            'actual_moment_deterioration_lower':new_root_lower-old_root_upper,
            'interpretation':'Strict inequalities use positive fractional-power monotonicity; no log/exp/cubic evaluation'}
    a=call('B08.root_only_counterexample',inputs,counterexample)
    complete('B08',inputs,a,{'strict_old_continuation_upper':a['old_child_moment']==F(3,8) and a['new_child_moment']==F(11,16) and a['beta']==F(20,21) and a['old_power']<a['half_power'],
        'root_frozen_table_improves':a['frozen_table_cost_improvement_lower']>0,
        'actual_root_utility_decreases':a['new_root_moment_lower']-a['old_root_moment_upper']==F(5,48)>0})

    p=Problem((F(1),),((F(1),F(2)),),redundant(1,2));rejected=[]
    fifth=Problem(p.weights,p.costs,p.constraints+(Constraint('fifth',(F(1),F(1)),F(1)),))
    reversed_input={'weights':p.weights,'cost_lower':p.costs,'cost_upper':p.costs,
        'ratio_lower':(F(3),),'ratio_upper':(F(2),),'constraint_intervals':intervals}
    tests=(
        ('ratio_below_one',{'problem':problem_record(p),'ratios':(F(1,2),)},lambda:solve_ratio(p,(F(1,2),))),
        ('float_ratio',{'problem':problem_record(p),'ratios':(2.0,)},lambda:solve_ratio(p,(2.0,))),
        ('fifth_global_gate',{'problem':problem_record(fifth),'ratios':(F(2),)},lambda:solve_ratio(fifth,(F(2),))),
        ('reversed_ratio_interval',reversed_input,lambda:robust_ratio_bounds(**reversed_input)),
    )
    for label,request,fn in tests:
        try:call('B09.'+label,request,fn)
        except (TypeError,ValueError) as error:rejected.append({'name':label,'type':type(error).__name__,'message':str(error)})
        else:raise AssertionError('Missing predeclared rejection '+label)
    complete('B09',{'rejection_requests':tuple((x[0],x[1]) for x in tests)},tuple(rejected),{'four_exact_rejections':len(rejected)==4})
    systems=sum(s['stats']['systems'] for s in solves)
    dual_systems=sum(s['dual']['bases_visited'] for s in solves)
    if len(groups)!=9 or checks!=28 or len(solves)!=9 or systems!=113703:
        raise AssertionError('Fixed group/assertion/complete-enumeration counts')
    return {'schema':'ndu.bounded-ratio-policy.exact-nine.v1','passed':True,'groups':tuple(groups),
        'group_count':9,'assertions':checks,'expected_requests':26,'expected_returns':22,
        'expected_rejections':4,'expected_frames':52,'successful_solve_calls':len(solves),
        'complete_primal_systems':systems,'dual_systems_visited':dual_systems,
        'model_target_exp_log_calls':0,
        'scope':'Finite rational control LP and necessary alias restriction; no learned actor or generator training'}
