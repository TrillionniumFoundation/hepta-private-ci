"""Fixed positive/negative semantic witnesses, not new deployable profiles."""
from decimal import Decimal as D
from cases import MODEL_SPECS,MIXTURE_SPEC,NUMERIC_ALLOWANCE,model

def risk(values,p,beta,delta):
    mean=sum((a*b for a,b in zip(values,p)),D(0))
    variance=sum((b*(a-mean)**2 for a,b in zip(values,p)),D(0))
    return mean-beta*delta*((1+variance/delta).sqrt()-1)

def witnesses(kernel,evidence):
    rows=[]
    def keep(name,data,passed):
        row=dict(name=name,**data,passed=bool(passed));rows.append(row)
        evidence.emit("SEMANTIC_WITNESSES",row)
        if not passed:raise ArithmeticError("fixed semantic witness: "+name)
    one=-D(1)/2;split=-D(1)/(1+D("0.5"))**2
    keep("implicit_clock_is_not_a_semigroup",
         {"single_delta1":one,"two_delta_half":split,"difference":split-one,
          "exact_difference_expression":"1/18","existing_task_clock_unchanged":True},
         abs(split-one-D(1)/18)<=NUMERIC_ALLOWANCE and split>one)
    probabilities=(D("0.5"),D("0.5"));values=(D(0),-D(1))
    first=risk(values,probabilities,D(1),D(1))/2
    second=risk(tuple(x/2 for x in values),probabilities,D(1),D(1))
    keep("risk_and_discount_cannot_be_reordered",
         {"discount_after_risk":first,"risk_after_discount":second,
          "both_inputs_in_box":True,"beta_M":D(1)},
         first<second-NUMERIC_ALLOWANCE)
    m=model(MIXTURE_SPEC);delta=D("0.5");v=m["g"];a,b=m["actions"][0]
    ua=kernel.action(m,0,a,v,delta,"mixture:pure0")
    ub=kernel.action(m,0,b,v,delta,"mixture:pure1")
    mix={"q":tuple((x+y)/2 for x,y in zip(a["q"],b["q"])),"r":(a["r"]+b["r"])/2}
    um=kernel.action(m,0,mix,v,delta,"mixture:unobserved_law")
    conditional=(ua+ub)/2
    keep("private_choice_and_unobserved_mixture",
         {"pure_values":[ua,ub],"unobserved_mixture":um,
          "average_action_conditioned_values":conditional,
          "same_profile_and_costs":True,"new_deployment_action":False},
         um<conditional-NUMERIC_ALLOWANCE and conditional<=max(ua,ub)+NUMERIC_ALLOWANCE)
    p=(D("0.99"),D("0.01"));low=(-D(1),-D("0.1"));high=(-D(1),D(0))
    low_value=risk(low,p,D(2),D(1))/2
    high_value=risk(high,p,D(2),D(1))/2
    keep("outside_beta_domain_unique_root_does_not_imply_order",
         {"lower_input":low,"raised_input":high,"lower_value":low_value,"raised_value":high_value,
          "beta_M":D(2),"inside_current_theorem_domain":False,
          "evaluated_by_standalone_formula_not_kernel_admission":True},
         all(a<=b for a,b in zip(low,high)) and high_value<low_value-NUMERIC_ALLOWANCE)
    outside=(-D(1)-D("0.5")*2)/(1+D("0.5"))
    keep("outside_rate_domain_box_is_not_invariant",
         {"M":D(1),"rho":D(1),"lambda":D(0),"R":D(2),"delta":D("0.5"),
          "initial":-D(1),"backup":outside,"inside_current_theorem_domain":False,
          "evaluated_by_standalone_formula_not_kernel_admission":True},
         outside< -D(1))
    signed=(1-D(1)*2,D(1)*2)
    keep("oversized_step_is_not_a_probability_kernel",
         {"qbar":D(2),"delta":D(1),"signed_row":signed,"law_or_root_evaluated":False},
         signed[0]<0 and sum(signed,D(0))==1)
    if len(rows)!=6:raise AssertionError("six frozen semantic witnesses")
    return rows
