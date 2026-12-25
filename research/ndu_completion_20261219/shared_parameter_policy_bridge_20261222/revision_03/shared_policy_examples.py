"""Fourteen fixed rational boundary checks; source only until separately authorized.
Consumes the already frozen Exact object. No model, LP, SDE, or old main invocation.
"""
CASE_NAMES = (
    "shared_class_rectangular_gap",
    "shared_parameter_root_only_failure",
    "projected_positive_margin_with_L2",
    "average_projection_loss_is_not_uniform",
    "root_improvement_with_unreachable_loss",
    "sharp_projection_debt_propagation",
    "exact_projection_unknown_bridge_failure",
    "encoder_initialization_shift",
    "control_dependent_law_and_Z_admission",
    "first_passage_tangency",
    "robust_first_passage_sign_bracket",
    "reset_amplification_and_paid_stop",
    "rare_event_general_utility_gap",
    "finite_gain_consumed_by_two_lift_errors",
)

def need(ok,code):
    if not ok:raise ValueError(code)

def vec(q,*entries):return tuple(q.number(x) for x in entries)
def strings(values):return [str(x) for x in values]

def matrix(q,*rows):
    need(1<=len(rows)<=3 and all(len(row)==len(rows) for row in rows),"fixed_small_matrix")
    return tuple(vec(q,*row) for row in rows)

def apply(q,reward,M,v):
    need(len(reward)==len(M)==len(v),"fixed_affine_dimensions")
    return tuple(q.add(r,q.dot(row,v)) for r,row in zip(reward,M,strict=True))

def value(q,reward,M):
    n=len(reward)
    need(1<=n<=3 and len(M)==n and all(len(row)==n for row in M)
         and all(x>=0 and (j>i or x==0) for i,row in enumerate(M) for j,x in enumerate(row)),
         "nonnegative_strict_DAG_matrix")
    out=[q.number("0") for _ in range(n)]
    for i in reversed(range(n)):out[i]=q.add(reward[i],q.dot(M[i],out))
    result=tuple(out)
    need(apply(q,reward,M,result)==result,"exact_fixed_policy_equation")
    return result

def differences(q,left,right):
    return tuple(q.add(a,-b) for a,b in zip(left,right,strict=True))

def debt(q,b,M):
    zero=q.number("0")
    eps=tuple(max(zero,-x) for x in b)
    E=value(q,eps,M)
    lower=tuple(q.add(x,-q.dot(row,E)) for x,row in zip(b,M,strict=True))
    need(all(x>=-y for x,y in zip(lower,E,strict=True)),"debt_lower_envelope")
    return E,lower

def shared_gap(q):
    M=matrix(q,("0","1"),("0","0"))
    old=value(q,vec(q,"2","0"),M);other=value(q,vec(q,"0","2"),M)
    teacher=value(q,vec(q,"2","2"),M)
    need(old[0]==other[0]==q.number("2") and teacher[0]==q.number("4"),"rectangular_upper_not_realized")
    return dict(shared_parameter_values=[strings(old),strings(other)],teacher_value=strings(teacher),
                realized_root_supremum=str(max(old[0],other[0])),teacher_is_shared_realizable=False)

def shared_root_loss(q):
    M=matrix(q,("0","1"),("0","0"));old=value(q,vec(q,"0","0"),M)
    rewards=vec(q,"3","-4");new=value(q,rewards,M)
    advantage=differences(q,apply(q,rewards,M,old),old)
    E,lower=debt(q,advantage,M)
    need(advantage==vec(q,"3","-4") and new==vec(q,"-1","-4")
         and lower[0]==new[0] and advantage[0]>0,"shared_theta_bad_successor")
    return dict(theta0="0",theta1="1",old_value=strings(old),new_value=strings(new),
                root_reward_rule="3*theta",child_reward_rule="-4*theta",
                advantage=strings(advantage),E=strings(E),lower=strings(lower))

def projected_positive(q):
    M0=matrix(q,("0","1"),("0","0"));M1=matrix(q,("0","2"),("0","0"))
    old_reward=vec(q,"0","0");teacher_reward=vec(q,"1","1");new_reward=vec(q,"3/4","3/4")
    old=value(q,old_reward,M0);new=value(q,new_reward,M1);critic=vec(q,"1/4","1/4")
    old_backup=apply(q,old_reward,M0,critic);teacher=apply(q,teacher_reward,M1,critic)
    candidate=apply(q,new_reward,M1,critic)
    residual=tuple(abs(x) for x in differences(q,critic,old_backup));D=value(q,residual,M0)
    delta=differences(q,teacher,candidate);gain=differences(q,teacher,old_backup)
    b=tuple(q.add(q.add(g,-d),-q.add(q.dot(m0,D),q.dot(m1,D)))
            for g,d,m0,m1 in zip(gain,delta,M0,M1,strict=True))
    E,lower=debt(q,b,M1)
    need(D==vec(q,"1/4","1/4") and delta==vec(q,"1/4","1/4")
         and b==vec(q,"1/4","3/4") and E==vec(q,"0","0")
         and new==vec(q,"9/4","3/4") and lower[0]>0
         and lower[0]<=q.add(new[0],-old[0]),"positive_margin_pays_shared_projection_and_critic")
    return dict(old_value=strings(old),new_value=strings(new),critic=strings(critic),
                old_backup=strings(old_backup),teacher_backup=strings(teacher),candidate_backup=strings(candidate),
                residual=strings(residual),D=strings(D),delta=strings(delta),teacher_gain=strings(gain),
                b=strings(b),E=strings(E),lower=strings(lower),true_bridge_errors=["0","0"],
                candidate_L_root="2",claim="finite affine recursive example, not probability row")

def average_loss(q):
    M=matrix(q,("0","1"),("0","0"))
    teacher=value(q,vec(q,"0","1"),M);actual=value(q,vec(q,"0","0"),M)
    old=value(q,vec(q,"0","1/2"),M)
    delta=vec(q,"0","1");weights=vec(q,"1023/1024","1/1024");average=q.dot(weights,delta)
    true_loss=q.add(teacher[0],-actual[0]);relative=q.add(actual[0],-old[0])
    need(average==q.number("1/1024") and true_loss==q.number("1")
         and relative==q.number("-1/2"),"mean_realization_loss_cannot_replace_uniform_bound")
    return dict(training_weights=strings(weights),per_state_delta=strings(delta),
                average_delta=str(average),teacher_root_loss=str(true_loss),candidate_old_root_change=str(relative))

def root_only_safe(q):
    M=matrix(q,("0","1","0"),("0","0","0"),("0","0","0"))
    old=value(q,vec(q,"0","0","100"),M);reward1=vec(q,"1","0","0");new=value(q,reward1,M)
    b=differences(q,apply(q,reward1,M,old),old);E,lower=debt(q,b,M)
    need(b==vec(q,"1","0","-100") and E==vec(q,"0","0","100")
         and lower[0]==q.number("1") and new[0]>old[0],"root_gate_can_allow_uninfluential_state_loss")
    return dict(state_order=["r","a","b"],actual_candidate_matrix=[strings(row) for row in M],
                old_value=strings(old),new_value=strings(new),b=strings(b),E=strings(E),
                lower=strings(lower),statewise_gate=False,root_strict_gate=True)

def sharp_debt(q):
    M=matrix(q,("0","2"),("0","0"));b=vec(q,"-1/8","-1/4")
    actual=value(q,b,M);E,lower=debt(q,b,M)
    need(actual==vec(q,"-5/8","-1/4") and E==vec(q,"5/8","1/4")
         and lower==actual,"projection_error_amplification_bound_attained")
    return dict(teacher_reward=["0","0"],candidate_reward=strings(b),candidate_value=strings(actual),
                realization_delta=["1/8","1/4"],E=strings(E),lower=strings(lower),root_L="2")

def unknown_bridge(q):
    baseline,reference,actual,tau=vec(q,"0","1/4","-1/4","1/2")
    lower=q.add(q.add(reference,-baseline),-tau)
    need(abs(q.add(actual,-reference))==tau and lower==actual and reference>baseline>actual,
         "exact_projection_does_not_remove_true_bridge")
    return dict(baseline=str(baseline),teacher_and_candidate_reference=str(reference),
                actual_candidate=str(actual),realization_delta="0",critic_D="0",tau=str(tau),lower=str(lower))

def encoder_shift(q):
    zero,one,half=vec(q,"0","1","1/2")
    def conditional(theta,h):return q.add(q.mul(half,theta),-h)
    old=conditional(zero,zero);new_at_old=conditional(one,zero);new=conditional(one,one)
    fixed_state_deltas=tuple(q.add(conditional(one,h),-conditional(zero,h)) for h in (zero,one))
    transport=abs(q.add(new,-new_at_old));lower=q.add(q.add(new_at_old,-old),-transport)
    need(fixed_state_deltas==(half,half) and new==q.number("-1/2")
         and transport==one and lower==q.add(new,-old),"encoder_shift_cannot_be_removed_by_statewise_gate")
    return dict(encoder_rule="E_theta(x)=theta",conditional_rule="V_theta(h)=theta/2-h",
                fixed_state_deltas=strings(fixed_state_deltas),old_root=str(old),wrong_fixed_initial_root=str(new_at_old),
                new_root=str(new),initialization_transport_bound=str(transport),root_lower=str(lower))

def controlled_law(q):
    h,one,two=vec(q,"1/2","1","2");xs=vec(q,"-1","0","1");laws=[]
    for sigma in vec(q,"1","2"):
        variance=q.mul(h,q.mul(sigma,sigma));side=q.div(variance,two)
        p=(side,q.add(one,-variance),side)
        second=q.dot(p,tuple(q.mul(x,x) for x in xs))
        need(q.total(p)==one and q.dot(p,xs)==0 and second==variance,"formal_three_point_moments")
        laws.append(dict(sigma=str(sigma),weights=strings(p),nonnegative=all(x>=0 for x in p),variance=str(variance)))
    coefficients=[]
    for sigma in vec(q,"1","1/4"):
        ratio=q.div(h,sigma)
        coefficients.append(tuple(q.div(q.add(one,sign),two) for sign in (ratio,-ratio)))
    higher=vec(q,"0","1");bad=q.dot(coefficients[1],higher)
    need(laws[0]["nonnegative"] and not laws[1]["nonnegative"]
         and coefficients[0]==vec(q,"3/4","1/4") and coefficients[1]==vec(q,"3/2","-1/2")
         and bad==q.number("-1/2"),"admission_is_control_and_Z_definition_specific")
    return dict(physical_grid_candidates=laws,discrete_Z_coefficients=[strings(c) for c in coefficients],
                raised_child_result=str(bad),two_discrete_Z_operators_are_the_same_continuous_BSDE_claimed=False)

def quadratic_minimum(q,a,b,c,left,right):
    need(a>0,"positive_declared_quadratic")
    vertex=q.div(-b,q.mul(q.number("2"),a))
    need(left<=vertex<=right,"interior_known_polynomial_minimizer")
    minimum=q.add(q.add(q.mul(a,q.mul(vertex,vertex)),q.mul(b,vertex)),c)
    return vertex,minimum

def passage_tangency(q):
    a,b,c,left,right=vec(q,"1","-2","1","0","2");vertex,minimum=quadratic_minimum(q,a,b,c,left,right)
    rows=[]
    for eps in vec(q,"1/16","1/256"):
        shifted=q.add(c,eps);other_vertex,other_min=quadratic_minimum(q,a,b,shifted,left,right)
        need(vertex==other_vertex==q.number("1") and minimum==0 and other_min==eps>0,
             "unique_tangent_zero_disappears_under_uniform_positive_shift")
        gap=q.add(right,-vertex)
        rows.append(dict(uniform_path_error=str(eps),true_stop=str(vertex),approximate_stop=str(right),
                         true_minimum=str(minimum),approximate_minimum=str(other_min),stopping_payoff_gap=str(gap)))
    return dict(domain="x>0",horizon="2",true_coefficients=strings((a,b,c)),rows=rows,
                proof="positive quadratic has a unique zero at its interior vertex; shifted minimum is positive")

def robust_bracket(q):
    tau,eps,delta,two=vec(q,"1","1/16","1/8","2")
    early,late=q.add(tau,-delta),q.add(tau,delta)
    free_early,free_late=q.add(tau,-early),q.add(tau,-late)
    noisy_early_lower=q.add(free_early,-eps);noisy_late_upper=q.add(free_late,eps)
    modulus=q.mul(two,delta)
    need(free_early>=q.mul(two,eps) and free_late<=-q.mul(two,eps)
         and noisy_early_lower>0 and noisy_late_upper<0 and modulus==q.number("1/4"),
         "uniform_error_plus_observed_crossing_signs")
    return dict(free_path="1-t",true_stop=str(tau),boundary_error=str(eps),stop_bracket=strings((early,late)),
                before_lower=str(noisy_early_lower),observed_after_upper=str(noisy_late_upper),
                assumed_payoff_time_L="2",payoff_error_bound=str(modulus),conditional_on_full_path_and_detection_contract=True)

def reset_budget(q):
    error=q.number("0");factor,local=vec(q,"2","1/8");errors=[]
    for _ in range(3):error=q.add(q.mul(factor,error),local);errors.append(error)
    budget,per_reset,stop=vec(q,"1","1/4","1/4")
    safe=q.add(q.mul(q.number("3"),per_reset),stop);unsafe=q.add(q.mul(q.number("4"),per_reset),stop)
    need(tuple(errors)==vec(q,"1/8","3/8","7/8") and safe==budget<unsafe
         and unsafe==q.number("5/4"),"reset_amplification_and_stop_cannot_be_erased")
    return dict(reset_L=str(factor),local_reset_error=str(local),successive_errors=strings(errors),
                original_budget=str(budget),three_resets_and_stop=str(safe),four_resets_and_stop=str(unsafe),
                budget_refresh_admissible=False)

def rare_general(q):
    p,one,half=vec(q,"1/1024","1","1/2")
    physical=(q.add(one,-p),p);old=vec(q,"0","0");new=vec(q,"0","-1")
    expectation=q.dot(physical,new)
    coupled_old=min(x for x,weight in zip(old,physical,strict=True) if weight>0)
    coupled_new=min(x for x,weight in zip(new,physical,strict=True) if weight>0)
    original_law=vec(q,"1","0");changed_law=physical
    fixed_payoff=new
    original_support=[i for i,weight in enumerate(original_law) if weight>0]
    changed_support=[i for i,weight in enumerate(changed_law) if weight>0]
    original_utility=min(fixed_payoff[i] for i in original_support)
    changed_utility=min(fixed_payoff[i] for i in changed_support)
    utility_change=q.add(changed_utility,-original_utility)
    TV=q.mul(half,q.total(abs(q.add(a,-b)) for a,b in zip(original_law,changed_law,strict=True)))
    need(expectation==-p and coupled_old==original_utility==0
         and coupled_new==changed_utility==utility_change==q.number("-1")
         and original_support==[0] and changed_support==[0,1]
         and TV==p and abs(utility_change)>TV,"rare_bad_event_probability_is_not_general_utility_error")
    return dict(physical_probabilities=strings(physical),old_payoffs=strings(old),new_payoffs=strings(new),
                coupled_old_utility=str(coupled_old),coupled_new_utility=str(coupled_new),
                fixed_payoff=strings(fixed_payoff),original_law=strings(original_law),
                changed_law=strings(changed_law),original_positive_support=original_support,
                changed_positive_support=changed_support,original_law_utility=str(original_utility),
                changed_law_utility=str(changed_utility),expectation_change=str(expectation),
                worst_case_utility_change=str(utility_change),TV=str(TV),
                unproved_probability_times_span_bound_valid=False)

def two_lifts(q):
    h0,h1,true0,true1,R0,R1=vec(q,"0","3/8","1/4","1/8","1/4","1/4")
    finite=q.add(h1,-h0);lower=q.add(q.add(finite,-R0),-R1);actual=q.add(true1,-true0)
    need(abs(q.add(true0,-h0))==R0 and abs(q.add(true1,-h1))==R1
         and lower==actual==q.number("-1/8") and finite>0,"both_policy_lift_errors_required")
    return dict(finite_old=str(h0),finite_new=str(h1),true_old=str(true0),true_new=str(true1),
                R_old=str(R0),R_new=str(R1),finite_gain=str(finite),true_gain=str(actual),lifted_lower=str(lower))

def run(q,progress):
    need(type(progress) is dict and not progress,"fresh_fixed_example_progress")
    progress.update(complete=False,active=None,completed=[])
    functions=(shared_gap,shared_root_loss,projected_positive,average_loss,root_only_safe,sharp_debt,
               unknown_bridge,encoder_shift,controlled_law,passage_tangency,robust_bracket,
               reset_budget,rare_general,two_lifts)
    need(len(functions)==len(CASE_NAMES)==14,"fixed_fourteen_case_plan")
    for name,function in zip(CASE_NAMES,functions,strict=True):
        progress["active"]=name;before=q.report()["checked_attempted"]
        details=function(q)
        progress["completed"].append(dict(name=name,verified=True,details=details,
            fraction_checks_attempted=q.report()["checked_attempted"]-before))
    progress.update(complete=True,active=None)
